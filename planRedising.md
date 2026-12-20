# Unified Domain PWA + Streamlit UI Redesign

## Goal

Put the landing page and the Streamlit app on **one origin** so the whole thing becomes a single installable PWA, and give the app a proper visual redesign via Streamlit theming + custom CSS.

**Decisions locked in this session:**
- Stay on **Streamlit** (no React/Django/Rewrite).
- PWA = **installable shell (best effort)** — no offline report access, no offline generation.
- UI redesign = **`config.toml` theme + custom CSS**, matching the existing landing design system.

---

## Current state (verified)

- **Landing:** static HTML/CSS/JS in `landing/`, served at `nsqassessment.com.ng` (Netlify). Already a working PWA — `landing/manifest.json`, `landing/sw.js`, `icon-192x192.png`, `icon-512x512.png`.
- **App:** Streamlit in `main.py`, served at `app.nsqassessment.com.ng` (Railway/Cloud Run via `Dockerfile`, port 8080). Separate origin, no PWA.
- Landing links cross-domain to the app via `?intent=signup` deep links; `landing/script.js` also hardcodes the app URL for the "Go to Dashboard" toggle.
- No `.streamlit/config.toml` exists yet — only `secrets.toml` / `secrets.local.toml`.
- App styling today = one inline `<style>` block in `main.py` (mobile CSS only) + default Streamlit light theme.
- Design tokens to reuse (from `landing/style.css`): `--primary #5046e6`, `--accent #06b6d4`, `--bg-main #0b0f19`, `--bg-surface #131b2e`, `--text-primary #f8fafc`, `--text-secondary #94a3b8`; fonts **Outfit** (headings) + **Plus Jakarta Sans** (body).

---

## Target topology

```
https://nsqassessment.com.ng/          → static landing (landing/index.html + assets + sw.js + manifest.json)
https://nsqassessment.com.ng/app       → Streamlit app (--server.baseUrlPath=/app)
```

One container, one origin. An **nginx** reverse proxy in front of Streamlit serves both. This avoids Netlify's websocket-proxy risk and keeps the static landing SEO-friendly.

---

## Workstream A — Single origin + PWA

### A1. Reverse proxy (nginx)

New files:
- `nginx.conf` — root config. Key locations:
  - `location /` → serve static `landing/` (`try_files $uri $uri/ /index.html`), with `sw.js` and `manifest.json` resolved from the origin root.
  - `location /app` and `location /app/` → `proxy_pass http://127.0.0.1:8501;` (Streamlit).
  - `location /_stcore/` → `proxy_pass http://127.0.0.1:8501;` **with websocket upgrade headers** (`Upgrade`, `Connection "upgrade"`), and a long `proxy_read_timeout` (e.g. 300s+). This is the critical path — Streamlit's websocket lives at `/_stcore/stream` at the **root**, *not* under `/app`.
- `start.sh` — starts Streamlit in the background, then runs nginx in the foreground:
  ```sh
  streamlit run main.py --server.port=8501 --server.address=0.0.0.0 \
    --server.baseUrlPath=/app --server.enableCORS=false \
    --server.enableXsrfProtection=false --server.enableWebsocketCompression=false &
  nginx -g 'daemon off;'
  ```

### A2. Dockerfile

Modify `Dockerfile`:
- Install `nginx`.
- Copy `nginx.conf` to `/etc/nginx/nginx.conf` (or a site conf).
- Copy `landing/` into the image (e.g. `/app/landing`, nginx `root` points there).
- Copy `start.sh`, `chmod +x`, and set `CMD ["/app/start.sh"]`.
- Keep `EXPOSE 8080`; nginx listens on 8080.

### A3. PWA manifest + service worker

- `landing/manifest.json`:
  - Keep `start_url: "/"` (landing) for now — low-churn default. **One-line flip to `"/app"`** if you want install → product directly.
  - `scope: "/"` so it covers both `/` and `/app`.
  - Keep `display: standalone`, `theme_color #5046e6`, existing icons.
- `landing/sw.js`:
  - Bump `CACHE_NAME` to `v3`.
  - Add an early guard so Streamlit traffic is **never cached/intercepted**:
    ```js
    const url = new URL(request.url);
    if (url.pathname.startsWith('/app') || url.pathname.startsWith('/_stcore')) {
      return; // let the browser fetch normally
    }
    ```
    Place this right after the `request.method !== 'GET'` check.
  - Keep `urlsToCache` limited to landing assets (`/`, `/index.html`, `/style.css`, `/script.js`, `/manifest.json`, icons).

### A4. URL migration checklist (easy to miss)

- `landing/index.html`: replace **all** `https://app.nsqassessment.com.ng/?intent=signup` → `/app/?intent=signup` (nav CTA, hero, pricing cards, credit-pack buttons). Many occurrences.
- `landing/script.js`: `el.href = 'https://app.nsqassessment.com.ng/'` → `el.href = '/app/'`.
- `auth_utils.py` (`login_form` and `Forgot Password`): `site_url` fallback `https://app.nsqassessment.com.ng` → `https://nsqassessment.com.ng/app`.
- Supabase dashboard: update **Site URL** and **Redirect URLs** to allow `https://nsqassessment.com.ng` and `https://nsqassessment.com.ng/app`.
- Selar products: update **Redirect URL** from `app.nsqassessment.com.ng` → `nsqassessment.com.ng/app`.
- `.streamlit/secrets.toml` / env: update `SITE_URL` (and `connections.supabase.SITE_URL`) → `https://nsqassessment.com.ng/app`.
- `main.py` deep-link handling needs **no code change** — `st.query_params` still works under `/app`.

---

## Workstream B — UI redesign (theming + CSS)

### B1. New `.streamlit/config.toml`

Add a `[theme]` block matching the landing tokens:

```toml
[theme]
base = "dark"
primaryColor = "#5046e6"
backgroundColor = "#0b0f19"
secondaryBackgroundColor = "#131b2e"
textColor = "#f8fafc"
font = "sans serif"
```

Custom webfonts (Outfit / Plus Jakarta Sans) are applied via CSS `@import`, since Streamlit's `font` only accepts generic families.

### B2. New shared theme injector + stylesheet

- New `ui_theme.py` with `inject_theme()` that reads a CSS file and calls `st.markdown(..., unsafe_allow_html=True)` once.
- New `app_theme.css` (co-located, e.g. `static/app_theme.css` or repo root) containing:
  - `@import` for Outfit + Plus Jakarta Sans; apply to `body`, headings, sidebar.
  - Dark-theme overrides: sidebar background, buttons, `stTextInput`/`stTextArea`/`stSelectbox`, `stExpander`, `stRadio`, `stTabs`, `st.dialog`, `st.metric`, links.
  - **Move the existing mobile-responsive CSS out of `main.py` into this file** (full-width buttons, stacking columns, touch targets).
  - Brand accents using the landing gradient (`#5046e6 → #06b6d4`) for buttons/focus.

### B3. Wire it into `main.py`

- Call `inject_theme()` immediately after `st.set_page_config(...)`, before the login branch — so the **login/signup screen is also themed** (it's the first thing users see).
- Delete the inline `<style>...</style>` block (moved into `app_theme.css`).

### B4. Apply consistently (targeted, not exhaustive)

- `auth_utils.py` `login_form()` / `reset_password_form()`: center the card, brand the title (remove the generic 🔐 heading), consistent spacing.
- `main.py` sidebar: consistent header, plan/credit pill styling using existing `st.session_state` values.
- `dashboard.py` / statement pages: consistent section headers and card containers (reuse the `components.py` fragment style rather than new per-page CSS).

---

## Files to create / modify

**Create:**
- `nginx.conf`
- `start.sh`
- `.streamlit/config.toml`
- `ui_theme.py`
- `app_theme.css` (or `static/app_theme.css`)

**Modify:**
- `Dockerfile` (nginx + start.sh + landing copy)
- `landing/sw.js` (cache guard + version bump)
- `landing/manifest.json` (scope + start_url decision)
- `landing/index.html` (app URLs → `/app/`)
- `landing/script.js` (dashboard URL → `/app/`)
- `auth_utils.py` (SITE_URL fallback)
- `main.py` (inject theme, remove inline CSS)
- `README.md` / `plan.md` (cosmetic URL references — optional)

---

## Verification

1. **Local container:** `docker build -t nsq . && docker run -p 8080:8080 nsq`, then:
   - `http://localhost:8080/` → landing renders, `manifest.json` + `sw.js` reachable at root.
   - `http://localhost:8080/app` → Streamlit loads, interactive (no "please wait…" spinner), websocket healthy (`/_stcore/health` → 200).
2. **PWA:** Lighthouse PWA audit on the deployed origin — install prompt appears, manifest valid, SW registered, icons 192/512 present.
3. **Deep links:** `?intent=signup` opens the Sign Up tab; `?intent=earlybird` and `?intent=recovery` still behave.
4. **Auth flows:** email confirmation and password-reset links redirect to `https://nsqassessment.com.ng/app` and land in the app.
5. **Theme:** dark theme applies everywhere including login; no broken selectbox/input contrast; mobile layout still stacks correctly.

---

## Assumptions to confirm during implementation

- Deployment host is the Dockerfile-based service (Railway per README; Cloud Run works identically). The nginx approach is container-agnostic.
- The apex domain `nsqassessment.com.ng` is re-pointed from Netlify to the new service (or Netlify is configured to proxy `/app` — nginx-in-container is the recommended path).
- `start_url` stays `/` unless you explicitly want install → `/app` (one-line change).

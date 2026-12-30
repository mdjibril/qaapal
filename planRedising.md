# Unified Domain PWA + Streamlit UI Redesign

## Goal

Put the landing page and the Streamlit app on **one origin** so the whole thing becomes a single installable PWA, and give the app a visual redesign via Streamlit theming + custom CSS.

**Decisions locked in:**
- Stay on **Streamlit** (no React/Django/rewrite).
- PWA = **installable shell (best effort)** — no offline report access, no offline generation.
- UI redesign = **`config.toml` theme + custom CSS**, matching the landing's **light "worksheet" world**.

## Status at a glance

| Workstream | Status |
|-----------|--------|
| A — Single origin + PWA | ✅ Code done — pending external config (DNS / Selar / Supabase Site URL) |
| B — UI redesign (theming + CSS) | ✅ Complete |

---

## Design tokens (current — light worksheet world)

Source of truth: `landing/style.css` (redesigned) mirrored in `app_theme.css`.

- Paper `#f4f6f8` · paper tint `#eef1f5` · surface `#ffffff`
- Ink `#131a26` · soft ink `#49525f` · muted ink `#707b88`
- Rules `#dbe1e8` / `#b9c2cd`
- Blue `#1c4fd6` / `#143ca6` · blue-soft `#e8eefc`
- Stamp `#c0392b` · success `#1e7f43` · manila `#efe8d9`
- Fonts: **Archivo** (display) · **Public Sans** (body) · **JetBrains Mono** (codes)

> This **replaces** the dark palette the original plan assumed (`#5046e6` / `#0b0f19`, Outfit + Plus Jakarta Sans). The landing was redesigned to light first, and the app theme followed the new direction.

---

## Workstream A — Single origin + PWA (CODE DONE ✅)

Code is implemented and deployed to Railway (`qaapal-production-4de752da.up.railway.app`). Remaining is external config only.

### ✅ Done

- `nginx.conf` — landing at `/`, app at `/app`, `/healthz` → `/app/_stcore/health`, websocket proxy.
- `start.sh` — Streamlit (`--server.baseUrlPath=/app`, port 8501) + nginx (port 8080).
- `Dockerfile` — nginx install + `CMD /app/start.sh`.
- `landing/manifest.json` — `scope: "/"`.
- `landing/sw.js` — cache v3 + `/app` + `/_stcore` bypass guard.
- URL migration — `landing/index.html`, `landing/script.js`, `auth_utils.py` → `/app` / `https://nsqassessment.com.ng/app`.

### ⏳ Remaining external config (not in repo)

1. **DNS** — point `nsqassessment.com.ng` → Railway (CNAME in Netlify, since nameservers point there).
2. **Old app redirect** — `app.nsqassessment.com.ng` → `https://nsqassessment.com.ng/app`.
3. **Selar** — product Redirect URL → `https://nsqassessment.com.ng/app`.
4. **Supabase** — Site URL → `https://nsqassessment.com.ng/app` (after DNS propagates).

### A1. Reverse proxy (nginx)

New files:
- `nginx.conf` — key locations:
  - `location /` → serve static `landing/` (`try_files $uri $uri/ /index.html`), `sw.js` + `manifest.json` resolved from origin root.
  - `location /app` and `location /app/` → `proxy_pass http://127.0.0.1:8501;` (Streamlit).
  - `location /_stcore/` → `proxy_pass http://127.0.0.1:8501;` **with websocket upgrade headers** (`Upgrade`, `Connection "upgrade"`) and a long `proxy_read_timeout` (300s+). Critical — Streamlit's websocket lives at `/_stcore/stream` at the **root**, not under `/app`.
  - `location = /healthz` → `proxy_pass http://127.0.0.1:8501;` (Streamlit 1.56 health check — `/healthz`, **not** `/_stcore/health`).
- `start.sh`:
  ```sh
  streamlit run main.py --server.port=8501 --server.address=0.0.0.0 \
    --server.baseUrlPath=/app --server.enableCORS=false \
    --server.enableXsrfProtection=false --server.enableWebsocketCompression=false &
  nginx -g 'daemon off;'
  ```

### A2. Dockerfile

- Install `nginx`; copy `nginx.conf`, `landing/`, and `start.sh` into the image; `CMD ["/app/start.sh"]`. Keep `EXPOSE 8080`.

### A3. PWA manifest + service worker

- `landing/manifest.json`: `start_url: "/"` (low-churn default, flip to `/app` for install → product), `scope: "/"`, `display: standalone`, `theme_color #1c4fd6` (already updated).
- `landing/sw.js`: bump `CACHE_NAME`, and add a guard so Streamlit traffic is never cached:
  ```js
  const url = new URL(request.url);
  if (url.pathname.startsWith('/app') || url.pathname.startsWith('/_stcore')) return;
  ```
  Keep `urlsToCache` limited to landing assets.

### A4. URL migration checklist

- `landing/index.html`: all `https://app.nsqassessment.com.ng/?intent=signup` → `/app/?intent=signup`.
- `landing/script.js`: dashboard URL → `/app/`.
- `auth_utils.py` (`login_form`, `Forgot Password`): `site_url` fallback → `https://nsqassessment.com.ng/app`.
- Supabase: Site URL + Redirect URLs → allow `https://nsqassessment.com.ng/app`.
- Selar: Redirect URL → `nsqassessment.com.ng/app`.
- `.streamlit/secrets.toml` / env: `SITE_URL` → `https://nsqassessment.com.ng/app`.

---

## Workstream B — UI redesign (DONE ✅)

### B1. `.streamlit/config.toml` — done

```toml
[theme]
base = "light"
primaryColor = "#1c4fd6"
backgroundColor = "#f4f6f8"
secondaryBackgroundColor = "#ffffff"
textColor = "#131a26"
font = "sans serif"
```

### B2. Theme injector + stylesheet — done

- `ui_theme.py` → `inject_theme()` reads `app_theme.css` and injects via `st.markdown`.
- `app_theme.css` → worksheet world: `@import` (Archivo / Public Sans / JetBrains Mono), sidebar, buttons, inputs, expanders, radio/tabs, `stDateInput` border, `.qa-form-header`, mobile responsive.

### B3. Wired into `main.py` — done

`inject_theme()` called after `set_page_config`, before the login branch. Inline CSS removed.

### B4. Applied consistently — done (extensive)

- Dashboard + sidebar
- Personal statement + witness statement (unified 4-step flow)
- Workbook generator (3-step flow)
- History (bulk ZIP/delete, oral Q&A download)
- Subscription (tier status + downgrade confirm)
- Account settings (success-flag pattern)
- Admin panel (System Overview + CRUD tabs)
- Login/signup form (already worksheet-styled)
- Emoji-as-icons removed across all pages

---

## Bonus functional work (beyond the original plan)

- Landing page major redesign — 3 plans (dropped Enterprise), category-first positioning, savings reframed to time + money, worksheet world.
- Evidence-only report mode fixes — two-pass generation (classify → narrate), `sanitize_notes_input` truncation fix (2000 → 30000 chars), prompt rewrite.
- Oral Q&A (ARF04A) template fixes — question text, short unit labels, oral-only units row, wider answer column, history download.
- Model tiering — `google/gemini-3.5-flash` for paid/admin, `google/gemini-3.5-flash-lite` for free.
- `knowledge_pcs` column added to `assessment_reports` (migration in `setup_full_db.sql`).

---

## Next steps

1. **Workstream A** — the entire nginx/proxy/PWA + URL migration.
2. Re-run the `/impeccable critique` on any page that was touched before this doc was last updated, to confirm scores improved.

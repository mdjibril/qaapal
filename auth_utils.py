import html
import os
import re
import streamlit as st
import time
from datetime import datetime, timedelta
from supabase import create_client, ClientOptions

def get_secret(key_path, env_key):
    """
    Helper to fetch configuration. 
    1. Tries Streamlit Secrets (for local & Streamlit Cloud)
    2. Falls back to OS Environment Variables (for Railway/Docker)
    """
    try:
        # We use a nested get to avoid triggering the StreamlitSecretNotFoundError 
        # that occurs when using square bracket [k] access on an empty secrets object.
        val = st.secrets
        for k in key_path:
            # Using direct access inside try-except to handle AttrDict behavior
            val = val[k]
        
        # Handle case where val might be an empty AttrDict/Dict
        if isinstance(val, (dict, st.runtime.secrets.AttrDict)) and not val:
            pass
        elif val is not None:
            return val
    except Exception:
        # If st.secrets fails for any reason (missing file, etc.), we fall back
        pass

    # Fallback to OS Environment Variables (Railway/Docker)
    raw_val = os.environ.get(env_key) or os.environ.get(env_key.upper())
    if raw_val and isinstance(raw_val, str):
        # Strip whitespace and any accidental wrapping quotes added by UI
        return raw_val.strip().strip('"').strip("'")
    return raw_val

def get_supabase():
    url = get_secret(["connections", "supabase", "PROJECT_URL"], "connections__supabase__PROJECT_URL")
    key = get_secret(["connections", "supabase", "ANON_KEY"], "connections__supabase__ANON_KEY")
    
    if not url or not key:
        st.error("Secrets missing! Check Streamlit Cloud Settings > Secrets.")
        st.stop() # Stops the app here so you can see the error
        
    # Do not cache the user-scoped client. Streamlit cached resources are shared
    # across browser sessions, while postgrest.auth() mutates the client with a
    # bearer token. Reusing it can cross-reference one user's session with another.
    client = create_client(url, key, options=ClientOptions(postgrest_client_timeout=60))
    
    # Attach the authenticated session token if it exists
    session = st.session_state.get("supabase_session")
    user = st.session_state.get("user_session")
    if session and user:
        # Check if the token is expired or about to expire (within 60 seconds)
        # Supabase session objects include 'expires_at' as a Unix timestamp
        if hasattr(session, 'expires_at') and session.expires_at < time.time() + 60:
            try:
                # Attempt to refresh the session using the refresh_token
                refresh_res = client.auth.refresh_session(session.refresh_token)
                st.session_state["supabase_session"] = refresh_res.session
                st.session_state["user_session"] = refresh_res.user
                session = refresh_res.session
            except Exception:
                # If refresh fails (e.g. refresh token also expired), force a logout
                st.session_state.clear()
                st.rerun()

        client.postgrest.auth(session.access_token)

    return client

@st.cache_resource
def get_admin_supabase():
    """Returns a Supabase client initialized with the Service Role Key for administrative tasks."""
    url = get_secret(["connections", "supabase", "PROJECT_URL"], "connections__supabase__PROJECT_URL")
    key = get_secret(["connections", "supabase", "SERVICE_ROLE_KEY"], "connections__supabase__SERVICE_ROLE_KEY")
    
    if not url or not key:
        error_msg = "SERVICE_ROLE_KEY is missing from secrets! This is required for admin tasks."
        try:
            st.error(error_msg)
            st.stop()
        except Exception:
            raise RuntimeError(error_msg)
        
    return create_client(url, key, options=ClientOptions(postgrest_client_timeout=60))

def get_user_role(user_id):
    # Use the admin client to bypass RLS policies when checking user roles.
    # This ensures the login process can always identify if a user is an admin or assessor.
    supabase = get_admin_supabase()
    try:
        # Fetch the role from the profile table
        response = supabase.table("user_profiles").select("role").eq("id", user_id).execute()
        if response.data and len(response.data) > 0:
            return response.data[0].get("role", "assessor")
        return "assessor"
    except Exception as e:
        print(f"Role fetch error: {e}")
        return "assessor"


def check_auth():
    user = st.session_state.get('user_session')
    session = st.session_state.get('supabase_session')
    if not user or not session:
        return None

    session_user = getattr(session, 'user', None)
    if session_user and getattr(session_user, 'id', None) != getattr(user, 'id', None):
        st.session_state.clear()
        return None

    return user

def _get_password_strength(pw):
    """Calculates password strength score and feedback."""
    if not pw: return 0.0, "Empty", "gray", []
    score = 0
    missing = []
    if len(pw) >= 8: score += 1
    else: missing.append("8+ characters")
    if any(c.isupper() for c in pw): score += 1
    else: missing.append("uppercase")
    if any(c.islower() for c in pw): score += 1
    else: missing.append("lowercase")
    if any(c.isdigit() for c in pw): score += 1
    else: missing.append("number")
    if any(not c.isalnum() for c in pw): score += 1
    else: missing.append("special character")
    
    mapping = {0: (0.05, "Very Weak", "red"), 1: (0.2, "Weak", "orange"), 2: (0.4, "Fair", "yellow"), 3: (0.6, "Good", "blue"), 4: (0.8, "Strong", "green"), 5: (1.0, "Very Strong", "green")}
    return mapping[score] + (missing,)

_AUTH_LOGO_SVG = """
<svg class="nsq-logo-mark" viewBox="0 0 32 32" aria-hidden="true" fill="none">
    <rect x="3" y="3" width="26" height="26" rx="4" stroke="currentColor" stroke-width="2"/>
    <path d="M10 12h12M10 16h12M10 20h7" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
    <path d="M22 22l2.2 2.2 3.3-3.5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
""".strip()

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _is_valid_email(value):
    return bool(value and _EMAIL_RE.match(value.strip()))


def _friendly_auth_error(exc, context="auth"):
    """Translate raw auth exceptions into concise, actionable messages."""
    msg = str(exc or "").strip()
    low = msg.lower()

    if "invalid login credentials" in low or "invalid email or password" in low:
        return "Email or password did not match. Check both fields or use Forgot Password to reset access."
    if "email not confirmed" in low:
        return "Your email address has not been confirmed yet. Open the verification link sent to your inbox, then log in."
    if "user already registered" in low or "already exists" in low or "already been registered" in low:
        return "An account with this email already exists. Switch to Login or reset your password."
    if "password should be at least" in low or "weak password" in low:
        return "Password is too weak. Use at least 6 characters with a mix of letters, numbers, and symbols."
    if "rate limit" in low or "too many requests" in low or "over_email_send_rate_limit" in low:
        return "Too many attempts right now. Wait a minute and try again."
    if "invalid email" in low or "unable to validate email" in low:
        return "Enter a valid email address (for example, name@center.edu.ng)."
    if "network" in low or "connection" in low or "timeout" in low:
        return "Could not reach the authentication service. Check your connection and try again."

    action = {
        "login": "Could not log in",
        "signup": "Could not create your account",
        "reset": "Could not send the reset link",
        "update_pw": "Could not update your password",
    }.get(context, "Authentication request failed")
    return f"{action}. {msg}" if msg else f"{action}. Please try again."


def _inject_auth_styles():
    """Apply the NSQAssessment NBTE document-world design system to auth views."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Archivo:wght@600;700;800&family=Public+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&display=swap');

        :root {
            --nsq-paper: #f4f6f8;
            --nsq-paper-tint: #eef1f5;
            --nsq-surface: #ffffff;
            --nsq-ink: #131a26;
            --nsq-ink-soft: #49525f;
            --nsq-ink-mute: #596574;
            --nsq-rule: #dbe1e8;
            --nsq-rule-strong: #b9c2cd;
            --nsq-blue: #1c4fd6;
            --nsq-blue-deep: #143ca6;
            --nsq-blue-soft: #e8eefc;
            --nsq-stamp: #c0392b;
            --nsq-stamp-dark: #9e2c20;
            --nsq-stamp-soft: #f8e7e4;
            --nsq-ok: #1e7f43;
            --nsq-ok-soft: #ebf6ef;
            --nsq-warn: #8a5a00;
            --nsq-warn-soft: #fdf6e7;
            --nsq-manila: #efe8d9;
            --nsq-font-display: 'Archivo', -apple-system, BlinkMacSystemFont, sans-serif;
            --nsq-font-body: 'Public Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            --nsq-font-mono: 'JetBrains Mono', ui-monospace, monospace;
        }

        /* Hide authenticated workspace chrome on auth screens */
        [data-testid="stSidebar"],
        [data-testid="stSidebarNav"],
        [data-testid="collapsedControl"],
        [data-testid="stToolbar"],
        [data-testid="stDecoration"],
        footer {
            display: none !important;
        }

        [data-testid="stHeader"] {
            background: transparent !important;
            height: 0 !important;
            min-height: 0 !important;
        }

        html, body, .stApp {
            background-color: var(--nsq-paper) !important;
            color: var(--nsq-ink) !important;
            font-family: var(--nsq-font-body) !important;
        }

        ::selection {
            background: var(--nsq-blue);
            color: #ffffff;
        }

        .stApp .main .block-container,
        [data-testid="stMainBlockContainer"] {
            max-width: 1120px !important;
            padding: 3rem 1.75rem 3rem !important;
            margin: 0 auto !important;
        }

        /* Keep split auth layout vertically balanced on desktop */
        .st-key-nsq_auth_shell [data-testid="stHorizontalBlock"] {
            align-items: flex-start;
            gap: 3.5rem;
        }

        /* Brand column */
        .nsq-brand-col {
            padding-top: 1.25rem;
            max-width: 440px;
        }

        .nsq-logo-lockup {
            display: inline-flex;
            align-items: center;
            gap: 0.65rem;
            color: var(--nsq-ink);
            margin-bottom: 2.25rem;
            text-decoration: none;
        }

        .nsq-logo-mark {
            width: 32px;
            height: 32px;
            color: var(--nsq-blue);
            flex-shrink: 0;
        }

        .nsq-logo-wordmark {
            font-family: var(--nsq-font-display);
            font-weight: 800;
            font-size: 1.15rem;
            letter-spacing: -0.02em;
            color: var(--nsq-ink);
            line-height: 1.1;
        }

        .nsq-logo-sub {
            font-family: var(--nsq-font-body);
            font-weight: 500;
            font-size: 0.875rem;
            color: var(--nsq-ink-mute);
            margin-left: 0.25rem;
        }

        .nsq-hero-headline {
            font-family: var(--nsq-font-display);
            font-weight: 800;
            font-size: clamp(2rem, 3.2vw, 2.75rem);
            line-height: 1.08;
            letter-spacing: -0.03em;
            color: var(--nsq-ink);
            margin: 0 0 1rem 0;
            text-wrap: balance;
        }

        .nsq-hero-lead {
            font-family: var(--nsq-font-body);
            font-size: 1.025rem;
            line-height: 1.6;
            color: var(--nsq-ink-soft);
            margin: 0 0 2.25rem 0;
            max-width: 38ch;
        }

        /* Sample worksheet excerpt (quiet domain artifact) */
        .nsq-specimen {
            background: var(--nsq-surface);
            border: 1px solid var(--nsq-rule);
            border-radius: 12px;
            overflow: hidden;
        }

        .nsq-specimen-head {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.75rem;
            padding: 0.65rem 1rem;
            background: var(--nsq-paper-tint);
            border-bottom: 1px solid var(--nsq-rule);
            font-size: 0.78rem;
            color: var(--nsq-ink-soft);
            font-weight: 600;
        }

        .nsq-specimen-badge {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            padding: 0.15rem 0.55rem;
            border-radius: 999px;
            background: var(--nsq-ok-soft);
            color: var(--nsq-ok);
            font-size: 0.72rem;
            font-weight: 600;
        }

        .nsq-specimen-body {
            padding: 1rem 1rem 1.05rem;
            font-size: 0.86rem;
            line-height: 1.6;
            color: var(--nsq-ink);
        }

        .nsq-specimen-body p {
            margin: 0 0 0.7rem 0;
        }

        .nsq-specimen-body p:last-child {
            margin-bottom: 0;
        }

        .nsq-pc-tag {
            font-family: var(--nsq-font-mono);
            font-size: 0.74rem;
            font-weight: 500;
            color: var(--nsq-blue-deep);
            background: var(--nsq-blue-soft);
            padding: 0.12rem 0.38rem;
            border-radius: 4px;
            white-space: nowrap;
        }

        .nsq-specimen-meta {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0.6rem 1rem;
            border-top: 1px dashed var(--nsq-rule-strong);
            font-size: 0.76rem;
            color: var(--nsq-ink-mute);
        }

        /* Primary auth form sheet */
        .st-key-nsq_auth_card {
            background: var(--nsq-surface) !important;
            border: 1px solid var(--nsq-rule) !important;
            border-radius: 12px !important;
            padding: 2rem 2rem 1.75rem !important;
            width: 100% !important;
            max-width: 520px !important;
            margin-left: auto !important;
        }

        .st-key-nsq_reset_card {
            background: var(--nsq-surface) !important;
            border: 1px solid var(--nsq-rule) !important;
            border-radius: 12px !important;
            padding: 2rem 2rem 1.75rem !important;
            width: 100% !important;
            max-width: 460px !important;
            margin: 1.5rem auto 0 !important;
        }

        .nsq-card-title {
            font-family: var(--nsq-font-display);
            font-weight: 800;
            font-size: 1.5rem;
            line-height: 1.2;
            letter-spacing: -0.02em;
            color: var(--nsq-ink);
            margin: 0 0 0.35rem 0;
        }

        .nsq-card-desc {
            font-family: var(--nsq-font-body);
            font-size: 0.92rem;
            line-height: 1.5;
            color: var(--nsq-ink-soft);
            margin: 0 0 1.25rem 0;
        }

        .nsq-section-divider {
            height: 1px;
            background: var(--nsq-rule);
            border: none;
            margin: 0.85rem 0 0.75rem;
        }

        .nsq-section-heading {
            font-family: var(--nsq-font-body);
            font-size: 0.82rem;
            font-weight: 700;
            color: var(--nsq-ink);
            margin: 0 0 0.35rem 0;
            letter-spacing: -0.005em;
        }

        .nsq-promo-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            background: var(--nsq-ok-soft);
            color: var(--nsq-ok);
            border: 1px solid #b9dfc6;
            border-radius: 6px;
            padding: 0.45rem 0.75rem;
            font-size: 0.84rem;
            font-weight: 600;
            margin-bottom: 0.75rem;
            width: 100%;
        }

        .nsq-promo-code {
            font-family: var(--nsq-font-mono);
            font-weight: 600;
            font-size: 0.8rem;
        }

        /* Segmented mode switcher inside .st-key-nsq_auth_mode */
        .st-key-nsq_auth_mode [data-testid="stRadio"] > div[role="radiogroup"] {
            display: grid !important;
            grid-template-columns: repeat(3, minmax(0, 1fr)) !important;
            gap: 4px !important;
            background: var(--nsq-paper-tint) !important;
            border: 1px solid var(--nsq-rule) !important;
            border-radius: 8px !important;
            padding: 4px !important;
            width: 100% !important;
            margin-bottom: 0.75rem !important;
        }

        .st-key-nsq_auth_mode [data-testid="stRadio"] label[data-baseweb="radio"] {
            position: relative !important;
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
            margin: 0 !important;
            padding: 0.5rem 0.4rem !important;
            min-height: 40px !important;
            border-radius: 6px !important;
            cursor: pointer !important;
            background: transparent !important;
            border: 1px solid transparent !important;
            transition: background-color 140ms ease, color 140ms ease, box-shadow 140ms ease !important;
            text-align: center !important;
        }

        /* Hide the native radio dot while keeping keyboard & screen-reader access */
        .st-key-nsq_auth_mode [data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child {
            position: absolute !important;
            width: 1px !important;
            height: 1px !important;
            overflow: hidden !important;
            clip: rect(0, 0, 0, 0) !important;
            white-space: nowrap !important;
        }

        .st-key-nsq_auth_mode [data-testid="stRadio"] label[data-baseweb="radio"] p {
            font-family: var(--nsq-font-body) !important;
            font-size: 0.86rem !important;
            font-weight: 600 !important;
            color: var(--nsq-ink-soft) !important;
            margin: 0 !important;
            white-space: nowrap !important;
        }

        .st-key-nsq_auth_mode [data-testid="stRadio"] label[data-baseweb="radio"]:hover p {
            color: var(--nsq-ink) !important;
        }

        .st-key-nsq_auth_mode [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) {
            background: var(--nsq-surface) !important;
            border-color: var(--nsq-rule) !important;
            box-shadow: 0 1px 2px rgba(19, 26, 38, 0.07) !important;
        }

        .st-key-nsq_auth_mode [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) p {
            color: var(--nsq-ink) !important;
            font-weight: 700 !important;
        }

        .st-key-nsq_auth_mode [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:focus-visible) {
            outline: 2px solid var(--nsq-blue) !important;
            outline-offset: 2px !important;
        }

        /* Remove redundant inner form padding */
        .st-key-nsq_auth_card [data-testid="stForm"],
        .st-key-nsq_reset_card [data-testid="stForm"] {
            border: none !important;
            padding: 0 !important;
        }

        /* Form labels */
        .st-key-nsq_auth_card label p,
        .st-key-nsq_reset_card label p {
            font-family: var(--nsq-font-body) !important;
            font-size: 0.86rem !important;
            font-weight: 600 !important;
            color: var(--nsq-ink) !important;
        }

        /* Text inputs & selectboxes: crisp 44px touch targets, clear borders & focus ring */
        .st-key-nsq_auth_card [data-baseweb="input"],
        .st-key-nsq_reset_card [data-baseweb="input"],
        .st-key-nsq_auth_card [data-baseweb="select"] > div,
        .st-key-nsq_reset_card [data-baseweb="select"] > div {
            min-height: 44px !important;
            background: var(--nsq-surface) !important;
            border: 1px solid var(--nsq-rule-strong) !important;
            border-radius: 7px !important;
            transition: border-color 140ms ease, box-shadow 140ms ease !important;
        }

        .st-key-nsq_auth_card [data-baseweb="input"]:focus-within,
        .st-key-nsq_reset_card [data-baseweb="input"]:focus-within,
        .st-key-nsq_auth_card [data-baseweb="select"] > div:focus-within,
        .st-key-nsq_reset_card [data-baseweb="select"] > div:focus-within {
            border-color: var(--nsq-blue) !important;
            box-shadow: 0 0 0 3px rgba(28, 79, 214, 0.16) !important;
        }

        .st-key-nsq_auth_card input,
        .st-key-nsq_reset_card input {
            font-family: var(--nsq-font-body) !important;
            font-size: 0.95rem !important;
            color: var(--nsq-ink) !important;
            caret-color: var(--nsq-blue) !important;
        }

        .st-key-nsq_auth_card input::placeholder,
        .st-key-nsq_reset_card input::placeholder {
            color: var(--nsq-ink-mute) !important;
            opacity: 1 !important;
        }

        /* Checkbox label contrast & sizing */
        .st-key-nsq_auth_card [data-testid="stCheckbox"] label p {
            font-weight: 500 !important;
            font-size: 0.86rem !important;
            color: var(--nsq-ink-soft) !important;
            line-height: 1.4 !important;
        }

        /* Primary CTA buttons */
        .st-key-nsq_auth_card button[kind="primary"],
        .st-key-nsq_auth_card button[kind="primaryFormSubmit"],
        .st-key-nsq_reset_card button[kind="primary"],
        .st-key-nsq_reset_card button[kind="primaryFormSubmit"] {
            min-height: 46px !important;
            background: var(--nsq-blue) !important;
            border: 1px solid var(--nsq-blue) !important;
            border-radius: 7px !important;
            color: #ffffff !important;
            font-family: var(--nsq-font-body) !important;
            font-size: 0.95rem !important;
            font-weight: 700 !important;
            letter-spacing: -0.005em !important;
            transition: background-color 140ms ease, border-color 140ms ease !important;
        }

        .st-key-nsq_auth_card button[kind="primary"]:hover,
        .st-key-nsq_auth_card button[kind="primaryFormSubmit"]:hover,
        .st-key-nsq_reset_card button[kind="primary"]:hover,
        .st-key-nsq_reset_card button[kind="primaryFormSubmit"]:hover {
            background: var(--nsq-blue-deep) !important;
            border-color: var(--nsq-blue-deep) !important;
        }

        .st-key-nsq_auth_card button:focus-visible,
        .st-key-nsq_reset_card button:focus-visible {
            outline: 2px solid var(--nsq-blue) !important;
            outline-offset: 2px !important;
        }

        /* Secondary subtle button (e.g., Back to login) */
        .st-key-nsq_auth_card button[kind="secondary"],
        .st-key-nsq_reset_card button[kind="secondary"] {
            min-height: 42px !important;
            background: transparent !important;
            border: 1px solid var(--nsq-rule-strong) !important;
            border-radius: 7px !important;
            color: var(--nsq-ink-soft) !important;
            font-weight: 600 !important;
            font-size: 0.88rem !important;
        }

        .st-key-nsq_auth_card button[kind="secondary"]:hover,
        .st-key-nsq_reset_card button[kind="secondary"]:hover {
            border-color: var(--nsq-ink) !important;
            color: var(--nsq-ink) !important;
            background: var(--nsq-paper-tint) !important;
        }

        /* Segmented password strength bar */
        .nsq-pw-meter {
            margin: -0.25rem 0 0.55rem 0;
        }

        .nsq-pw-segments {
            display: grid;
            grid-template-columns: repeat(5, 1fr);
            gap: 4px;
            margin-bottom: 0.3rem;
        }

        .nsq-pw-seg {
            height: 4px;
            border-radius: 999px;
            background: var(--nsq-rule);
        }

        .nsq-pw-meta {
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            gap: 0.5rem;
            font-size: 0.78rem;
            line-height: 1.35;
        }

        .nsq-pw-label {
            font-weight: 600;
            white-space: nowrap;
        }

        .nsq-pw-hint {
            color: var(--nsq-ink-mute);
            text-align: right;
        }

        /* Inline field messages */
        .nsq-inline-error {
            background: var(--nsq-stamp-soft);
            color: var(--nsq-stamp-dark);
            border: 1px solid #e9c2bc;
            border-radius: 6px;
            padding: 0.42rem 0.65rem;
            font-size: 0.82rem;
            font-weight: 500;
            line-height: 1.4;
            margin: -0.35rem 0 0.55rem 0;
        }

        .nsq-inline-ok {
            color: var(--nsq-ok);
            font-size: 0.8rem;
            font-weight: 600;
            margin: -0.35rem 0 0.55rem 0;
        }

        .nsq-error-summary {
            background: var(--nsq-stamp-soft);
            color: var(--nsq-stamp-dark);
            border: 1px solid #e9c2bc;
            border-radius: 7px;
            padding: 0.7rem 0.85rem;
            font-size: 0.86rem;
            line-height: 1.45;
            margin-bottom: 0.8rem;
        }

        .nsq-error-summary strong {
            display: block;
            font-weight: 700;
            margin-bottom: 0.25rem;
        }

        .nsq-error-summary ul {
            margin: 0.15rem 0 0 1.1rem;
            padding: 0;
        }

        /* Footer link beneath form card */
        .nsq-card-footer {
            text-align: center;
            margin-top: 1rem;
            font-size: 0.84rem;
            color: var(--nsq-ink-mute);
        }

        .nsq-card-footer a {
            color: var(--nsq-ink-soft);
            text-decoration: underline;
            text-underline-offset: 3px;
            font-weight: 500;
        }

        .nsq-card-footer a:hover {
            color: var(--nsq-blue);
        }

        .nsq-mobile-lockup {
            display: none;
            align-items: center;
            gap: 0.6rem;
            margin-bottom: 1rem;
            justify-content: center;
        }

        .nsq-reset-lockup {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 0.6rem;
            margin-bottom: 0.5rem;
        }

        /* Responsive stacking below 960px */
        @media screen and (max-width: 960px) {
            .stApp .main .block-container,
            [data-testid="stMainBlockContainer"] {
                padding: 1.5rem 1rem 2rem !important;
            }

            .st-key-nsq_auth_shell [data-testid="stHorizontalBlock"] {
                flex-direction: column !important;
                gap: 0 !important;
            }

            .st-key-nsq_auth_shell [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
                width: 100% !important;
                flex: 1 1 100% !important;
                min-width: 100% !important;
            }

            .nsq-brand-col {
                display: none !important;
            }

            .nsq-mobile-lockup {
                display: flex !important;
            }

            .st-key-nsq_auth_card,
            .st-key-nsq_reset_card {
                max-width: 520px !important;
                margin: 0 auto !important;
                padding: 1.5rem 1.25rem 1.4rem !important;
            }
        }

        @media (prefers-reduced-motion: reduce) {
            .st-key-nsq_auth_mode [data-testid="stRadio"] label[data-baseweb="radio"],
            .st-key-nsq_auth_card [data-baseweb="input"],
            .st-key-nsq_auth_card button {
                transition: none !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_brand_panel():
    """Render the left-column brand identity and authentic worksheet specimen."""
    st.markdown(
        f"""
        <div class="nsq-brand-col">
            <a class="nsq-logo-lockup" href="https://nsqassessment.com.ng/" target="_blank" rel="noopener">
                {_AUTH_LOGO_SVG}
                <span class="nsq-logo-wordmark">NSQAssessment<span class="nsq-logo-sub">by mdjibril</span></span>
            </a>
            <h1 class="nsq-hero-headline">Assessment reports built from field notes.</h1>
            <p class="nsq-hero-lead">
                Turn raw session observations into audit-ready NSQ reports mapped to Learning Outcomes and Performance Criteria, ready to export as signed Word documents.
            </p>
            <div class="nsq-specimen" aria-label="Sample worksheet excerpt">
                <div class="nsq-specimen-head">
                    <span>Sample observation excerpt</span>
                    <span class="nsq-specimen-badge">Mapped</span>
                </div>
                <div class="nsq-specimen-body">
                    <p>
                        Salmanu ran <span class="nsq-pc-tag">show vlan brief</span> on SW1 and confirmed VLANs 10, 20, and 30 were active before saving the running configuration to flash memory <span class="nsq-pc-tag">ICT/CNT/007/L2 - LO3:PC 3.2</span>.
                    </p>
                </div>
                <div class="nsq-specimen-meta">
                    <span>Observation notes to Word export</span>
                    <span>Illustrative example</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_password_strength_meter(pw):
    """Render a 5-segment horizontal strength indicator matching the palette."""
    strength, label, _raw_color, missing = _get_password_strength(pw)
    filled = max(1, round(strength * 5)) if pw else 0
    if filled <= 1:
        seg_color, text_color = "#c0392b", "#9e2c20"
    elif filled == 2:
        seg_color, text_color = "#b45309", "#8a5a00"
    elif filled == 3:
        seg_color, text_color = "#1c4fd6", "#143ca6"
    else:
        seg_color, text_color = "#1e7f43", "#1e7f43"

    segments_html = "".join(
        f'<span class="nsq-pw-seg" style="background:{seg_color if i < filled else "#dbe1e8"};"></span>'
        for i in range(5)
    )
    hint = f"Add {', '.join(missing)}" if missing and filled < 4 else "Strong password"
    st.markdown(
        f"""
        <div class="nsq-pw-meter" aria-live="polite">
            <div class="nsq-pw-segments">{segments_html}</div>
            <div class="nsq-pw-meta">
                <span class="nsq-pw-label" style="color:{text_color};">Strength: {html.escape(label)}</span>
                <span class="nsq-pw-hint">{html.escape(hint)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_field_error(message):
    st.markdown(
        f'<div class="nsq-inline-error" role="alert">{html.escape(message)}</div>',
        unsafe_allow_html=True,
    )


def _render_error_summary(errors):
    if not errors:
        return
    items = "".join(f"<li>{html.escape(msg)}</li>" for msg in errors)
    count = len(errors)
    heading = "Check 1 item before continuing" if count == 1 else f"Check {count} items before continuing"
    st.markdown(
        f'<div class="nsq-error-summary" role="alert"><strong>{heading}</strong><ul>{items}</ul></div>',
        unsafe_allow_html=True,
    )


def login_form():
    _inject_auth_styles()

    # Deep Linking: Check if the landing page or a reset link requested a specific mode
    modes = ["Login", "Sign Up", "Forgot Password"]
    default_mode = st.session_state.get("auth_mode", "Login")
    default_index = modes.index(default_mode) if default_mode in modes else 0

    mode_copy = {
        "Login": (
            "Log in to your portal",
            "Access your assessment reports, saved templates, and student portfolios.",
        ),
        "Sign Up": (
            "Create your assessor account",
            "Start with 5 free assessment reports every week. No card required.",
        ),
        "Forgot Password": (
            "Reset your password",
            "Enter your registered email and we will send a recovery link.",
        ),
    }

    with st.container(key="nsq_auth_shell"):
        left_col, right_col = st.columns([1.0, 1.1], gap="large")

        with left_col:
            _render_brand_panel()

        with right_col:
            st.markdown(
                f"""
                <div class="nsq-mobile-lockup">
                    {_AUTH_LOGO_SVG}
                    <span class="nsq-logo-wordmark">NSQAssessment<span class="nsq-logo-sub">by mdjibril</span></span>
                </div>
                """,
                unsafe_allow_html=True,
            )

            with st.container(key="nsq_auth_card"):
                # Keep radio widget value aligned with deep-linked auth_mode
                active_mode = st.session_state.get("nsq_auth_mode_radio")
                if active_mode not in modes:
                    active_mode = modes[default_index]
                    st.session_state["nsq_auth_mode_radio"] = active_mode

                heading, description = mode_copy[active_mode]
                st.markdown(
                    f'<h2 class="nsq-card-title">{html.escape(heading)}</h2>'
                    f'<p class="nsq-card-desc">{html.escape(description)}</p>',
                    unsafe_allow_html=True,
                )

                with st.container(key="nsq_auth_mode"):
                    auth_choice = st.radio(
                        "Authentication mode",
                        modes,
                        horizontal=True,
                        label_visibility="collapsed",
                        key="nsq_auth_mode_radio",
                    )
                st.session_state["auth_mode"] = auth_choice

                if auth_choice != active_mode:
                    st.rerun()

                if auth_choice == "Login":
                    with st.form("nsq_login_form", border=False):
                        email = st.text_input(
                            "Email address",
                            placeholder="name@center.edu.ng",
                            autocomplete="email",
                            key="login_email",
                        )
                        password = st.text_input(
                            "Password",
                            type="password",
                            placeholder="Enter your password",
                            autocomplete="current-password",
                            key="login_password",
                        )
                        login_submitted = st.form_submit_button(
                            "Log in",
                            type="primary",
                            use_container_width=True,
                        )

                    if login_submitted:
                        field_errors = []
                        if not _is_valid_email(email):
                            field_errors.append("Enter a valid email address.")
                        if not password:
                            field_errors.append("Enter your password.")
                        if field_errors:
                            _render_error_summary(field_errors)
                        else:
                            with st.spinner("Signing you in..."):
                                try:
                                    supabase = get_supabase()
                                    auth_res = supabase.auth.sign_in_with_password(
                                        {"email": email.strip(), "password": password}
                                    )
                                    finalize_session(auth_res.user, auth_res.session)
                                except Exception as e:
                                    st.error(_friendly_auth_error(e, context="login"))

                elif auth_choice == "Sign Up":
                    promo_code = st.session_state.get("promo_code")
                    if promo_code:
                        st.markdown(
                            f'<div class="nsq-promo-pill">Promo code applied: <span class="nsq-promo-code">{html.escape(str(promo_code))}</span></div>',
                            unsafe_allow_html=True,
                        )

                    st.markdown('<p class="nsq-section-heading">Account credentials</p>', unsafe_allow_html=True)
                    new_email = st.text_input(
                        "Email address",
                        placeholder="name@center.edu.ng",
                        autocomplete="email",
                        key="signup_email",
                    )
                    new_password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="At least 6 characters",
                        autocomplete="new-password",
                        key="signup_pw",
                    )
                    if new_password:
                        _render_password_strength_meter(new_password)

                    new_password_confirm = st.text_input(
                        "Confirm password",
                        type="password",
                        placeholder="Re-enter your password",
                        autocomplete="new-password",
                        key="signup_pw_confirm",
                    )
                    if new_password and new_password_confirm:
                        if new_password != new_password_confirm:
                            _render_field_error("Passwords do not match.")
                        else:
                            st.markdown('<div class="nsq-inline-ok">Passwords match.</div>', unsafe_allow_html=True)

                    st.markdown('<hr class="nsq-section-divider"><p class="nsq-section-heading">Assessor and center profile</p>', unsafe_allow_html=True)
                    full_name = st.text_input(
                        "Full name",
                        placeholder="e.g., Amina Bello",
                        autocomplete="name",
                        key="signup_full_name",
                    )
                    org_name = st.text_input(
                        "Organization or assessment center",
                        placeholder="e.g., Kaduna Skills Acquisition Centre",
                        autocomplete="organization",
                        help="Used for your workspace branding.",
                        key="signup_org_name",
                    )

                    col_role, col_trade = st.columns(2)
                    with col_role:
                        assessor_role = st.selectbox(
                            "NSQ role",
                            [
                                "Select your role",
                                "QAA (Quality Assurance Assessor)",
                                "IQA (Internal Quality Assessor)",
                                "EQA (External Quality Assessor)",
                            ],
                            help="Helps tailor your workspace and reporting workflow.",
                            key="signup_assessor_role",
                        )
                    with col_trade:
                        primary_trade_choice = st.text_input(
                            "Primary trade or sector",
                            placeholder="e.g., ICT, Welding, Fashion",
                            key="signup_primary_trade",
                        )

                    st.markdown('<hr class="nsq-section-divider"><p class="nsq-section-heading">Workspace details</p>', unsafe_allow_html=True)
                    col_a, col_b = st.columns(2)
                    with col_a:
                        marketing_source = st.selectbox(
                            "How did you hear about us?",
                            ["Select an option", "LinkedIn", "WhatsApp Group", "NBTE/NSQ Event", "Word of Mouth", "Search Engine", "Other"],
                            key="signup_marketing_source",
                        )
                    with col_b:
                        report_volume = st.selectbox(
                            "Monthly report volume",
                            ["1-10 reports", "11-50 reports", "51-100 reports", "100+ reports"],
                            key="signup_report_volume",
                        )

                    st.markdown('<hr class="nsq-section-divider">', unsafe_allow_html=True)
                    tos_consent = st.checkbox(
                        "I agree to the Terms of Service and Privacy Policy",
                        key="signup_tos_consent",
                    )

                    # Determine the redirect URL for email confirmation
                    site_url = get_secret(["connections", "supabase", "SITE_URL"], "SITE_URL") or "https://nsqassessment.com.ng/app"

                    if st.button("Create free account", type="primary", use_container_width=True, key="signup_submit_btn"):
                        errors = []
                        if not _is_valid_email(new_email):
                            errors.append("Enter a valid email address.")
                        if not new_password:
                            errors.append("Enter a password.")
                        elif len(new_password) < 6:
                            errors.append("Password must be at least 6 characters.")
                        if not new_password_confirm:
                            errors.append("Confirm your password.")
                        elif new_password and new_password != new_password_confirm:
                            errors.append("Passwords do not match.")
                        if not full_name.strip():
                            errors.append("Enter your full name.")
                        if not org_name.strip():
                            errors.append("Enter your organization or assessment center name.")
                        if assessor_role == "Select your role":
                            errors.append("Select your NSQ role.")
                        if not primary_trade_choice.strip():
                            errors.append("Enter your primary trade or sector.")
                        if marketing_source == "Select an option":
                            errors.append("Select how you heard about us.")
                        if not tos_consent:
                            errors.append("Agree to the Terms of Service and Privacy Policy to continue.")

                        if errors:
                            _render_error_summary(errors)
                        else:
                            with st.spinner("Creating your account..."):
                                try:
                                    supabase = get_supabase()
                                    supabase.auth.sign_up({
                                        "email": new_email.strip(),
                                        "password": new_password,
                                        "options": {
                                            "data": {
                                                "full_name": full_name.strip(),
                                                "org_name": org_name.strip(),
                                                "marketing_source": marketing_source,
                                                "primary_trade": primary_trade_choice.strip(),
                                                "monthly_volume": report_volume,
                                                "assessor_role": assessor_role.split(" ")[0],
                                                "campaign": st.session_state.get("promo_code", "direct"),
                                            },
                                            "email_redirect_to": site_url,
                                        },
                                    })
                                    st.success("Account created. Check your email inbox for the confirmation link before logging in.")
                                except Exception as e:
                                    st.error(_friendly_auth_error(e, context="signup"))

                elif auth_choice == "Forgot Password":
                    site_url = get_secret(["connections", "supabase", "SITE_URL"], "SITE_URL") or "https://nsqassessment.com.ng/app"
                    with st.form("nsq_reset_request_form", border=False):
                        reset_email = st.text_input(
                            "Registered email address",
                            placeholder="name@center.edu.ng",
                            autocomplete="email",
                            key="reset_email_input",
                        )
                        reset_submitted = st.form_submit_button(
                            "Send reset link",
                            type="primary",
                            use_container_width=True,
                        )

                    if reset_submitted:
                        if not _is_valid_email(reset_email):
                            _render_error_summary(["Enter a valid email address."])
                        else:
                            with st.spinner("Sending reset link..."):
                                try:
                                    supabase = get_supabase()
                                    supabase.auth.reset_password_for_email(
                                        reset_email.strip(),
                                        {"redirect_to": site_url},
                                    )
                                    st.success(f"If an account exists for {reset_email.strip()}, a password reset link has been sent.")
                                except Exception as e:
                                    st.error(_friendly_auth_error(e, context="reset"))

            st.markdown(
                '<div class="nsq-card-footer"><a href="https://nsqassessment.com.ng/" target="_blank" rel="noopener">Back to nsqassessment.com.ng</a></div>',
                unsafe_allow_html=True,
            )


def reset_password_form():
    """Specialized form shown only when a recovery session is active."""
    _inject_auth_styles()

    st.markdown(
        f"""
        <div class="nsq-reset-lockup">
            {_AUTH_LOGO_SVG}
            <span class="nsq-logo-wordmark">NSQAssessment<span class="nsq-logo-sub">by mdjibril</span></span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(key="nsq_reset_card"):
        st.markdown(
            '<h2 class="nsq-card-title">Set a new password</h2>'
            '<p class="nsq-card-desc">Choose a strong password for your assessor account.</p>',
            unsafe_allow_html=True,
        )

        new_pw = st.text_input(
            "New password",
            type="password",
            placeholder="At least 6 characters",
            autocomplete="new-password",
            key="recovery_new_pw",
        )
        if new_pw:
            _render_password_strength_meter(new_pw)

        confirm_pw = st.text_input(
            "Confirm new password",
            type="password",
            placeholder="Re-enter your new password",
            autocomplete="new-password",
            key="recovery_confirm_pw",
        )
        if new_pw and confirm_pw:
            if new_pw != confirm_pw:
                _render_field_error("Passwords do not match.")
            else:
                st.markdown('<div class="nsq-inline-ok">Passwords match.</div>', unsafe_allow_html=True)

        if st.button("Update password", type="primary", use_container_width=True, key="recovery_submit_btn"):
            errors = []
            if not new_pw:
                errors.append("Enter a new password.")
            elif len(new_pw) < 6:
                errors.append("Password must be at least 6 characters.")
            if new_pw and confirm_pw and new_pw != confirm_pw:
                errors.append("Passwords do not match.")
            elif not confirm_pw:
                errors.append("Confirm your new password.")

            if errors:
                _render_error_summary(errors)
            else:
                with st.spinner("Updating password..."):
                    try:
                        supabase = get_supabase()
                        supabase.auth.update_user({"password": new_pw})
                        st.success("Password updated. Redirecting to login...")
                        time.sleep(1.5)
                        st.session_state.clear()
                        st.rerun()
                    except Exception as e:
                        st.error(_friendly_auth_error(e, context="update_pw"))

        if st.button("Back to login", type="secondary", use_container_width=True, key="recovery_back_btn"):
            st.session_state.pop("reset_mode", None)
            st.session_state["auth_mode"] = "Login"
            st.rerun()

def finalize_session(user, session):
    st.session_state.clear()
    st.session_state['user_session'] = user
    st.session_state['supabase_session'] = session
    
    admin_client = get_admin_supabase()
    # Fetch profile and organization data
    profile_res = admin_client.table("user_profiles")\
        .select("role, org_role, full_name, phone, assessor_role, organizations(id, subscription_tier, credits_balance, free_credits_remaining, free_credits_reset_at, purchased_credits_remaining, master_api_key, subscription_start_date, ai_quota_used, ai_quota_reset_at, monthly_ai_quota)")\
        .eq("id", user.id).execute()
    
    # If profile is missing (e.g., trigger failed or delayed), attempt to initialize it (Self-Healing)
    if not profile_res.data:
        try:
            # metadata is stored in user_metadata for the authenticated user object
            meta = getattr(user, 'user_metadata', {}) or {}
            full_name = meta.get('full_name', 'New User')
            
            # Keep the same profile fields the signup trigger writes so we do not
            # lose attribution data if the trigger did not run for any reason.
            admin_client.table("user_profiles").upsert({
                "id": user.id,
                "email": user.email,
                "full_name": full_name,
                "phone": meta.get("phone"),
                "role": "assessor",
                "marketing_source": meta.get("marketing_source"),
                "primary_trade": meta.get("primary_trade"),
                "monthly_report_volume": meta.get("monthly_volume"),
                "assessor_role": meta.get("assessor_role")
            }).execute()
            
            # Re-fetch to include data potentially added by the trigger in the background
            profile_res = admin_client.table("user_profiles")\
                .select("role, org_role, full_name, phone, organizations(id, subscription_tier, credits_balance, free_credits_remaining, free_credits_reset_at, purchased_credits_remaining, master_api_key, subscription_start_date, ai_quota_used, ai_quota_reset_at, monthly_ai_quota)")\
                .eq("id", user.id).execute()
        except Exception as e:
            st.error(f"Login error: Could not initialize user profile. {e}")
            return

    if not profile_res.data:
        st.error("Login failed: Profile data is unavailable.")
        return

    prof = profile_res.data[0]
    # Handle case where organizations join might be None
    org = prof.get('organizations') or {}
    
    st.session_state['user_role'] = prof.get('role', 'assessor') # App Superadmin check
    st.session_state['org_role'] = prof.get('org_role', 'member') # Org level role
    st.session_state['assessor_full_name'] = prof.get('full_name')
    st.session_state['assessor_phone'] = prof.get('phone', '')
    st.session_state['assessor_role'] = prof.get('assessor_role')  # QAA, IQA, or EQA
    st.session_state['org_id'] = org.get('id', None)
    st.session_state['subscription_tier'] = org.get('subscription_tier', 'free')
    st.session_state['free_credits_remaining'] = org.get('free_credits_remaining', 5) or 0
    st.session_state['purchased_credits_remaining'] = org.get('purchased_credits_remaining', 0) or 0
    st.session_state['credits_balance'] = (
        st.session_state['free_credits_remaining']
        + st.session_state['purchased_credits_remaining']
    )
    st.session_state['free_credits_reset_at'] = org.get('free_credits_reset_at')
    st.session_state['master_api_key'] = org.get('master_api_key')
    st.session_state['subscription_start_date'] = org.get('subscription_start_date')
    st.session_state['ai_quota_used'] = org.get('ai_quota_used', 0) or 0
    st.session_state['ai_quota_reset_at'] = org.get('ai_quota_reset_at')
    st.session_state['monthly_ai_quota'] = org.get('monthly_ai_quota', 0) or 0

    org_id = org.get('id')
    # Phase 7 Tier 2: reset platform_pass monthly quota if 30 days have passed.
    if org_id and org.get('subscription_tier', 'free') == 'platform_pass':
        reset_at_str = org.get('ai_quota_reset_at')
        if reset_at_str:
            try:
                reset_at = datetime.fromisoformat(reset_at_str.replace('Z', '+00:00'))
                if datetime.now(reset_at.tzinfo) >= reset_at + timedelta(days=30):
                    admin_client.table("organizations").update(
                        {"ai_quota_used": 0, "ai_quota_reset_at": datetime.now(reset_at.tzinfo).isoformat()}
                    ).eq("id", org_id).execute()
                    st.session_state['ai_quota_used'] = 0
            except (ValueError, TypeError):
                pass
    
    st.rerun()

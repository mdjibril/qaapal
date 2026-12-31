import json
import time
from google import genai
import requests
from auth_utils import get_secret
import streamlit as st

_gemini_key_index = 0

# Premium OpenRouter models used as a platform fallback when the primary model is overloaded.
PREMIUM_FALLBACK_MODELS = [
    "anthropic/claude-3.5-sonnet",
    "openai/gpt-4o",
    "deepseek/deepseek-chat",
    "meta-llama/llama-3.3-70b-instruct",
]


def _is_premium_fallback_allowed():
    """Premium fallback applies to platform (non-BYOK) generation for lifetime/enterprise/admin and free users with purchased credits."""
    if st.session_state.get('using_byok', False):
        return False
    role = st.session_state.get('user_role', 'assessor')
    tier = st.session_state.get('subscription_tier', 'free')
    purchased = int(st.session_state.get('purchased_credits_remaining', 0) or 0)
    if role == 'admin' or tier in ('lifetime', 'enterprise'):
        return True
    return tier == 'free' and purchased > 0


def _openrouter_premium_fallback(prompt, system_prompt):
    """Rotate through the premium OpenRouter models using the platform key. Returns a result or None."""
    or_key = get_secret(["OPENROUTER_API_KEY"], "OPENROUTER_API_KEY")
    if not or_key:
        return None
    or_keys = [k.strip() for k in str(or_key).split(',') if k.strip()]
    for fallback_model in PREMIUM_FALLBACK_MODELS:
        st.toast(f"Primary model overloaded. Trying {fallback_model}...", icon=":material/warning:")
        result = validate_and_generate("OpenRouter", fallback_model, or_keys, prompt, system_prompt, allow_fallback=False)
        if "API_ERROR" not in str(result):
            return result
    return None

# --- MODULAR AI ROUTER WITH AUTO-DISCOVERY ---
def validate_and_generate(provider, model_name, api_keys, prompt=None, system_prompt=None, allow_fallback=True):
    """
    Handles API calls with dynamic model discovery for Gemini
    to avoid 404 and naming convention errors.
    Implements simple API key rotation for Gemini if multiple keys are provided.
    """
    global _gemini_key_index

    if isinstance(api_keys, str):
        api_keys = [api_keys.strip()]
    api_keys = [k.strip() for k in api_keys if k.strip()]

    if not api_keys:
        return "API_ERROR: No API keys provided for the selected provider."

    try:
        if provider == "Gemini":
            num_keys = len(api_keys)
            _gemini_key_index %= num_keys
            last_error = None
            for _ in range(num_keys):
                current_key_index = _gemini_key_index
                current_api_key = api_keys[current_key_index]
                
                try:
                    client = genai.Client(api_key=current_api_key)

                    if prompt:
                        response = client.models.generate_content(
                            model=model_name, 
                            contents=prompt,
                            config={'system_instruction': system_prompt}
                        )
                        return response.text
                    else:
                        client.models.generate_content(
                            model=model_name,
                            contents="Ping",
                            config={"max_output_tokens": 1}
                        )
                        return f"Connected: {model_name}"
                except Exception as e:
                    last_error = str(e)
                    _gemini_key_index = (current_key_index + 1) % num_keys
                    # If more keys are available, try the next one.
                    if num_keys > 1:
                        continue
                    # Single key failed; keep the error but still run fallbacks below.

            if last_error:
                if "429" in last_error:
                    return "API_ERROR: The free AI service is currently at capacity. Please try again in a minute."
                return f"API_ERROR: {last_error}"
            return "API_ERROR: All available Gemini keys were exhausted and no fallback was found."

        elif provider == "OpenRouter":
            headers = {
                "Authorization": f"Bearer {api_keys[0]}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:8501", 
            }
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt if prompt else "Hello"})

            data = {
                "model": model_name,
                "messages": messages
            }

            max_attempts = 3
            retry_delays = [2, 5]
            response = None
            for attempt in range(max_attempts):
                try:
                    response = requests.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers=headers,
                        data=json.dumps(data),
                        timeout=(10, 180),
                    )
                    break
                except requests.exceptions.ReadTimeout:
                    if attempt < max_attempts - 1:
                        time.sleep(retry_delays[attempt])
                        continue
                    break

            if response is not None and response.status_code == 200:
                return response.json()['choices'][0]['message']['content'] if prompt else f"Connected: {model_name}"

            if prompt and allow_fallback:
                if _is_premium_fallback_allowed():
                    premium_result = _openrouter_premium_fallback(prompt, system_prompt)
                    if premium_result:
                        return premium_result
                gemini_key_raw = get_secret(["INTERNAL_AI_KEY"], "INTERNAL_AI_KEY")
                if gemini_key_raw:
                    gemini_keys = [k.strip() for k in str(gemini_key_raw).split(',') if k.strip()]
                    gemini_model = "gemini-3.5-flash"
                    st.toast(f"OpenRouter failed. Attempting Gemini ({gemini_model}) fallback...", icon=":material/warning:")
                    return validate_and_generate("Gemini", gemini_model, gemini_keys, prompt, system_prompt, allow_fallback=False)

            if response is not None:
                return f"API_ERROR: {response.status_code} - {response.text}"
            return "API_ERROR: OpenRouter request timed out after multiple attempts."

    except Exception as e:
        return f"API_ERROR: {str(e)}"
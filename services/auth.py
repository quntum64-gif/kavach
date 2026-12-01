"""Firebase Authentication REST API integration (server-side only), rate limiting, and inactivity timeout."""

from __future__ import annotations

import hmac
import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st

_LOG = logging.getLogger("docushield.auth")
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_MAX_FAILED_ATTEMPTS = 5
_LOCKOUT_SECONDS = 60


@dataclass
class AuthOutcome:
    success: bool
    user: Optional[Dict[str, Any]] = None
    message: str = ""


def read_config_secret(key: str, default: str = "") -> str:
    """Resolve configuration via st.secrets.get() or os.getenv() (supports local & Render)."""
    try:
        val = st.secrets.get(key)
        if val is not None and str(val).strip():
            return str(val).strip()
    except Exception:
        pass
    env_val = os.getenv(key)
    if env_val is not None and env_val.strip():
        return env_val.strip()
    return default


def get_firebase_web_api_key() -> str:
    """Read FIREBASE_WEB_API_KEY strictly on the server."""
    return read_config_secret("FIREBASE_WEB_API_KEY", "")


def get_session_timeout_seconds() -> int:
    """Return configurable inactivity timeout in seconds (default 30 minutes)."""
    raw = read_config_secret("SESSION_TIMEOUT_MINUTES", "30")
    try:
        mins = max(1, int(raw))
    except ValueError:
        mins = 30
    return mins * 60


def check_and_touch_inactivity() -> bool:
    """Return True if session expired due to inactivity; otherwise update last_activity_ts."""
    user = st.session_state.get("user")
    if not user:
        return False
    now = time.time()
    last_ts = st.session_state.get("last_activity_ts")
    timeout_s = get_session_timeout_seconds()
    if isinstance(last_ts, (int, float)) and (now - last_ts) > timeout_s:
        st.session_state["user"] = None
        st.session_state["last_activity_ts"] = None
        st.session_state["session_expired"] = True
        return True
    st.session_state["last_activity_ts"] = now
    return False


def validate_email_format(email: str) -> bool:
    return bool(_EMAIL_RE.match((email or "").strip()))


def is_demo_mode_enabled() -> bool:
    return read_config_secret("ALLOW_DEMO_USER", "false").lower() in ("1", "true", "yes", "on")


def get_auth_provider_mode() -> str:
    """Return active authentication backend ('firebase', 'local_secret', or 'unconfigured')."""
    if get_firebase_web_api_key():
        return "firebase"
    if read_config_secret("AUTH_USERS_JSON") or read_config_secret("ADMIN_PASSWORD"):
        return "local_secret"
    _LOG.warning("Authentication unconfigured: neither FIREBASE_WEB_API_KEY nor fallback credentials set.")
    return "unconfigured"


def check_rate_limit() -> Tuple[bool, int]:
    """Server-side tracking for consecutive failed attempts (5 attempts -> 60s cooldown)."""
    now = time.time()
    failures: List[float] = [
        ts for ts in st.session_state.get("_auth_failures", []) if (now - ts) <= _LOCKOUT_SECONDS
    ]
    st.session_state["_auth_failures"] = failures
    if len(failures) >= _MAX_FAILED_ATTEMPTS:
        remaining = max(1, int(_LOCKOUT_SECONDS - (now - failures[0])))
        return True, remaining
    return False, 0


def record_failed_attempt() -> None:
    failures: List[float] = st.session_state.get("_auth_failures", [])
    failures.append(time.time())
    st.session_state["_auth_failures"] = failures[-10:]


def clear_failed_attempts() -> None:
    st.session_state["_auth_failures"] = []


def _map_firebase_error(raw_msg: str) -> str:
    code = (raw_msg or "").split(":")[0].strip().upper()
    mapping = {
        "EMAIL_EXISTS": "An account with this email already exists.",
        "INVALID_LOGIN_CREDENTIALS": "Incorrect email or password.",
        "EMAIL_NOT_FOUND": "Incorrect email or password.",
        "INVALID_PASSWORD": "Incorrect email or password.",
        "INVALID_EMAIL": "Please enter a valid email address.",
        "WEAK_PASSWORD": "Password is too weak. Use at least 8 characters.",
        "TOO_MANY_ATTEMPTS_TRY_LATER": "Too many failed attempts. Please wait a few minutes and try again.",
        "USER_DISABLED": "This account has been disabled. Contact your administrator.",
        "OPERATION_NOT_ALLOWED": "Email/Password sign-in is disabled for this project.",
    }
    return mapping.get(code, "Unable to complete sign-in right now. Please try again.")


def _firebase_rest_post(endpoint: str, api_key: str, payload: Dict[str, Any]) -> Tuple[bool, Dict[str, Any], str]:
    url = f"https://identitytoolkit.googleapis.com/v1/{endpoint}?key={api_key}"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return True, json.loads(resp.read().decode("utf-8")), ""
    except urllib.error.HTTPError as exc:
        try:
            err_json = json.loads(exc.read().decode("utf-8"))
            raw_msg = err_json.get("error", {}).get("message", "AUTH_ERROR")
        except Exception:
            raw_msg = "AUTH_ERROR"
        _LOG.info("Firebase Auth REST rejected %s: %s", endpoint, raw_msg)
        return False, {}, _map_firebase_error(raw_msg)
    except Exception as exc:
        _LOG.error("Firebase Auth network failure on %s: %s", endpoint, exc)
        return False, {}, "Unable to reach the authentication service. Please check your connection."


def _verify_local_secret_fallback(email: str, password: str) -> AuthOutcome:
    """Verify against optional bcrypt AUTH_USERS_JSON or env credentials when Firebase Web Key absent."""
    raw_users = read_config_secret("AUTH_USERS_JSON", "")
    if raw_users:
        try:
            users_map = json.loads(raw_users)
            rec = users_map.get(email.lower()) or users_map.get(email)
            if isinstance(rec, dict) and rec.get("password_hash"):
                import bcrypt

                if bcrypt.checkpw(password.encode("utf-8"), str(rec["password_hash"]).encode("utf-8")):
                    return AuthOutcome(
                        success=True,
                        user={
                            "uid": f"local-{abs(hash(email.lower())) % 100000}",
                            "email": email.lower(),
                            "display_name": rec.get("name") or email.split("@")[0].title(),
                            "provider": "bcrypt_secret",
                            "is_demo": False,
                        },
                    )
        except Exception as exc:
            _LOG.warning("Fallback bcrypt verification error: %s", exc)

    adm_user = read_config_secret("ADMIN_USERNAME", "")
    adm_pass = read_config_secret("ADMIN_PASSWORD", "")
    if adm_pass and hmac.compare_digest(password, adm_pass):
        if not adm_user or hmac.compare_digest(email.lower(), adm_user.lower()):
            return AuthOutcome(
                success=True,
                user={
                    "uid": f"admin-{adm_user or 'operator'}",
                    "email": email,
                    "display_name": adm_user or email.split("@")[0].title(),
                    "provider": "env_secret",
                    "is_demo": False,
                },
            )
    return AuthOutcome(False, message="Incorrect email or password.")


def sign_in_email_password(email: str, password: str) -> AuthOutcome:
    """Authenticate email & password strictly via Python (never exposes API keys to browser)."""
    locked, wait_s = check_rate_limit()
    if locked:
        return AuthOutcome(False, message=f"Too many attempts. Please wait {wait_s}s and try again.")

    clean_email = (email or "").strip()
    if not clean_email or not password:
        return AuthOutcome(False, message="Please enter your email and password.")

    api_key = get_firebase_web_api_key()
    if api_key:
        ok, data, err = _firebase_rest_post(
            "accounts:signInWithPassword",
            api_key,
            {"email": clean_email, "password": password, "returnSecureToken": True},
        )
        if not ok:
            record_failed_attempt()
            return AuthOutcome(False, message=err)
        clear_failed_attempts()
        return AuthOutcome(
            success=True,
            user={
                "uid": data.get("localId"),
                "email": data.get("email", clean_email),
                "display_name": data.get("displayName") or clean_email.split("@")[0].title(),
                "provider": "firebase_password",
                "id_token": data.get("idToken"),
                "is_demo": False,
            },
        )

    if get_auth_provider_mode() == "local_secret":
        outcome = _verify_local_secret_fallback(clean_email, password)
        if outcome.success:
            clear_failed_attempts()
        else:
            record_failed_attempt()
        return outcome

    _LOG.warning("Sign-in attempted while auth provider is unconfigured.")
    return AuthOutcome(False, message="Sign-in is being set up. Please contact the administrator.")


def create_account_email_password(email: str, password: str, display_name: str = "") -> AuthOutcome:
    """Create account via accounts:signUp and persist display name via accounts:update."""
    locked, wait_s = check_rate_limit()
    if locked:
        return AuthOutcome(False, message=f"Too many attempts. Please wait {wait_s}s and try again.")

    clean_email = (email or "").strip()
    if not validate_email_format(clean_email):
        return AuthOutcome(False, message="Please enter a valid email address.")
    if len(password or "") < 8:
        return AuthOutcome(False, message="Password must be at least 8 characters long.")

    api_key = get_firebase_web_api_key()
    if not api_key:
        _LOG.warning("Sign-up attempted without FIREBASE_WEB_API_KEY configured.")
        return AuthOutcome(False, message="Sign-in is being set up. Please contact the administrator.")

    ok, data, err = _firebase_rest_post(
        "accounts:signUp",
        api_key,
        {"email": clean_email, "password": password, "returnSecureToken": True},
    )
    if not ok:
        record_failed_attempt()
        return AuthOutcome(False, message=err)

    id_token = data.get("idToken", "")
    final_name = (display_name or "").strip() or clean_email.split("@")[0].title()
    if id_token and final_name:
        _firebase_rest_post(
            "accounts:update",
            api_key,
            {"idToken": id_token, "displayName": final_name, "returnSecureToken": True},
        )

    clear_failed_attempts()
    return AuthOutcome(
        success=True,
        user={
            "uid": data.get("localId"),
            "email": data.get("email", clean_email),
            "display_name": final_name,
            "provider": "firebase_password",
            "id_token": id_token,
            "is_demo": False,
        },
        message="Account created successfully.",
    )


def send_password_reset(email: str) -> Tuple[bool, str]:
    """Trigger password reset email using Firebase accounts:sendOobCode."""
    clean_email = (email or "").strip()
    if not validate_email_format(clean_email):
        return False, "Please enter a valid email address."

    api_key = get_firebase_web_api_key()
    if not api_key:
        _LOG.warning("Password reset attempted without FIREBASE_WEB_API_KEY configured.")
        return False, "Sign-in is being set up. Please contact the administrator."

    ok, _data, err = _firebase_rest_post(
        "accounts:sendOobCode",
        api_key,
        {"requestType": "PASSWORD_RESET", "email": clean_email},
    )
    if ok:
        return True, f"Password reset email sent to {clean_email}."
    return False, err


def sign_in_demo_user() -> Optional[Dict[str, Any]]:
    """Return read-only demo session user behind ALLOW_DEMO_USER config flag."""
    if not is_demo_mode_enabled():
        return None
    return {
        "uid": "demo-readonly-user",
        "email": "demo@docushield.local",
        "display_name": "Demo Analyst",
        "provider": "demo_readonly",
        "is_demo": True,
    }

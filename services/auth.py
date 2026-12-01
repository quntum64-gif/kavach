"""Firebase Authentication (REST + Admin SDK) with bcrypt secret fallback and login rate-limiting."""

from __future__ import annotations

import hmac
import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_MAX_FAILED_ATTEMPTS = 5
_LOCKOUT_SECONDS = 60


@dataclass
class AuthOutcome:
    success: bool
    user: Optional[Dict[str, Any]] = None
    message: str = ""


def read_config_secret(key: str, default: str = "") -> str:
    """Resolve configuration strictly from environment variables or st.secrets (never hardcoded)."""
    env_val = os.getenv(key, "").strip()
    if env_val:
        return env_val
    try:
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return default


def validate_email_format(email: str) -> bool:
    return bool(_EMAIL_RE.match((email or "").strip()))


def is_demo_mode_enabled() -> bool:
    return read_config_secret("ALLOW_DEMO_USER", "false").lower() in ("1", "true", "yes", "on")


def get_auth_provider_mode() -> str:
    """Detect whether Firebase Web Auth, bcrypt secret users, or unconfigured mode is active."""
    if read_config_secret("FIREBASE_WEB_API_KEY"):
        return "firebase"
    if read_config_secret("AUTH_USERS_JSON") or read_config_secret("ADMIN_PASSWORD"):
        return "local_bcrypt"
    return "unconfigured"


def check_rate_limit() -> Tuple[bool, int]:
    """Return (is_locked, seconds_remaining) based on recent consecutive failed attempts."""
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
            data = json.loads(resp.read().decode("utf-8"))
            return True, data, ""
    except urllib.error.HTTPError as exc:
        try:
            err_json = json.loads(exc.read().decode("utf-8"))
            raw_msg = err_json.get("error", {}).get("message", "AUTH_ERROR")
        except Exception:
            raw_msg = "AUTH_ERROR"
        friendly = {
            "INVALID_LOGIN_CREDENTIALS": "Incorrect email or password.",
            "EMAIL_NOT_FOUND": "Incorrect email or password.",
            "INVALID_PASSWORD": "Incorrect email or password.",
            "USER_DISABLED": "This account has been disabled by an administrator.",
            "EMAIL_EXISTS": "An account with this email already exists.",
            "WEAK_PASSWORD : Password should be at least 6 characters": "Password must be at least 6 characters.",
            "TOO_MANY_ATTEMPTS_TRY_LATER": "Too many failed attempts. Please try again shortly.",
        }.get(raw_msg, f"Authentication error: {raw_msg}")
        return False, {}, friendly
    except Exception as exc:
        return False, {}, f"Unable to reach authentication service: {exc}"


def _verify_bcrypt_or_secret(email: str, password: str) -> AuthOutcome:
    """Fallback credential check against bcrypt-hashed secret JSON or env credentials."""
    raw_users = read_config_secret("AUTH_USERS_JSON", "")
    if raw_users:
        try:
            users_map = json.loads(raw_users)
            rec = users_map.get(email.lower()) or users_map.get(email)
            if isinstance(rec, dict) and rec.get("password_hash"):
                import bcrypt

                pw_hash = str(rec["password_hash"]).encode("utf-8")
                if bcrypt.checkpw(password.encode("utf-8"), pw_hash):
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
        except Exception:
            pass

    # Legacy ADMIN_USERNAME / ADMIN_PASSWORD compatibility via st.secrets / env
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
    return AuthOutcome(success=False, message="Incorrect email or password.")


def sign_in_email_password(email: str, password: str) -> AuthOutcome:
    """Authenticate user via Firebase Auth REST API or configured bcrypt secrets."""
    locked, wait_s = check_rate_limit()
    if locked:
        return AuthOutcome(False, message=f"Too many failed login attempts. Try again in {wait_s}s.")

    api_key = read_config_secret("FIREBASE_WEB_API_KEY", "")
    if api_key:
        ok, data, err = _firebase_rest_post(
            "accounts:signInWithPassword",
            api_key,
            {"email": email.strip(), "password": password, "returnSecureToken": True},
        )
        if not ok:
            record_failed_attempt()
            return AuthOutcome(False, message=err)
        clear_failed_attempts()
        return AuthOutcome(
            success=True,
            user={
                "uid": data.get("localId"),
                "email": data.get("email", email.strip()),
                "display_name": data.get("displayName") or email.strip().split("@")[0].title(),
                "provider": "firebase_password",
                "id_token": data.get("idToken"),
                "is_demo": False,
            },
        )

    outcome = _verify_bcrypt_or_secret(email.strip(), password)
    if outcome.success:
        clear_failed_attempts()
    else:
        record_failed_attempt()
    return outcome


def create_account_email_password(email: str, password: str, display_name: str = "") -> AuthOutcome:
    """Register a new account via Firebase Auth REST API."""
    api_key = read_config_secret("FIREBASE_WEB_API_KEY", "")
    if not api_key:
        return AuthOutcome(
            False,
            message="Account registration requires FIREBASE_WEB_API_KEY configured in st.secrets or environment variables.",
        )
    ok, data, err = _firebase_rest_post(
        "accounts:signUp",
        api_key,
        {"email": email.strip(), "password": password, "returnSecureToken": True},
    )
    if not ok:
        return AuthOutcome(False, message=err)
    return AuthOutcome(
        success=True,
        user={
            "uid": data.get("localId"),
            "email": data.get("email", email.strip()),
            "display_name": display_name.strip() or email.strip().split("@")[0].title(),
            "provider": "firebase_password",
            "id_token": data.get("idToken"),
            "is_demo": False,
        },
        message="Account created and signed in.",
    )


def send_password_reset(email: str) -> Tuple[bool, str]:
    """Send password reset email through Firebase Authentication."""
    api_key = read_config_secret("FIREBASE_WEB_API_KEY", "")
    if not api_key:
        return False, "Password reset requires FIREBASE_WEB_API_KEY configured in secrets."
    ok, _data, err = _firebase_rest_post(
        "accounts:sendOobCode",
        api_key,
        {"requestType": "PASSWORD_RESET", "email": email.strip()},
    )
    if ok:
        return True, f"Password reset email sent to {email.strip()}."
    return False, err


def sign_in_demo_user() -> Optional[Dict[str, Any]]:
    """Return read-only demo session user when ALLOW_DEMO_USER config flag is enabled."""
    if not is_demo_mode_enabled():
        return None
    return {
        "uid": "demo-readonly-user",
        "email": "demo@docushield.local",
        "display_name": "Demo Analyst",
        "provider": "demo_readonly",
        "is_demo": True,
    }

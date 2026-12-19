"""Firebase Authentication (REST API + Firebase Admin/Firestore PBKDF2 fallback), rate limiting & inactivity timeout."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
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


def _get_firestore_db():
    """Return active Firestore client if Firebase Admin SDK is connected."""
    try:
        from services.firestore import get_firestore_service

        svc = get_firestore_service()
        if svc and svc.is_connected:
            return svc._db
    except Exception:
        pass
    return None


def _get_session_signing_key() -> Optional[bytes]:
    """Derive HMAC signing key from server-configured secrets without hardcoded fallback."""
    secret = (
        read_config_secret("SESSION_SECRET", "")
        or read_config_secret("FIREBASE_WEB_API_KEY", "")
        or read_config_secret("ADMIN_PASSWORD", "")
    )
    if not secret:
        return None
    return hashlib.sha256(f"{secret}|doclocker-sid-v1".encode("utf-8")).digest()


def issue_session_token(user: Dict[str, Any]) -> Optional[str]:
    """Return a short-lived HMAC-signed session token so container swaps don't reset active logins."""
    import base64

    key = _get_session_signing_key()
    if not key or not isinstance(user, dict):
        return None
    payload = {
        "uid": str(user.get("uid") or ""),
        "email": str(user.get("email") or ""),
        "display_name": str(user.get("display_name") or "Analyst"),
        "provider": str(user.get("provider") or "session"),
        "is_demo": bool(user.get("is_demo", False)),
        "exp": int(time.time()) + get_session_timeout_seconds(),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(key, b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify HMAC signature and expiry of a persisted session token."""
    import base64

    key = _get_session_signing_key()
    if not key or not token or "." not in token:
        return None
    try:
        b64, sig = token.split(".", 1)
        expected = hmac.new(key, b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp") or 0) <= int(time.time()):
            return None
        return {
            "uid": str(payload.get("uid") or ""),
            "email": str(payload.get("email") or ""),
            "display_name": str(payload.get("display_name") or "Analyst"),
            "provider": str(payload.get("provider") or "session"),
            "is_demo": bool(payload.get("is_demo", False)),
        }
    except Exception:
        return None


def persist_session_token(user: Dict[str, Any]) -> None:
    """Store signed session token in query params so WebSocket reconnects preserve auth."""
    tok = issue_session_token(user)
    if not tok:
        return
    try:
        st.query_params["_sid"] = tok
    except Exception:
        pass


def clear_persisted_session_token() -> None:
    """Remove signed session token from query params on logout or session expiry."""
    try:
        if "_sid" in st.query_params:
            del st.query_params["_sid"]
    except Exception:
        pass


def restore_session_from_token() -> bool:
    """Restore st.session_state['user'] from valid _sid token after reconnect/deploy cutover."""
    if st.session_state.get("user"):
        return True
    try:
        tok = st.query_params.get("_sid", "")
    except Exception:
        return False
    if not tok:
        return False
    user = verify_session_token(str(tok))
    if not user:
        clear_persisted_session_token()
        return False
    st.session_state["user"] = user
    st.session_state["analyst_id"] = user.get("display_name") or "Analyst"
    st.session_state["last_activity_ts"] = time.time()
    return True


def clear_user_session_state() -> None:
    """Clear authenticated session keys cleanly on Logout / Sign Out."""
    clear_persisted_session_token()
    for _k in (
        "user",
        "last_activity_ts",
        "_login_feedback",
        "_last_login_nonce",
        "_active_owner_uid",
        "session_results",
        "last_analysis",
        "last_input_payload",
        "selected_report_doc_id",
        "_fb_records_session",
        "_fb_records_session_owner",
        "_fb_records_session_gen",
        "_merged_records_cache",
        "_warm_loaded",
        "global_search",
    ):
        st.session_state.pop(_k, None)


def get_session_timeout_seconds() -> int:
    try:
        pref_mins = st.session_state.get("pref_session_timeout_mins")
        if pref_mins is not None:
            return max(5, int(pref_mins)) * 60
    except Exception:
        pass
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
        clear_persisted_session_token()
        st.session_state["user"] = None
        st.session_state["last_activity_ts"] = None
        st.session_state["session_expired"] = True
        return True
    st.session_state["last_activity_ts"] = now
    return False


def validate_email_format(email: str) -> bool:
    return bool(_EMAIL_RE.match((email or "").strip()))


def is_demo_mode_enabled() -> bool:
    raw = read_config_secret("ALLOW_DEMO_USER", "")
    if raw:
        return raw.lower() in ("1", "true", "yes", "on")
    # Default demo button visible when neither Web API Key nor Firestore is configured
    return get_auth_provider_mode() == "unconfigured"


def get_auth_provider_mode() -> str:
    """Return active authentication backend ('firebase', 'firestore_admin', 'local_secret', or 'unconfigured')."""
    if get_firebase_web_api_key():
        return "firebase"
    if _get_firestore_db() is not None:
        return "firestore_admin"
    if read_config_secret("AUTH_USERS_JSON") or read_config_secret("ADMIN_PASSWORD"):
        return "local_secret"
    _LOG.warning("Authentication unconfigured: no Firebase Web API Key or Firestore connection available.")
    return "unconfigured"


def check_rate_limit() -> Tuple[bool, int]:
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


def _hash_password_pbkdf2(password: str, salt_hex: Optional[str] = None) -> Tuple[str, str]:
    """Hash password with 200,000-round PBKDF2-HMAC-SHA256 and random 16-byte salt."""
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return salt.hex(), dk.hex()


def _verify_password_pbkdf2(password: str, salt_hex: str, digest_hex: str) -> bool:
    try:
        _, check = _hash_password_pbkdf2(password, salt_hex)
        return hmac.compare_digest(check, digest_hex)
    except Exception:
        return False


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


def _firestore_doc_id(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()[:28]


def _run_bounded(fn, timeout_sec: float = 7.0):
    """Execute a blocking SDK call on a daemon thread with a strict wall-clock cap."""
    result_box: List[Any] = []
    err_box: List[BaseException] = []

    def _target() -> None:
        try:
            result_box.append(fn())
        except BaseException as exc:
            err_box.append(exc)

    th = threading.Thread(target=_target, daemon=True)
    th.start()
    th.join(timeout=timeout_sec)
    if th.is_alive():
        raise TimeoutError(f"Operation timed out after {timeout_sec:.1f}s")
    if err_box:
        raise err_box[0]
    return result_box[0] if result_box else None


def _fs_get_doc(doc_ref, timeout_sec: float = 6.0):
    """Read a Firestore DocumentSnapshot without waiting for multi-minute gRPC retries."""
    def _call():
        try:
            return doc_ref.get(retry=None, timeout=timeout_sec)
        except TypeError:
            try:
                return doc_ref.get(timeout=timeout_sec)
            except TypeError:
                return doc_ref.get()

    return _run_bounded(_call, timeout_sec=timeout_sec + 1.5)


def _fs_set_doc(doc_ref, payload: Dict[str, Any], merge: bool = False, timeout_sec: float = 6.0) -> None:
    """Write a Firestore document with a strict wall-clock cap."""
    def _call():
        kw: Dict[str, Any] = {}
        if merge:
            kw["merge"] = True
        try:
            return doc_ref.set(payload, retry=None, timeout=timeout_sec, **kw)
        except TypeError:
            try:
                return doc_ref.set(payload, timeout=timeout_sec, **kw)
            except TypeError:
                return doc_ref.set(payload, **kw)

    _run_bounded(_call, timeout_sec=timeout_sec + 1.5)


def _verify_local_secret_fallback(email: str, password: str) -> AuthOutcome:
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
    """Authenticate email & password strictly on the server via REST API or Firestore/Admin SDK."""
    locked, wait_s = check_rate_limit()
    if locked:
        return AuthOutcome(False, message=f"Too many attempts. Please wait {wait_s}s and try again.")

    clean_email = (email or "").strip().lower()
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

    # Layer 2: Connected Cloud Firestore salted PBKDF2 account store (zero extra config required)
    db = _get_firestore_db()
    if db is not None:
        try:
            acct_ref = db.collection("auth_accounts").document(_firestore_doc_id(clean_email))
            doc_ref = _fs_get_doc(acct_ref, timeout_sec=6.0)
            if doc_ref and doc_ref.exists:
                data = doc_ref.to_dict() or {}
                if _verify_password_pbkdf2(password, str(data.get("salt", "")), str(data.get("password_hash", ""))):
                    clear_failed_attempts()
                    return AuthOutcome(
                        success=True,
                        user={
                            "uid": data.get("uid") or _firestore_doc_id(clean_email),
                            "email": clean_email,
                            "display_name": data.get("display_name") or clean_email.split("@")[0].title(),
                            "provider": "firestore_pbkdf2",
                            "is_demo": False,
                        },
                    )
        except TimeoutError:
            _LOG.warning("Firestore account lookup timed out.")
            if not (read_config_secret("AUTH_USERS_JSON") or read_config_secret("ADMIN_PASSWORD")):
                return AuthOutcome(False, message="Authentication database timed out. Please try again in a moment.")
        except Exception as exc:
            _LOG.warning("Firestore account lookup failed: %s", exc)

    if read_config_secret("AUTH_USERS_JSON") or read_config_secret("ADMIN_PASSWORD"):
        outcome = _verify_local_secret_fallback(clean_email, password)
        if outcome.success:
            clear_failed_attempts()
            return outcome

    record_failed_attempt()
    if get_auth_provider_mode() == "unconfigured":
        return AuthOutcome(False, message="Sign-in is being set up. Please contact the administrator.")
    return AuthOutcome(False, message="Incorrect email or password.")


def create_account_email_password(email: str, password: str, display_name: str = "") -> AuthOutcome:
    """Register user via Firebase Auth REST API or Firebase Admin + Cloud Firestore."""
    locked, wait_s = check_rate_limit()
    if locked:
        return AuthOutcome(False, message=f"Too many attempts. Please wait {wait_s}s and try again.")

    clean_email = (email or "").strip().lower()
    if not validate_email_format(clean_email):
        return AuthOutcome(False, message="Please enter a valid email address.")
    if len(password or "") < 8:
        return AuthOutcome(False, message="Password must be at least 8 characters long.")

    final_name = (display_name or "").strip() or clean_email.split("@")[0].title()
    api_key = get_firebase_web_api_key()
    if api_key:
        ok, data, err = _firebase_rest_post(
            "accounts:signUp",
            api_key,
            {"email": clean_email, "password": password, "returnSecureToken": True},
        )
        if not ok:
            record_failed_attempt()
            return AuthOutcome(False, message=err)
        id_token = data.get("idToken", "")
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

    # Layer 2: Connected Cloud Firestore + Firebase Admin Auth (works with firebase-key.json alone!)
    db = _get_firestore_db()
    if db is not None:
        doc_key = _firestore_doc_id(clean_email)
        try:
            acct_ref = db.collection("auth_accounts").document(doc_key)
            acct_snap = _fs_get_doc(acct_ref, timeout_sec=6.0)
            if acct_snap and acct_snap.exists:
                return AuthOutcome(False, message="An account with this email already exists. Try signing in.")

            uid = doc_key
            # Run Firebase Admin user sync under a tight 3.5s cap so cold identitytoolkit latency never stalls signup
            adm_err_holder: List[str] = []
            adm_uid_holder: List[str] = []

            def _sync_fb_admin_user() -> None:
                try:
                    from firebase_admin import auth as fb_admin_auth

                    fb_user = fb_admin_auth.create_user(
                        email=clean_email,
                        password=password,
                        display_name=final_name,
                    )
                    adm_uid_holder.append(fb_user.uid)
                except Exception as adm_exc:
                    if "EMAIL_EXISTS" in str(adm_exc).upper() or "already exists" in str(adm_exc).lower():
                        adm_err_holder.append("EXISTS")
                    else:
                        _LOG.info("Firebase Admin Auth sync skipped, using Firestore credential vault: %s", adm_exc)

            adm_t = threading.Thread(target=_sync_fb_admin_user, daemon=True)
            adm_t.start()
            adm_t.join(timeout=3.5)
            if adm_err_holder:
                return AuthOutcome(False, message="An account with this email already exists. Try signing in.")
            if adm_uid_holder:
                uid = adm_uid_holder[0]

            salt_hex, hash_hex = _hash_password_pbkdf2(password)
            now_iso = datetime.now(timezone.utc).isoformat()
            acct_payload = {
                "uid": uid,
                "email": clean_email,
                "display_name": final_name,
                "salt": salt_hex,
                "password_hash": hash_hex,
                "created_at": now_iso,
            }
            _fs_set_doc(acct_ref, acct_payload, timeout_sec=6.0)
            users_ref = db.collection("users").document(uid)
            users_payload = {"analyst_id": final_name, "email": clean_email, "created_at": now_iso}

            def _write_user_profile() -> None:
                try:
                    _fs_set_doc(users_ref, users_payload, merge=True, timeout_sec=6.0)
                except Exception as prof_exc:
                    _LOG.info("Background user profile sync skipped: %s", prof_exc)

            threading.Thread(target=_write_user_profile, daemon=True).start()
            clear_failed_attempts()
            return AuthOutcome(
                success=True,
                user={
                    "uid": uid,
                    "email": clean_email,
                    "display_name": final_name,
                    "provider": "firestore_pbkdf2",
                    "is_demo": False,
                },
                message="Account created successfully.",
            )
        except TimeoutError:
            _LOG.error("Firestore sign-up timed out.")
            return AuthOutcome(False, message="Database connection timed out. Please try again.")
        except Exception as exc:
            _LOG.error("Firestore sign-up failed cleanly: %s", exc)
            return AuthOutcome(False, message="Unable to create account right now. Please try again.")

    _LOG.warning("Sign-up attempted without FIREBASE_WEB_API_KEY or Firestore configured.")
    return AuthOutcome(False, message="Sign-in is being set up. Please contact the administrator.")


def send_password_reset(email: str) -> Tuple[bool, str]:
    clean_email = (email or "").strip().lower()
    if not validate_email_format(clean_email):
        return False, "Please enter a valid email address."

    api_key = get_firebase_web_api_key()
    if api_key:
        ok, _data, err = _firebase_rest_post(
            "accounts:sendOobCode",
            api_key,
            {"requestType": "PASSWORD_RESET", "email": clean_email},
        )
        if ok:
            return True, f"Password reset email sent to {clean_email}."
        return False, err

    return (
        False,
        "Self-service email reset requires `FIREBASE_WEB_API_KEY`. Contact your workspace administrator to reset access.",
    )


def sign_in_demo_user() -> Optional[Dict[str, Any]]:
    if not is_demo_mode_enabled():
        return None
    return {
        "uid": "demo-readonly-user",
        "email": "demo@doclocker.local",
        "display_name": "Demo Analyst",
        "provider": "demo_readonly",
        "is_demo": True,
    }

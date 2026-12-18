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
_MAX_UPLOAD_PER_MINUTE = 25
_REVOKED_JTIS: set[str] = set()
_COMMON_PASSWORDS = frozenset(
    {
        "12345678",
        "123456789",
        "1234567890",
        "password",
        "password123",
        "password1234",
        "qwerty1234",
        "qwertyuiop",
        "admin12345",
        "welcome123",
        "letmein123",
        "iloveyou12",
        "abc1234567",
        "doclocker123",
        "0000000000",
        "1111111111",
    }
)


def validate_password_strength(password: str) -> Tuple[bool, str, Dict[str, bool]]:
    """Enforce strong password policy: >=10 chars, mixed case, digit/symbol, and non-common value."""
    pw = password or ""
    low = pw.strip().lower()
    checks = {
        "min_len": len(pw) >= 10,
        "mixed_case": bool(re.search(r"[A-Z]", pw) and re.search(r"[a-z]", pw)),
        "digit_or_symbol": bool(re.search(r"\d", pw) or re.search(r"[^A-Za-z0-9]", pw)),
        "not_common": bool(low and low not in _COMMON_PASSWORDS and len(set(low)) >= 4),
    }
    if not checks["min_len"]:
        return False, "Password must be at least 10 characters long.", checks
    if not checks["mixed_case"]:
        return False, "Password must include both uppercase and lowercase letters.", checks
    if not checks["digit_or_symbol"]:
        return False, "Password must include at least one number or symbol.", checks
    if not checks["not_common"]:
        return False, "Please choose a less common password.", checks
    return True, "Strong password policy satisfied.", checks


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


def issue_session_token(
    user: Dict[str, Any],
    token_type: str = "session",
    ttl_seconds: Optional[int] = None,
) -> Optional[str]:
    """Return a short-lived HMAC-signed token so container swaps preserve active auth safely."""
    import base64

    key = _get_session_signing_key()
    if not key or not isinstance(user, dict):
        return None
    ttl = int(ttl_seconds) if ttl_seconds is not None else get_session_timeout_seconds()
    jti = secrets.token_hex(12)
    payload = {
        "uid": str(user.get("uid") or ""),
        "email": str(user.get("email") or ""),
        "display_name": str(user.get("display_name") or "Analyst"),
        "provider": str(user.get("provider") or "session"),
        "is_demo": bool(user.get("is_demo", False)),
        "typ": token_type,
        "jti": jti,
        "exp": int(time.time()) + max(60, ttl),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(key, b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(token: str, expected_type: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Verify HMAC signature, expiry, revocation status, and optional token type."""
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
        jti = str(payload.get("jti") or "")
        if jti and jti in _REVOKED_JTIS:
            return None
        if expected_type and str(payload.get("typ") or "") != expected_type:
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


def issue_token_pair(user: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """Issue a short-lived access token (15m) paired with a session-scoped refresh token."""
    access = issue_session_token(user, token_type="access", ttl_seconds=900)
    refresh = issue_session_token(user, token_type="refresh", ttl_seconds=get_session_timeout_seconds())
    if not access or not refresh:
        return None
    return {"access_token": access, "refresh_token": refresh}


def refresh_access_token(refresh_token: str) -> Optional[Dict[str, Any]]:
    """Exchange a valid non-revoked refresh token for a fresh short-lived access token."""
    user = verify_session_token(refresh_token, expected_type="refresh")
    if not user:
        return None
    new_access = issue_session_token(user, token_type="access", ttl_seconds=900)
    if not new_access:
        return None
    return {"user": user, "access_token": new_access}


def revoke_token(token: str) -> None:
    """Revoke a session/refresh token by recording its JTI in memory."""
    import base64

    if not token or "." not in token:
        return
    try:
        b64, _sig = token.split(".", 1)
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        jti = str(payload.get("jti") or "")
        if jti:
            _REVOKED_JTIS.add(jti)
            if len(_REVOKED_JTIS) > 2000:
                _REVOKED_JTIS.clear()
    except Exception:
        pass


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
    """Clear authenticated session keys and revoke active session token on Logout / Sign Out."""
    try:
        tok = st.query_params.get("_sid", "")
        if tok:
            revoke_token(str(tok))
    except Exception:
        pass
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


def check_rate_limit(scope: str = "auth") -> Tuple[bool, int]:
    now = time.time()
    key = "_upload_hits" if scope == "upload" else "_auth_failures"
    limit = _MAX_UPLOAD_PER_MINUTE if scope == "upload" else _MAX_FAILED_ATTEMPTS
    streak = int(st.session_state.get(f"{key}_streak", 0) or 0)
    window = _LOCKOUT_SECONDS if scope == "upload" else min(240, _LOCKOUT_SECONDS * (2 ** min(2, streak)))
    try:
        hits: List[float] = [
            ts for ts in st.session_state.get(key, []) if (now - ts) <= window
        ]
        st.session_state[key] = hits
    except Exception:
        hits = []
    if len(hits) >= limit:
        remaining = max(1, int(window - (now - hits[0])))
        return True, remaining
    return False, 0


def record_failed_attempt(scope: str = "auth") -> None:
    key = "_upload_hits" if scope == "upload" else "_auth_failures"
    try:
        hits: List[float] = list(st.session_state.get(key, []))
        hits.append(time.time())
        st.session_state[key] = hits[-30:]
        if scope == "auth" and len(hits) >= _MAX_FAILED_ATTEMPTS:
            st.session_state[f"{key}_streak"] = min(3, int(st.session_state.get(f"{key}_streak", 0) or 0) + 1)
    except Exception:
        pass


def record_upload_hit() -> None:
    """Record an upload timestamp inside the sliding rate-limit window without affecting auth lockout."""
    record_failed_attempt(scope="upload")


def clear_failed_attempts() -> None:
    try:
        st.session_state["_auth_failures"] = []
        st.session_state["_auth_failures_streak"] = 0
    except Exception:
        pass


def _hash_password_bcrypt(password: str) -> Tuple[str, str]:
    """Hash password with bcrypt (salt embedded in hash) or fallback to 200k PBKDF2-SHA256."""
    try:
        import bcrypt

        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")
        return "", hashed
    except Exception:
        return _hash_password_pbkdf2(password)


def _hash_password_pbkdf2(password: str, salt_hex: Optional[str] = None) -> Tuple[str, str]:
    """Hash password with 200,000-round PBKDF2-HMAC-SHA256 and random 16-byte salt."""
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return salt.hex(), dk.hex()


def _verify_password_stored(password: str, salt_hex: str, digest_hex: str) -> bool:
    """Verify either bcrypt ($2a$/$2b$/$2y$) or legacy PBKDF2-HMAC-SHA256 stored hashes."""
    if not digest_hex:
        return False
    if digest_hex.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            import bcrypt

            return bcrypt.checkpw(password.encode("utf-8"), digest_hex.encode("utf-8"))
        except Exception:
            return False
    return _verify_password_pbkdf2(password, salt_hex, digest_hex)


def _verify_password_pbkdf2(password: str, salt_hex: str, digest_hex: str) -> bool:
    try:
        _, check = _hash_password_pbkdf2(password, salt_hex)
        return hmac.compare_digest(check, digest_hex)
    except Exception:
        return False


def _map_firebase_error(raw_msg: str) -> str:
    code = (raw_msg or "").split(":")[0].strip().upper()
    mapping = {
        "EMAIL_EXISTS": "Unable to complete registration with those details. Please sign in or reset your password.",
        "INVALID_LOGIN_CREDENTIALS": "Incorrect email or password.",
        "EMAIL_NOT_FOUND": "Incorrect email or password.",
        "INVALID_PASSWORD": "Incorrect email or password.",
        "INVALID_EMAIL": "Please enter a valid email address.",
        "WEAK_PASSWORD": "Password does not meet security requirements (minimum 10 characters with mixed case and number/symbol).",
        "TOO_MANY_ATTEMPTS_TRY_LATER": "Too many failed attempts. Please wait a few minutes and try again.",
        "USER_DISABLED": "Incorrect email or password.",
        "OPERATION_NOT_ALLOWED": "Email/Password sign-in is disabled for this project.",
    }
    return mapping.get(code, "Unable to complete authentication right now. Please try again.")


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
            try:
                doc_ref = acct_ref.get(timeout=5.0)
            except TypeError:
                doc_ref = acct_ref.get()
            if doc_ref.exists:
                data = doc_ref.to_dict() or {}
                if _verify_password_stored(password, str(data.get("salt", "")), str(data.get("password_hash", ""))):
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
    pw_ok, pw_msg, _ = validate_password_strength(password or "")
    if not pw_ok:
        return AuthOutcome(False, message=pw_msg)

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
            try:
                acct_snap = acct_ref.get(timeout=5.0)
            except TypeError:
                acct_snap = acct_ref.get()
            if acct_snap.exists:
                record_failed_attempt()
                return AuthOutcome(False, message="Unable to complete registration with those details. Please sign in or reset your password.")

            uid = doc_key
            # Run Firebase Admin user sync under a tight 4s cap so cold identitytoolkit latency never stalls signup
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
            adm_t.join(timeout=4.0)
            if adm_err_holder:
                record_failed_attempt()
                return AuthOutcome(False, message="Unable to complete registration with those details. Please sign in or reset your password.")
            if adm_uid_holder:
                uid = adm_uid_holder[0]

            salt_hex, hash_hex = _hash_password_bcrypt(password)
            now_iso = datetime.now(timezone.utc).isoformat()
            acct_payload = {
                "uid": uid,
                "email": clean_email,
                "display_name": final_name,
                "salt": salt_hex,
                "password_hash": hash_hex,
                "hash_algo": "bcrypt" if not salt_hex else "pbkdf2_sha256",
                "created_at": now_iso,
            }
            try:
                acct_ref.set(acct_payload, timeout=5.0)
            except TypeError:
                acct_ref.set(acct_payload)
            users_ref = db.collection("users").document(uid)
            users_payload = {"analyst_id": final_name, "email": clean_email, "created_at": now_iso}

            def _write_user_profile() -> None:
                try:
                    try:
                        users_ref.set(users_payload, merge=True, timeout=5.0)
                    except TypeError:
                        users_ref.set(users_payload, merge=True)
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
        _firebase_rest_post(
            "accounts:sendOobCode",
            api_key,
            {"requestType": "PASSWORD_RESET", "email": clean_email},
        )
        return True, "If an account matches that email, password reset instructions have been sent."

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

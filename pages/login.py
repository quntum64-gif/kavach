"""Bidirectional 3D Login page controller wrapping frontend/login without exposing secrets."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any, Dict

import streamlit as st
import streamlit.components.v1 as components

from core.config import APP_VERSION
from services.auth import (
    create_account_email_password,
    get_auth_provider_mode,
    is_demo_mode_enabled,
    persist_session_token,
    read_config_secret,
    send_password_reset,
    sign_in_demo_user,
    sign_in_email_password,
)
from ui.theme import render_html

_HERE = Path(__file__).resolve().parent
_FRONTEND_DIR = str(
    next(
        (
            cand
            for cand in (_HERE.parent / "frontend" / "login", _HERE / "frontend" / "login", _HERE, _HERE.parent)
            if (cand / "index.html").is_file()
        ),
        _HERE.parent / "frontend" / "login",
    )
)
_login_component = components.declare_component("docushield_3d_login", path=_FRONTEND_DIR)
_WARMUP_LOCK = threading.Lock()
_WARMUP_STARTED = False
_WARMUP_DONE = False
_WARMUP_START_TS = 0.0


def _background_warmup_worker() -> None:
    """Quietly warm Firestore summary cache & RapidOCR engine while user signs in."""
    global _WARMUP_DONE
    try:
        from services.firestore import prewarm_recent_analyses

        prewarm_recent_analyses(limit=50)
    except Exception:
        pass
    try:
        from services.ocr import get_cached_rapidocr_engine

        get_cached_rapidocr_engine()
    except Exception:
        pass
    _WARMUP_DONE = True


def _ensure_background_warmup() -> bool:
    """Kick off background warm-up once and return True only if warm-up has been running > 3s."""
    global _WARMUP_STARTED, _WARMUP_START_TS
    with _WARMUP_LOCK:
        if not _WARMUP_STARTED:
            _WARMUP_STARTED = True
            _WARMUP_START_TS = time.monotonic()
            threading.Thread(target=_background_warmup_worker, daemon=True).start()
    return (not _WARMUP_DONE) and ((time.monotonic() - _WARMUP_START_TS) > 3.0)


def _inject_fullscreen_iframe_css() -> None:
    """Stretch the bidirectional login component to fill the entire viewport & hide Streamlit chrome."""
    render_html(
        """
        <style>
        section[data-testid="stSidebar"],
        header[data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stDecoration"],
        [data-testid="collapsedControl"],
        #MainMenu,
        footer {
            display: none !important;
        }
        .main .block-container,
        div[data-testid="stMainBlockContainer"] {
            padding: 0 !important;
            margin: 0 !important;
            max-width: 100vw !important;
        }
        iframe[title*="docushield_3d_login"],
        iframe[src*="docushield_3d_login"],
        [data-testid="stCustomComponentV1"] iframe,
        .element-container iframe {
            position: fixed !important;
            inset: 0 !important;
            width: 100vw !important;
            height: 100vh !important;
            z-index: 9999 !important;
            pointer-events: auto !important;
            border: 0 !important;
        }
        </style>
        """
    )


def render_login() -> None:
    """Render full-viewport 3D login component and process auth payloads securely in Python."""
    _inject_fullscreen_iframe_css()

    mode_type = get_auth_provider_mode()
    auth_configured = mode_type != "unconfigured"
    demo_enabled = is_demo_mode_enabled()
    google_enabled = bool(read_config_secret("GOOGLE_OAUTH_CLIENT_ID", ""))

    feedback: Dict[str, Any] = st.session_state.get("_login_feedback") or {}
    session_expired_notice = bool(st.session_state.pop("session_expired", False))
    warmup_slow = _ensure_background_warmup()

    event = _login_component(
        auth_configured=auth_configured,
        demo_enabled=demo_enabled,
        google_enabled=google_enabled,
        version=APP_VERSION,
        ui_theme=str(st.session_state.get("ui_theme") or ""),
        warmup_slow=warmup_slow,
        result_nonce=feedback.get("nonce", ""),
        result_status=feedback.get("status", ""),
        result_message=feedback.get("message", ""),
        remembered_email=st.session_state.get("remembered_email", ""),
        session_expired_notice=session_expired_notice,
        key="ds_3d_login_view",
        default=None,
    )

    if not isinstance(event, dict):
        return
    req_theme = str(event.get("theme") or "").strip().lower()
    if req_theme in ("light", "dark"):
        st.session_state["ui_theme"] = req_theme

    ev_nonce = str(event.get("nonce") or "")
    if not ev_nonce or ev_nonce == st.session_state.get("_last_login_nonce"):
        return
    st.session_state["_last_login_nonce"] = ev_nonce

    action = str(event.get("mode") or "")
    if action == "theme_sync":
        return

    if action == "back_home":
        st.session_state["view_mode"] = "home"
        st.session_state["_clear_hash_on_home"] = True
        st.session_state.pop("post_login_nav", None)
        st.session_state.pop("post_login_hash", None)
        st.session_state.pop("post_login_doc_type", None)
        try:
            st.query_params.pop("view", None)
        except Exception:
            pass
        st.rerun()
        return

    # Hand-off after 900ms 3D success camera transition finishes
    if action == "complete_transition":
        pending = st.session_state.pop("_pending_auth_user", None)
        if pending:
            st.session_state["user"] = pending
            st.session_state["analyst_id"] = pending.get("display_name") or "Analyst"
            st.session_state["last_activity_ts"] = time.time()
            persist_session_token(pending)
            st.session_state.pop("_login_feedback", None)
            target_nav = st.session_state.pop("post_login_nav", None) or "Overview"
            target_hash = st.session_state.pop("post_login_hash", None) or "#overview"
            post_dtype = st.session_state.pop("post_login_doc_type", None)
            if post_dtype:
                st.session_state["selected_doc_type"] = post_dtype
            st.session_state["nav_page"] = target_nav
            st.session_state["view_mode"] = "dashboard"
            slug = target_hash.lstrip("#")
            st.session_state["_last_qp_view"] = slug
            try:
                st.query_params["view"] = slug
            except Exception:
                pass
            st.rerun()
        return

    if action == "demo":
        demo_u = sign_in_demo_user()
        if demo_u:
            st.session_state["_pending_auth_user"] = demo_u
            st.session_state["_login_feedback"] = {
                "nonce": ev_nonce,
                "status": "success",
                "message": "Signed in as Demo Analyst",
            }
            st.rerun()
        else:
            st.session_state["_login_feedback"] = {
                "nonce": ev_nonce,
                "status": "error",
                "message": "Demo access is currently disabled.",
            }
            st.rerun()
        return

    if action == "google":
        st.session_state["_login_feedback"] = {
            "nonce": ev_nonce,
            "status": "error",
            "message": "Google OAuth callback requires interactive domain redirect configuration.",
        }
        st.rerun()
        return

    email = str(event.get("email") or "").strip()
    password = str(event.get("password") or "")
    name = str(event.get("name") or "").strip()
    remember = bool(event.get("remember"))

    if action == "reset":
        ok, msg = send_password_reset(email)
        st.session_state["_login_feedback"] = {
            "nonce": ev_nonce,
            "status": "info" if ok else "error",
            "message": msg,
        }
        st.rerun()
        return

    if action == "signup":
        outcome = create_account_email_password(email, password, name)
        if outcome.success and outcome.user:
            from services.firestore import get_firestore_service, log_audit_event

            log_audit_event(
                get_firestore_service(),
                document_id=f"AUTH-{int(time.time())}",
                event_type="auth_signup",
                analyst_id=outcome.user.get("display_name") or "Analyst",
                details={"provider": outcome.user.get("provider")},
                owner_uid=outcome.user.get("uid"),
            )
            st.session_state["_pending_auth_user"] = outcome.user
            st.session_state["_login_feedback"] = {
                "nonce": ev_nonce,
                "status": "success",
                "message": outcome.message,
            }
        else:
            st.session_state["_login_feedback"] = {
                "nonce": ev_nonce,
                "status": "error",
                "message": outcome.message or "Unable to create account.",
            }
        st.rerun()
        return

    # Default: signin
    outcome = sign_in_email_password(email, password)
    if outcome.success and outcome.user:
        from services.firestore import get_firestore_service, log_audit_event

        log_audit_event(
            get_firestore_service(),
            document_id=f"AUTH-{int(time.time())}",
            event_type="auth_signin",
            analyst_id=outcome.user.get("display_name") or "Analyst",
            details={"provider": outcome.user.get("provider")},
            owner_uid=outcome.user.get("uid"),
        )
        if remember:
            st.session_state["remembered_email"] = email
        else:
            st.session_state.pop("remembered_email", None)
        st.session_state["_pending_auth_user"] = outcome.user
        st.session_state["_login_feedback"] = {
            "nonce": ev_nonce,
            "status": "success",
            "message": "Authenticated",
        }
    else:
        st.session_state["_login_feedback"] = {
            "nonce": ev_nonce,
            "status": "error",
            "message": outcome.message or "Incorrect email or password.",
        }
    st.rerun()

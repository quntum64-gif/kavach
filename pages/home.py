"""Public Home Page component controller (with top-left drawer routing, zero leaked dashboard data)."""

from __future__ import annotations

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from core.config import APP_VERSION, DOCUMENT_TYPES
from ui.theme import render_html

_HERE = Path(__file__).resolve().parent
_HOME_DIR = str(
    next(
        (
            cand
            for cand in (_HERE.parent / "frontend" / "home", _HERE / "frontend" / "home", _HERE, _HERE.parent)
            if (cand / "index.html").is_file()
        ),
        _HERE.parent / "frontend" / "home",
    )
)
_home_component = components.declare_component("doclocker_public_home", path=_HOME_DIR)

_HASH_TO_PAGE = {
    "#overview": "Overview",
    "#verify": "Verify Document",
    "#reports": "Reports",
    "#history": "Verification History",
    "#settings": "Settings",
}


def _inject_fullscreen_home_css() -> None:
    render_html(
        """
        <style>
        section[data-testid="stSidebar"],
        header[data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stDecoration"],
        [data-testid="collapsedControl"],
        [data-testid="stExpandSidebarButton"],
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
        iframe[title*="doclocker_public_home"],
        iframe[src*="doclocker_public_home"],
        [data-testid="stCustomComponentV1"] iframe,
        .element-container iframe {
            position: fixed !important;
            inset: 0 !important;
            width: 100vw !important;
            height: 100vh !important;
            z-index: 9998 !important;
            pointer-events: auto !important;
            border: 0 !important;
        }
        </style>
        """
    )


def render_home() -> None:
    """Render standalone public landing page and handle hero, drawer, and template routing."""
    _inject_fullscreen_home_css()
    user_obj = st.session_state.get("user")
    logged_in = bool(user_obj)
    user_name = str((user_obj or {}).get("display_name") or (user_obj or {}).get("email") or "Analyst")
    clear_hash = bool(st.session_state.pop("_clear_hash_on_home", False))

    ev = _home_component(
        version=APP_VERSION,
        logged_in=logged_in,
        user_name=user_name,
        clear_hash=clear_hash,
        key="ds_public_home_view",
        default=None,
    )
    if not isinstance(ev, dict):
        return
    nonce = str(ev.get("nonce") or "")
    if not nonce or nonce == st.session_state.get("_last_home_nonce"):
        return
    st.session_state["_last_home_nonce"] = nonce

    action = str(ev.get("action") or "")
    if action == "logout":
        from services.auth import clear_user_session_state

        clear_user_session_state()
        st.session_state["view_mode"] = "home"
        st.session_state["_clear_hash_on_home"] = True
        st.session_state.pop("_last_qp_view", None)
        try:
            st.query_params.pop("view", None)
        except Exception:
            pass
        st.rerun()
        return

    if action == "login":
        st.session_state["view_mode"] = "login"
        st.rerun()
        return

    if action == "nav":
        target = str(ev.get("target") or "Overview")
        h = str(ev.get("hash") or "#overview").lower()
        doc_type = str(ev.get("doc_type") or "").strip()
        resolved = _HASH_TO_PAGE.get(h, target)
        st.session_state["nav_page"] = resolved
        if doc_type and doc_type in DOCUMENT_TYPES:
            st.session_state["selected_doc_type"] = doc_type
        if logged_in:
            st.session_state["view_mode"] = "dashboard"
            slug = h.lstrip("#")
            st.session_state["_last_qp_view"] = slug
            try:
                st.query_params["view"] = slug
            except Exception:
                pass
        else:
            st.session_state["post_login_nav"] = resolved
            st.session_state["post_login_hash"] = h
            if doc_type and doc_type in DOCUMENT_TYPES:
                st.session_state["post_login_doc_type"] = doc_type
            else:
                st.session_state.pop("post_login_doc_type", None)
            st.session_state["view_mode"] = "login"
        st.rerun()

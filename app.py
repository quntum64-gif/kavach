"""DocuShield AI (KAVACH) – Thin Enterprise Streamlit Entrypoint."""

from __future__ import annotations

import html
import os
import sys
import time
import types
from typing import Any, Dict, List

# Ensure 'core' package resolves whether modules live in ./core or flat root (cloud fallback)
if "core" not in sys.modules:
    try:
        import core  # noqa: F401
    except (ModuleNotFoundError, ImportError):
        core_pkg = types.ModuleType("core")
        core_pkg.__path__ = ["."]
        sys.modules["core"] = core_pkg

import streamlit as st
import streamlit.runtime

if __name__ == "__main__" and not streamlit.runtime.exists():
    from streamlit.web import cli as stcli

    sys.argv = ["streamlit", "run", __file__] + sys.argv[1:]
    sys.exit(stcli.main())

_FAVICON_SVG = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' "
    "stroke='%233B82F6' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E"
    "%3Cpath d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/%3E"
    "%3Cpath d='m9 12 2 2 4-4' stroke='%2314B8A6'/%3E%3C/svg%3E"
)

st.set_page_config(
    page_title="DocuShield AI | Document Verification & Forensics",
    page_icon=_FAVICON_SVG,
    layout="wide",
    initial_sidebar_state="expanded",
)

from core.config import APP_VERSION  # noqa: E402
from pages.login import render_login  # noqa: E402
from pages.overview import render as render_overview  # noqa: E402
from pages.reports import render as render_reports  # noqa: E402
from pages.settings import render as render_settings  # noqa: E402
from pages.verification_history import render as render_history  # noqa: E402
from pages.verify_document import render as render_verify  # noqa: E402
from services.firestore import (  # noqa: E402
    clear_firestore_cache,
    fetch_recent_analyses_cached,
    get_firestore_service,
)
from ui.components import render_skeleton_loader  # noqa: E402
from ui.icons import lucide_svg  # noqa: E402
from ui.theme import inject_theme_css, render_html  # noqa: E402


def _read_secret(key: str, default: str = "") -> str:
    """Resolve configuration strictly from st.secrets or environment variables."""
    val = os.getenv(key, "").strip()
    if val:
        return val
    try:
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return default


def _init_session_state() -> None:
    defaults = {
        "nav_page": "Overview",
        "ui_theme": "dark",
        "analyst_id": "Arpit Patil",
        "authenticated": False,
        "session_results": [],
        "last_analysis": None,
        "selected_report_doc_id": None,
        "selected_doc_type": "Auto-detect",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _merge_records(fb_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Combine live Firestore records with local session results without duplicates."""
    merged: List[Dict[str, Any]] = []
    seen = set()
    for item in st.session_state.get("session_results", []):
        did = item.get("document_id")
        if did and did not in seen:
            seen.add(did)
            merged.append(
                {
                    "document_id": did,
                    "filename": item.get("filename"),
                    "document_type": item.get("document_type"),
                    "risk_score": item.get("risk_score", 0),
                    "risk_level": item.get("risk_level"),
                    "verdict": item.get("verdict"),
                    "upload_timestamp": getattr(
                        item.get("output"), "fields", None
                    )
                    and "",
                }
            )
    for rec in fb_records:
        did = rec.get("document_id")
        if did and did not in seen:
            seen.add(did)
            merged.append(rec)
    return merged


def main() -> None:
    _init_session_state()
    is_dark = st.session_state.get("ui_theme", "dark") == "dark"
    inject_theme_css(is_dark)

    admin_user = _read_secret("ADMIN_USERNAME", "admin")
    admin_pass = _read_secret("ADMIN_PASSWORD", "")
    if admin_pass and not st.session_state.get("authenticated", False):
        render_login(admin_user or "admin", admin_pass)
        return

    # Backend warm-up + graceful >3s cold-start feedback
    warmup_slot = st.empty()
    t0 = time.monotonic()
    fb_service = get_firestore_service()
    if time.monotonic() - t0 > 3.0:
        warmup_slot.info("Waking up server & establishing Firestore connection...")

    fb_records: List[Dict[str, Any]] = []
    if fb_service.is_connected:
        if not st.session_state.get("_warm_loaded"):
            with warmup_slot:
                render_skeleton_loader()
        fb_records, _err = fetch_recent_analyses_cached(limit=100)
        st.session_state["_warm_loaded"] = True
    warmup_slot.empty()

    all_records = _merge_records(fb_records)

    with st.sidebar:
        shield_svg = lucide_svg("shield", size=19, color="#FFFFFF")
        render_html(
            f"""
            <div style="display:flex; align-items:center; gap:10px; padding:4px 2px 14px 2px;">
                <div style="width:36px; height:36px; border-radius:10px; background:linear-gradient(135deg,#3B82F6,#14B8A6); display:flex; align-items:center; justify-content:center;">
                    {shield_svg}
                </div>
                <div>
                    <div style="font-size:1rem; font-weight:800; color:var(--ds-text); letter-spacing:-0.01em;">DocuShield AI</div>
                    <div style="font-size:0.72rem; color:var(--ds-muted);">Forensics v{APP_VERSION}</div>
                </div>
            </div>
            """
        )

        nav_specs = [
            ("Overview", "layout_dashboard", "Overview"),
            ("Verify Document", "scan", "Verify Document"),
            ("Verification History", "history", "Verification History"),
            ("Reports", "file_text", "Reports"),
            ("Settings", "settings", "Settings"),
        ]
        active_nav = st.session_state.get("nav_page", "Overview")
        for key_name, icon_k, label in nav_specs:
            is_act = active_nav == key_name
            nav_cls = "ds-nav-active" if is_act else "ds-nav-idle"
            # Compact icon + status bar indicator above streamlined button
            c_ic, c_btn = st.columns([0.22, 1.0], vertical_alignment="center")
            with c_ic:
                ic_col = "#3B82F6" if is_act else "#94A3B8"
                render_html(
                    f"<div class='{nav_cls}' style='padding:6px 4px; border-radius:8px; display:flex; justify-content:center;'>"
                    f"{lucide_svg(icon_k, size=16, color=ic_col)}</div>"
                )
            with c_btn:
                if st.button(
                    label,
                    key=f"sb_nav_{key_name.lower().replace(' ', '_')}",
                    type="primary" if is_act else "secondary",
                    use_container_width=True,
                ):
                    if not is_act:
                        st.session_state["nav_page"] = key_name
                        st.rerun()

        st.divider()

        # Compact Firestore status chip
        if fb_service.is_connected:
            proj = html.escape(fb_service.status.project_id or "Cloud")
            render_html(
                f"<div style='display:flex; align-items:center; justify-content:space-between; padding:8px 10px; border-radius:10px; background:rgba(34,197,94,0.08); border:1px solid rgba(34,197,94,0.24); margin-bottom:10px;'>"
                f"<span style='display:inline-flex; align-items:center; gap:6px; font-size:0.78rem; font-weight:700; color:#22C55E;'>{lucide_svg('database', 14, '#22C55E')} Firestore</span>"
                f"<span style='font-size:0.72rem; color:var(--ds-muted);'>{proj}</span></div>"
            )
        else:
            render_html(
                f"<div style='display:flex; align-items:center; justify-content:space-between; padding:8px 10px; border-radius:10px; background:rgba(245,158,11,0.08); border:1px solid rgba(245,158,11,0.24); margin-bottom:6px;'>"
                f"<span style='display:inline-flex; align-items:center; gap:6px; font-size:0.78rem; font-weight:700; color:#F59E0B;'>{lucide_svg('database', 14, '#F59E0B')} Offline Mode</span>"
                f"<span style='font-size:0.72rem; color:var(--ds-muted);'>Session</span></div>"
            )
            if st.button("Reconnect Firestore", key="sb_reconnect", use_container_width=True):
                st.cache_resource.clear()
                clear_firestore_cache()
                st.rerun()

        sync_fb = st.checkbox(
            "Sync to Firestore",
            value=fb_service.is_connected,
            disabled=not fb_service.is_connected,
            key="sb_sync_fb",
        )
        upload_storage = st.checkbox(
            "Archive Artifacts to Cloud Storage",
            value=False,
            disabled=not (fb_service.is_connected and fb_service.status.storage_enabled),
            key="sb_upload_storage",
        )

        st.divider()
        analyst_id = st.text_input(
            "Analyst Session",
            value=st.session_state.get("analyst_id", "Arpit Patil"),
            key="sb_analyst_input",
        )
        st.session_state["analyst_id"] = analyst_id

        user_svg = lucide_svg("user", size=15, color="#3B82F6")
        render_html(
            f"<div style='display:flex; align-items:center; gap:10px; padding:10px; border-radius:10px; background:var(--ds-surface-2); border:1px solid var(--ds-border); margin-top:6px;'>"
            f"<div style='width:30px; height:30px; border-radius:8px; background:rgba(59,130,246,0.14); display:flex; align-items:center; justify-content:center;'>{user_svg}</div>"
            f"<div><div style='font-size:0.82rem; font-weight:700; color:var(--ds-text);'>{html.escape(analyst_id or 'Analyst')}</div>"
            f"<div style='font-size:0.71rem; color:var(--ds-muted);'>Forensic Operator</div></div></div>"
        )

        if admin_pass and st.session_state.get("authenticated", False):
            st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
            if st.button("Sign Out", key="sb_signout", use_container_width=True):
                st.session_state["authenticated"] = False
                st.rerun()

    # Main Page Router
    page = st.session_state.get("nav_page", "Overview")
    if page == "Overview":
        render_overview(all_records, fb_service.is_connected, analyst_id, is_dark)
    elif page == "Verify Document":
        render_verify(all_records, fb_service, sync_fb, upload_storage, analyst_id)
    elif page == "Verification History":
        render_history(all_records, fb_service.is_connected, analyst_id)
    elif page == "Reports":
        render_reports(all_records, fb_service.is_connected, analyst_id)
    else:
        render_settings(all_records, fb_service, analyst_id)


if __name__ == "__main__":
    main()

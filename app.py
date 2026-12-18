"""DocuShield AI (KAVACH) – Enterprise Streamlit Entrypoint gated by st.session_state['user']."""

from __future__ import annotations

import html
import os
import sys

for _env_k, _env_v in (
    ("OMP_NUM_THREADS", "1"),
    ("OPENBLAS_NUM_THREADS", "1"),
    ("MKL_NUM_THREADS", "1"),
    ("NUMEXPR_NUM_THREADS", "1"),
    ("ORT_NUM_THREADS", "1"),
    ("MALLOC_ARENA_MAX", "2"),
):
    os.environ.setdefault(_env_k, _env_v)
import time
import types
from datetime import datetime, timezone
from typing import Any, Dict, List

_APP_ROOT = os.path.dirname(os.path.abspath(__file__))
if _APP_ROOT not in sys.path:
    sys.path.insert(0, _APP_ROOT)

# Ensure packages resolve whether deployed as subfolders or flat root files on cloud hosts
for _pkg_name in ("core", "services", "pages", "ui", "utils"):
    if _pkg_name not in sys.modules:
        try:
            __import__(_pkg_name)
        except (ModuleNotFoundError, ImportError):
            _mod_pkg = types.ModuleType(_pkg_name)
            _mod_pkg.__path__ = [_APP_ROOT]
            sys.modules[_pkg_name] = _mod_pkg

if "core.detectors" not in sys.modules:
    try:
        __import__("core.detectors")
    except (ModuleNotFoundError, ImportError):
        _det_dir = os.path.join(_APP_ROOT, "core", "detectors")
        if os.path.isfile(os.path.join(_det_dir, "__init__.py")):
            _det_pkg = types.ModuleType("core.detectors")
            _det_pkg.__path__ = [_det_dir]
            sys.modules["core.detectors"] = _det_pkg

import streamlit as st
import streamlit.runtime

if __name__ == "__main__" and not streamlit.runtime.exists():
    from streamlit.web import cli as stcli

    sys.argv = ["streamlit", "run", __file__] + sys.argv[1:]
    sys.exit(stcli.main())

_FAVICON_SVG = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' "
    "stroke='%231D4ED8' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E"
    "%3Cpath d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/%3E"
    "%3Cpath d='m9 12 2 2 4-4' stroke='%231D4ED8'/%3E%3C/svg%3E"
)

st.set_page_config(
    page_title="DocLocker | Document Verification & Forensics",
    page_icon=_FAVICON_SVG,
    layout="wide",
    initial_sidebar_state="collapsed",
)

from core.config import APP_VERSION  # noqa: E402
from services.auth import check_and_touch_inactivity, restore_session_from_token  # noqa: E402


def _init_session_state() -> None:
    defaults = {
        "user": None,
        "view_mode": "home",
        "nav_page": "Overview",
        "ui_theme": "light",
        "analyst_id": "Arpit Patil",
        "session_results": [],
        "last_analysis": None,
        "selected_report_doc_id": None,
        "selected_doc_type": "Auto-detect",
        "global_search": "",
        "classification_cache": {},
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_VIEW_PARAM_TO_PAGE = {
    "overview": "Overview",
    "verify": "Verify Document",
    "history": "Document History",
    "reports": "Forensic Reports",
    "audit": "Audit Log",
    "settings": "Settings",
}
_PAGE_TO_HASH = {v: f"#{k}" for k, v in _VIEW_PARAM_TO_PAGE.items()}
_PAGE_TO_HASH["Verification History"] = "#history"
_PAGE_TO_HASH["Reports"] = "#reports"


def navigate_to_page(page_name: str, doc_type: str | None = None) -> None:
    """Update nav_page, selected_doc_type, and URL query/hash guard atomically so buttons never revert."""
    alias = {"Verification History": "Document History", "Reports": "Forensic Reports"}
    canonical = alias.get(page_name, page_name)
    st.session_state["nav_page"] = canonical
    st.session_state["view_mode"] = "dashboard"
    if doc_type:
        st.session_state["selected_doc_type"] = doc_type
    slug = _PAGE_TO_HASH.get(canonical, "#overview").lstrip("#")
    st.session_state["_last_qp_view"] = slug
    try:
        st.query_params["view"] = slug
    except Exception:
        pass


def _merge_records(fb_records: List[Dict[str, Any]], is_demo: bool = False) -> List[Dict[str, Any]]:
    """Combine live Firestore records (or demo read-only samples) with local session results."""
    merged: List[Dict[str, Any]] = []
    seen = set()
    now_iso = datetime.now(timezone.utc).isoformat()
    for item in st.session_state.get("session_results", []):
        did = item.get("document_id")
        if did and did not in seen:
            seen.add(did)
            out = item.get("output")
            indicators_list: List[Dict[str, Any]] = []
            if out is not None:
                for chk in getattr(out, "consistency_checks", []):
                    if chk.status in ("fail", "warning"):
                        indicators_list.append({"name": chk.check_name, "severity": chk.severity})
                for ind in getattr(out.tampering, "indicators", []):
                    indicators_list.append({"name": ind.title, "severity": ind.severity})
            merged.append(
                {
                    "document_id": did,
                    "filename": item.get("filename"),
                    "document_type": item.get("document_type"),
                    "risk_score": item.get("risk_score", 0),
                    "risk_level": item.get("risk_level"),
                    "verdict": item.get("verdict"),
                    "triggered_indicators": indicators_list,
                    "upload_timestamp": item.get("upload_timestamp") or now_iso,
                }
            )
    if is_demo and not merged:
        return [
            {
                "document_id": "DEMO-2026-001",
                "filename": "sample_clean_invoice.pdf",
                "document_type": "Business Invoice",
                "risk_score": 8,
                "verdict": "Likely Authentic",
                "triggered_indicators": [],
                "upload_timestamp": now_iso,
            },
            {
                "document_id": "DEMO-2026-002",
                "filename": "sample_bank_statement.pdf",
                "document_type": "Bank Statement",
                "risk_score": 44,
                "verdict": "Needs Review",
                "triggered_indicators": [{"name": "PDF CreationDate vs ModDate Discrepancy", "severity": "Medium"}],
                "upload_timestamp": now_iso,
            },
            {
                "document_id": "DEMO-2026-003",
                "filename": "sample_tampered_upi.png",
                "document_type": "Payment / UPI Screenshot",
                "risk_score": 82,
                "verdict": "Likely Suspicious",
                "triggered_indicators": [
                    {"name": "12-Digit UTR / RRN Validation", "severity": "High"},
                    {"name": "Localized Compression ELA Spike", "severity": "High"},
                ],
                "upload_timestamp": now_iso,
            },
        ]
    for rec in fb_records:
        did = rec.get("document_id")
        if did and did not in seen:
            seen.add(did)
            merged.append(rec)
    return merged


def main() -> None:
    if st.query_params.get("health") == "1":
        st.json({"status": "ok", "version": APP_VERSION})
        return

    _init_session_state()
    if not st.session_state.get("user"):
        restore_session_from_token()

    # Sync URL query view parameter only when changed externally (browser nav / deep link)
    req_view = str(st.query_params.get("view") or "").strip().lower()
    if req_view and req_view != st.session_state.get("_last_qp_view"):
        st.session_state["_last_qp_view"] = req_view
        if req_view in _VIEW_PARAM_TO_PAGE:
            mapped_pg = _VIEW_PARAM_TO_PAGE[req_view]
            st.session_state["nav_page"] = mapped_pg
            if st.session_state.get("view_mode") == "home":
                if st.session_state.get("user"):
                    st.session_state["view_mode"] = "dashboard"
                else:
                    st.session_state["post_login_nav"] = mapped_pg
                    st.session_state["post_login_hash"] = f"#{req_view}"
                    st.session_state["view_mode"] = "login"
        elif req_view == "login" and not st.session_state.get("user"):
            st.session_state["view_mode"] = "login"

    # Inactivity auto-logout returns cleanly to Login with notice
    if check_and_touch_inactivity():
        st.session_state["view_mode"] = "login"
        try:
            st.query_params.pop("view", None)
        except Exception:
            pass

    view_mode = str(st.session_state.get("view_mode") or "home")
    if view_mode == "home":
        from pages.home import render_home

        render_home()
        return

    # STRICT AUTH GATE before rendering any dashboard data or markup
    if view_mode == "login" or not st.session_state.get("user"):
        from pages.login import render_login

        render_login()
        return

    import streamlit.components.v1 as _components
    from services.firestore import (
        clear_firestore_cache,
        fetch_recent_analyses_cached,
        get_firestore_cache_generation,
        get_firestore_service,
    )
    from ui.icons import lucide_svg
    from ui.theme import STRETCH_KW, inject_theme_css, render_html

    is_dark = False
    inject_theme_css(is_dark)
    cur_hash = _PAGE_TO_HASH.get(st.session_state.get("nav_page", "Verify Document"), "#verify")
    _components.html(
        f"<script>try{{if(window.parent&&window.parent.location&&window.parent.location.hash!=='{cur_hash}'){{window.parent.history.replaceState(null,'','{cur_hash}');}}}}catch(_){{}}</script>",
        height=0,
    )
    user = st.session_state["user"]

    is_demo = bool(user.get("is_demo", False))
    analyst_id = str(
        st.session_state.get("pref_display_name")
        or user.get("display_name")
        or st.session_state.get("analyst_id")
        or "Analyst"
    )
    st.session_state["analyst_id"] = analyst_id
    owner_uid = str(user.get("uid") or user.get("email") or analyst_id).strip()

    # Enforce strict per-account session isolation whenever the active user changes
    if st.session_state.get("_active_owner_uid") != owner_uid:
        for _pk in (
            "session_results",
            "last_analysis",
            "last_input_payload",
            "selected_report_doc_id",
            "_fb_records_session",
            "_fb_records_session_gen",
            "_merged_records_cache",
            "_warm_loaded",
            "global_search",
        ):
            st.session_state.pop(_pk, None)
        st.session_state["session_results"] = []
        st.session_state["_active_owner_uid"] = owner_uid

    if not st.session_state.get("_warm_loaded"):
        t0 = time.monotonic()
        fb_service = get_firestore_service()
        if time.monotonic() - t0 > 3.0:
            st.info("Waking up server & establishing Firestore connection...")
    else:
        fb_service = get_firestore_service()

    fb_records: List[Dict[str, Any]] = []
    if fb_service.is_connected and not is_demo:
        cur_gen = get_firestore_cache_generation()
        sess_fb = st.session_state.get("_fb_records_session")
        if (
            sess_fb is not None
            and st.session_state.get("_fb_records_session_owner") == owner_uid
            and st.session_state.get("_fb_records_session_gen") == cur_gen
        ):
            fb_records = sess_fb
        else:
            fb_records, _err = fetch_recent_analyses_cached(limit=50, owner_uid=owner_uid)
            st.session_state["_fb_records_session"] = fb_records
            st.session_state["_fb_records_session_owner"] = owner_uid
            st.session_state["_fb_records_session_gen"] = cur_gen
        st.session_state["_warm_loaded"] = True

    session_res = st.session_state.get("session_results", [])
    cache_sig = (owner_uid, id(fb_records), len(fb_records), len(session_res), is_demo)
    merged_cached = st.session_state.get("_merged_records_cache")
    if merged_cached and merged_cached[0] == cache_sig:
        all_records = merged_cached[1]
    else:
        all_records = _merge_records(fb_records, is_demo=is_demo)
        st.session_state["_merged_records_cache"] = (cache_sig, all_records)

    with st.sidebar:
        shield_svg = lucide_svg("shield-check", size=18, color="#FFFFFF")
        render_html(
            f"""
            <div style="display:flex; align-items:center; gap:11px; padding:4px 4px 14px 4px;">
                <div style="width:36px; height:36px; border-radius:10px; background:#1D4ED8; border:1px solid rgba(255,255,255,0.20); display:flex; align-items:center; justify-content:center; flex-shrink:0;">
                    {shield_svg}
                </div>
                <div>
                    <div style="font-family:var(--font-display); font-size:18px; font-weight:700; color:#FFFFFF; letter-spacing:-0.01em; line-height:1.1;">DocLocker</div>
                    <div style="font-size:10px; font-weight:700; letter-spacing:0.12em; text-transform:uppercase; color:#94A3B8; margin-top:2px;">Defensive Forensics</div>
                </div>
            </div>
            """
        )

        def _sb_back_home_cb() -> None:
            st.session_state["view_mode"] = "home"
            st.session_state["_clear_hash_on_home"] = True
            st.session_state.pop("_last_qp_view", None)
            try:
                st.query_params.pop("view", None)
            except Exception:
                pass

        st.button("← Back to home", key="sb_back_home_btn", **STRETCH_KW, on_click=_sb_back_home_cb)

        nav_specs = [
            ("Overview", ":material/dashboard:"),
            ("Verify Document", ":material/document_scanner:"),
            ("Document History", ":material/history:"),
            ("Forensic Reports", ":material/description:"),
            ("Audit Log", ":material/shield:"),
            ("Settings", ":material/settings:"),
        ]
        def _set_nav(target_page: str) -> None:
            navigate_to_page(target_page)

        active_nav = st.session_state.get("nav_page", "Overview")
        for label, mat_icon in nav_specs:
            is_act = active_nav == label
            slug = label.lower().replace(" ", "_")
            try:
                st.button(
                    label,
                    icon=mat_icon,
                    key=f"sb_nav_{slug}",
                    type="primary" if is_act else "secondary",
                    **STRETCH_KW,
                    on_click=_set_nav,
                    args=(label,),
                )
            except TypeError:
                st.button(
                    label,
                    key=f"sb_nav_{slug}",
                    type="primary" if is_act else "secondary",
                    **STRETCH_KW,
                    on_click=_set_nav,
                    args=(label,),
                )

        st.divider()

        if is_demo:
            render_html(
                f"<div style='display:flex; align-items:center; justify-content:space-between; padding:8px 10px; border-radius:10px; background:rgba(255,255,255,0.08); border:1px solid rgba(255,255,255,0.14); margin-bottom:8px;'>"
                f"<span style='display:inline-flex; align-items:center; gap:6px; font-size:12px; font-weight:600; color:#FBBF24;'>{lucide_svg('database', 13, 'currentColor')} Demo Mode</span>"
                f"<span style='font-size:11px; color:#94A3B8;'>Read-only</span></div>"
            )
            sync_fb = False
            upload_storage = False
        else:
            if fb_service.is_connected:
                proj = html.escape(fb_service.status.project_id or "Cloud")
                render_html(
                    f"<div style='display:flex; align-items:center; justify-content:space-between; padding:8px 10px; border-radius:10px; background:rgba(255,255,255,0.08); border:1px solid rgba(255,255,255,0.16); margin-bottom:10px;'>"
                    f"<span style='display:inline-flex; align-items:center; gap:6px; font-size:12px; font-weight:600; color:#FFFFFF;'>{lucide_svg('database', 13, 'currentColor')} Firestore</span>"
                    f"<span style='font-size:11px; color:#94A3B8;'>{proj}</span></div>"
                )
            else:
                render_html(
                    f"<div style='display:flex; align-items:center; justify-content:space-between; padding:8px 10px; border-radius:10px; background:rgba(255,255,255,0.08); border:1px solid rgba(255,255,255,0.14); margin-bottom:8px;'>"
                    f"<span style='display:inline-flex; align-items:center; gap:6px; font-size:12px; font-weight:600; color:#FBBF24;'>{lucide_svg('database', 13, 'currentColor')} Local Session</span>"
                    f"<span style='font-size:11px; color:#94A3B8;'>Offline</span></div>"
                )
                if st.button("Reconnect Firestore", key="sb_reconnect", **STRETCH_KW):
                    st.cache_resource.clear()
                    clear_firestore_cache()
                    st.rerun()

            sync_fb = st.checkbox(
                "Sync to Firestore",
                value=bool(st.session_state.get("pref_default_sync_fb", True)) and fb_service.is_connected,
                disabled=not fb_service.is_connected,
                key="sb_sync_fb",
            )
            upload_storage = st.checkbox(
                "Archive Artifacts to Storage",
                value=False,
                disabled=not (fb_service.is_connected and fb_service.status.storage_enabled),
                key="sb_upload_storage",
            )

        st.divider()

        user_svg = lucide_svg("user", size=14, color="#FFFFFF")
        role_lbl = "Read-only Demo" if is_demo else (user.get("email") or "Authenticated")
        render_html(
            f"<div style='display:flex; align-items:center; gap:10px; padding:10px; border-radius:10px; background:rgba(255,255,255,0.08); border:1px solid rgba(255,255,255,0.14); margin-bottom:8px;'>"
            f"<div style='width:30px; height:30px; border-radius:8px; background:#1D4ED8; border:1px solid rgba(255,255,255,0.22); display:flex; align-items:center; justify-content:center; flex-shrink:0;'>{user_svg}</div>"
            f"<div style='min-width:0; flex:1;'>"
            f"<div style='font-size:13px; font-weight:600; color:#FFFFFF; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;'>{html.escape(analyst_id)}</div>"
            f"<div style='font-size:11px; color:#94A3B8; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;'>{html.escape(str(role_lbl))}</div></div></div>"
        )
        try:
            logout_clicked = st.button("Logout", icon=":material/logout:", key="sb_logout_btn", **STRETCH_KW)
        except TypeError:
            logout_clicked = st.button("Logout", key="sb_logout_btn", **STRETCH_KW)
        if logout_clicked:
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

        render_html(
            "<div style='font-size:11px; color:#94A3B8; text-align:center; margin-top:14px; letter-spacing:0.04em;'>"
            "Powered by <span style='color:#FFFFFF; font-weight:700;'>Quantum Coders</span></div>"
        )

    # Lazy Page Routing (6 clean dashboard views)
    page = st.session_state.get("nav_page", "Overview")
    if page == "Overview":
        from pages.overview import render as render_overview

        render_overview(all_records, fb_service.is_connected and not is_demo, analyst_id, is_dark, True)
    elif page == "Verify Document":
        from pages.verify_document import render as render_verify

        render_verify(all_records, fb_service, sync_fb, upload_storage, analyst_id, True)
    elif page in ("Document History", "Verification History"):
        from pages.verification_history import render as render_history

        render_history(all_records, fb_service.is_connected and not is_demo, analyst_id, True)
    elif page in ("Forensic Reports", "Reports"):
        from pages.reports import render as render_reports

        render_reports(all_records, fb_service, sync_fb, upload_storage, analyst_id, True)
    elif page == "Audit Log":
        from pages.audit_log import render as render_audit

        render_audit(all_records, fb_service.is_connected and not is_demo, analyst_id, True)
    else:
        from pages.settings import render as render_settings

        render_settings(all_records, fb_service, analyst_id, True)


if __name__ == "__main__":
    main()

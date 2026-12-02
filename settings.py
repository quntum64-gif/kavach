"""Settings page: Cloud Firestore status, scoring thresholds, and cache management."""

from __future__ import annotations

import streamlit as st

from core.config import (
    ALLOWED_EXTENSIONS,
    APP_VERSION,
    MAX_FILE_SIZE_MB,
    MAX_PDF_PAGES,
    RISK_LOW_MAX,
    RISK_MEDIUM_MAX,
)
from core.firebase_service import FirebaseService
from ui.components import render_topbar
from ui.theme import render_html


def render(
    records: list,
    fb_service: FirebaseService,
    analyst_id: str,
    admin_configured: bool = False,
) -> None:
    """Render workspace configuration & Cloud Firestore diagnostics."""
    render_topbar("Settings", fb_service.is_connected, analyst_id, records, "st", admin_configured)

    render_html(
        "<h1 class='ds-page-title'>Settings</h1>"
        "<p class='ds-subtitle'>Infrastructure connectivity, risk thresholds, and cache controls.</p>"
    )
    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with st.container(border=True):
            render_html("<div class='ds-section-title' style='margin-bottom:8px;'>Cloud Firestore &amp; Storage</div>")
            st.markdown(f"**Status:** {'Connected' if fb_service.is_connected else 'Offline (Session Mode)'}")
            st.markdown(f"**Project ID:** `{fb_service.status.project_id or 'Not configured'}`")
            st.markdown(f"**Artifact Storage:** `{'Enabled' if fb_service.status.storage_enabled else 'Disabled'}`")
            st.caption(fb_service.status.message)

    with c2:
        with st.container(border=True):
            render_html("<div class='ds-section-title' style='margin-bottom:8px;'>Scoring Thresholds &amp; Limits</div>")
            st.markdown(f"- **Version:** `v{APP_VERSION}`")
            st.markdown(f"- **Likely Authentic:** `0 – {RISK_LOW_MAX}`")
            st.markdown(f"- **Needs Review:** `{RISK_LOW_MAX + 1} – {RISK_MEDIUM_MAX}`")
            st.markdown(f"- **Likely Suspicious:** `{RISK_MEDIUM_MAX + 1} – 100`")
            st.markdown(f"- **Supported Types:** `{', '.join(sorted(ALLOWED_EXTENSIONS))}` ({MAX_FILE_SIZE_MB} MB / {MAX_PDF_PAGES} pages max)")

    with st.container(border=True):
        render_html("<div class='ds-section-title' style='margin-bottom:8px;'>Cache &amp; Session Controls</div>")
        b1, b2 = st.columns(2)
        if b1.button("Clear Session Scans", use_container_width=True, key="st_clr_sess"):
            st.session_state["session_results"] = []
            st.session_state["last_analysis"] = None
            st.toast("Cleared in-memory session scans.", icon="🧹")
            st.rerun()
        if b2.button("Refresh Firestore Cache", use_container_width=True, key="st_ref_fb"):
            from services.firestore import clear_firestore_cache

            clear_firestore_cache()
            st.cache_data.clear()
            st.toast("All query caches cleared.", icon="🔄")
            st.rerun()

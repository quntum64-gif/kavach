"""Settings page: theme configuration, Firestore diagnostics, and forensic thresholds."""

from __future__ import annotations

import html
import streamlit as st

from core.config import (
    APP_VERSION,
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE_MB,
    MAX_PDF_PAGES,
    RISK_LOW_MAX,
    RISK_MEDIUM_MAX,
)
from core.firebase_service import FirebaseService
from ui.components import render_topbar
from ui.theme import render_html


def render(records: list, fb_service: FirebaseService, analyst_id: str) -> None:
    """Render application configuration & Cloud Firestore status."""
    flagged_cnt = sum(1 for r in records if int(r.get("risk_score", 0) or 0) > 65)
    render_topbar("Settings", "DocuShield AI / Configuration", fb_service.is_connected, analyst_id, flagged_cnt, "st")

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with st.container(border=True):
            render_html("<div style='font-size:1rem; font-weight:700; color:var(--ds-text); margin-bottom:6px;'>Cloud Firestore &amp; Storage Status</div>")
            st.markdown(f"**Status:** {'🟢 Connected' if fb_service.is_connected else '🟡 Offline (Session Only)'}")
            st.markdown(f"**Project ID:** `{fb_service.status.project_id or 'Not configured'}`")
            st.markdown(f"**Storage Archive:** `{'Enabled' if fb_service.status.storage_enabled else 'Disabled'}`")
            st.caption(fb_service.status.message)

    with c2:
        with st.container(border=True):
            render_html("<div style='font-size:1rem; font-weight:700; color:var(--ds-text); margin-bottom:6px;'>Calibrated Scoring &amp; Safety Limits</div>")
            st.markdown(f"- **App Version:** `v{APP_VERSION}`")
            st.markdown(f"- **Likely Authentic:** `0 – {RISK_LOW_MAX}`")
            st.markdown(f"- **Needs Review:** `{RISK_LOW_MAX + 1} – {RISK_MEDIUM_MAX}`")
            st.markdown(f"- **Likely Suspicious:** `{RISK_MEDIUM_MAX + 1} – 100`")
            st.markdown(f"- **Allowed Extensions:** `{', '.join(sorted(ALLOWED_EXTENSIONS))}`")
            st.markdown(f"- **Max Upload Size / Pages:** `{MAX_FILE_SIZE_MB} MB` / `{MAX_PDF_PAGES} pages`")

    with st.container(border=True):
        render_html("<div style='font-size:0.96rem; font-weight:700; color:var(--ds-text); margin-bottom:6px;'>Session Actions</div>")
        b1, b2 = st.columns(2)
        if b1.button("Clear Local Session Cache", use_container_width=True):
            st.session_state["session_results"] = []
            st.session_state["last_analysis"] = None
            st.toast("Cleared in-memory session scans.", icon="🧹")
            st.rerun()
        if b2.button("Force Refresh Firestore Records", use_container_width=True):
            from services.firestore import clear_firestore_cache

            clear_firestore_cache()
            st.toast("Firestore cache invalidated.", icon="🔄")
            st.rerun()

"""Audit Log page: security events, SHA-256 verification log, and false-alarm tracking."""

from __future__ import annotations

import csv
import io
from typing import Any, Dict, List

import streamlit as st

from ui.components import render_empty_state, render_kpi_card, render_topbar
from ui.theme import STRETCH_KW, render_html


def render(
    records: List[Dict[str, Any]],
    fb_connected: bool,
    analyst_id: str,
    admin_configured: bool = False,
) -> None:
    """Render Security & Verification Audit Log."""
    render_topbar("Audit Log", fb_connected, analyst_id, records, "al", admin_configured)

    render_html(
        "<div class='ds-eyebrow'>Security &amp; Compliance</div>"
        "<h1 class='ds-page-title'>Audit <span class='ds-accent-it'>Log</span></h1>"
        "<p class='ds-subtitle'>Review sign-ins, completed scan digests, duplicate replay alerts, and quality feedback events.</p>"
    )
    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    from services.firestore import fetch_recent_audit_events, get_firestore_service

    user_obj = st.session_state.get("user") or {}
    owner_uid = str(user_obj.get("uid") or user_obj.get("email") or analyst_id).strip()
    events = fetch_recent_audit_events(
        get_firestore_service() if fb_connected else None,
        owner_uid=owner_uid,
        limit=50,
    )
    false_alarms: List[Dict[str, Any]] = st.session_state.get("false_alarm_log", [])

    dup_cnt = sum(
        1
        for r in records
        if any("Duplicate" in str(ind.get("name") or "") for ind in (r.get("triggered_indicators") or []))
    )

    k1, k2, k3 = st.columns(3, gap="medium")
    with k1:
        render_kpi_card("Audit Events", str(len(events)), "Session & Cloud", "info", "shield-check", "#1D4ED8", [1, 2, 2, max(1, len(events))])
    with k2:
        render_kpi_card("Duplicate Hits", str(dup_cnt), "SHA-256 / dHash", "warning" if dup_cnt else "success", "database", "#B45309" if dup_cnt else "#15803D", [0, 1, 0, dup_cnt])
    with k3:
        render_kpi_card("False Alarms", str(len(false_alarms)), "Analyst Feedback", "info", "alert-triangle", "#182230", [0, 0, 1, len(false_alarms)])

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    with st.container(border=True):
        h_l, h_r = st.columns([2.5, 1.0], vertical_alignment="center")
        h_l.markdown("<div class='ds-section-title'>Event Timeline</div>", unsafe_allow_html=True)
        if events:
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["Timestamp", "Event Type", "Record ID", "Actor"])
            for ev in events:
                w.writerow([ev.get("timestamp"), ev.get("event_type"), ev.get("document_id"), ev.get("analyst_id")])
            h_r.download_button(
                "Export Audit CSV",
                data=buf.getvalue().encode("utf-8"),
                file_name="doclocker_audit_log.csv",
                mime="text/csv",
                **STRETCH_KW,
                key="al_dl_csv",
            )

        if not events:
            render_empty_state(
                "history",
                "No audit events recorded yet",
                "Sign-in and document verification actions appear here automatically.",
                bordered=False,
            )
        else:
            st.dataframe(
                [
                    {
                        "Timestamp": str(ev.get("timestamp") or "")[:19].replace("T", " "),
                        "Event": str(ev.get("event_type") or ""),
                        "Record / Doc ID": str(ev.get("document_id") or ""),
                        "Actor": str(ev.get("analyst_id") or ""),
                    }
                    for ev in events
                ],
                **STRETCH_KW,
                hide_index=True,
            )

    if false_alarms:
        st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
        with st.container(border=True):
            render_html("<div class='ds-section-title' style='margin-bottom:8px;'>Logged False Alarms</div>")
            st.dataframe(false_alarms, **STRETCH_KW, hide_index=True)

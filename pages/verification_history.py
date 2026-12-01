"""Verification History page with global search integration, filters, pagination, and CSV export."""

from __future__ import annotations

import html
from typing import Any, Dict, List

import streamlit as st

from ui.components import render_empty_state, render_topbar, render_verdict_pill
from ui.icons import doc_type_icon, lucide_svg
from ui.theme import render_html


def render(
    records: List[Dict[str, Any]],
    fb_connected: bool,
    analyst_id: str,
    admin_configured: bool = False,
) -> None:
    """Render searchable, filterable audit trail."""
    render_topbar("History", fb_connected, analyst_id, records, "vh", admin_configured)

    render_html(
        "<h1 class='ds-page-title'>Verification History</h1>"
        "<p class='ds-subtitle'>Complete audit trail of analyzed documents across Cloud Firestore and current session.</p>"
    )
    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    if not records:
        render_empty_state(
            "history",
            "Verification history is empty",
            "Completed document scans will appear here with filterable risk verdicts and CSV export.",
        )
        return

    import pandas as pd

    c1, c2, c3, c4 = st.columns([1.8, 1.2, 1.0, 0.9], vertical_alignment="center")
    with c1:
        search_q = st.text_input(
            "Search ID / filename / type",
            value=st.session_state.get("global_search", ""),
            placeholder="Filter by ID, filename, or type...",
            key="vh_search",
            label_visibility="collapsed",
        )
    with c2:
        doc_types = sorted({str(r.get("document_type") or "Document") for r in records})
        sel_type = st.selectbox("Document Type", ["All Types"] + doc_types, key="vh_type", label_visibility="collapsed")
    with c3:
        sel_risk = st.selectbox(
            "Verdict Tier",
            ["All Verdicts", "Authentic (0-30)", "Needs Review (31-65)", "Suspicious (66-100)"],
            key="vh_tier",
            label_visibility="collapsed",
        )
    with c4:
        df_export = pd.DataFrame(
            [
                {
                    "Document ID": r.get("document_id"),
                    "Filename": r.get("filename"),
                    "Type": r.get("document_type"),
                    "Risk Score": r.get("risk_score"),
                    "Verdict": r.get("verdict") or r.get("risk_level"),
                    "Timestamp": r.get("upload_timestamp"),
                }
                for r in records
            ]
        )
        st.download_button(
            "Export CSV",
            data=df_export.to_csv(index=False).encode("utf-8"),
            file_name="docushield_verification_history.csv",
            mime="text/csv",
            use_container_width=True,
        )

    filtered = list(records)
    if search_q.strip():
        ql = search_q.strip().lower()
        filtered = [
            r for r in filtered
            if ql in str(r.get("document_id", "")).lower()
            or ql in str(r.get("filename", "")).lower()
            or ql in str(r.get("document_type", "")).lower()
        ]
    if sel_type != "All Types":
        filtered = [r for r in filtered if str(r.get("document_type")) == sel_type]
    if sel_risk.startswith("Authentic"):
        filtered = [r for r in filtered if int(r.get("risk_score", 0) or 0) <= 30]
    elif sel_risk.startswith("Needs"):
        filtered = [r for r in filtered if 30 < int(r.get("risk_score", 0) or 0) <= 65]
    elif sel_risk.startswith("Suspicious"):
        filtered = [r for r in filtered if int(r.get("risk_score", 0) or 0) > 65]

    if not filtered:
        render_empty_state("search", "No matching audit records", "Adjust your search query or filters.")
        return

    page_size = 15
    total_pages = max(1, (len(filtered) + page_size - 1) // page_size)
    cur_pg = min(max(1, st.session_state.get("vh_page", 1)), total_pages)
    slice_rows = filtered[(cur_pg - 1) * page_size : cur_pg * page_size]

    with st.container(border=True):
        for idx, rec in enumerate(slice_rows):
            doc_id = str(rec.get("document_id") or "—")
            fname = str(rec.get("filename") or "document")
            dtype = str(rec.get("document_type") or "Document")
            score = int(rec.get("risk_score", 0) or 0)
            ts = str(rec.get("upload_timestamp") or "")[:16].replace("T", " ")

            r1, r2, r3, r4, r5 = st.columns([2.1, 1.3, 1.0, 1.1, 0.8], vertical_alignment="center")
            ico = lucide_svg(doc_type_icon(dtype), 14, "#8A94A6")
            r1.markdown(
                f"<div style='display:flex; align-items:center; gap:8px;'><span>{ico}</span>"
                f"<div><div style='font-weight:600; font-size:13px; color:var(--text);'>{html.escape(fname[:34])}</div>"
                f"<div style='font-size:11px; color:var(--muted);'>{html.escape(doc_id)}</div></div></div>",
                unsafe_allow_html=True,
            )
            r2.markdown(f"<span style='font-size:12px; color:var(--muted);'>{html.escape(dtype)}</span>", unsafe_allow_html=True)
            r3.markdown(render_verdict_pill(score), unsafe_allow_html=True)
            r4.markdown(f"<span style='font-size:12px; color:var(--muted);'>{html.escape(ts or 'Recent')}</span>", unsafe_allow_html=True)
            if r5.button("View", key=f"vh_open_{cur_pg}_{idx}_{doc_id}", use_container_width=True):
                st.session_state["selected_report_doc_id"] = doc_id
                st.session_state["nav_page"] = "Reports"
                st.rerun()
            if idx < len(slice_rows) - 1:
                st.divider()

    if total_pages > 1:
        p1, p2, p3 = st.columns([1, 2, 1])
        if p1.button("← Prev", disabled=cur_pg <= 1, key="vh_prev"):
            st.session_state["vh_page"] = cur_pg - 1
            st.rerun()
        p2.markdown(
            f"<div style='text-align:center; font-size:12px; color:var(--muted); padding-top:6px;'>Page {cur_pg} / {total_pages}</div>",
            unsafe_allow_html=True,
        )
        if p3.button("Next →", disabled=cur_pg >= total_pages, key="vh_next"):
            st.session_state["vh_page"] = cur_pg + 1
            st.rerun()

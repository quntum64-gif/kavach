"""Verification History page with search, filters, cursor pagination, and CSV export."""

from __future__ import annotations

import html
from typing import Any, Dict, List

import streamlit as st

from ui.components import render_empty_state, render_status_badge, render_topbar
from ui.theme import render_html


def render(records: List[Dict[str, Any]], fb_connected: bool, analyst_id: str) -> None:
    """Render searchable, filterable verification audit trail."""
    flagged_cnt = sum(1 for r in records if int(r.get("risk_score", 0) or 0) > 65)
    render_topbar("Verification History", "DocuShield AI / Audit Trail", fb_connected, analyst_id, flagged_cnt, "vh")

    if not records:
        render_empty_state(
            "history",
            "Verification history is empty",
            "Completed document scans (Cloud Firestore + current session) will appear here.",
        )
        return

    import pandas as pd

    c1, c2, c3, c4 = st.columns([1.8, 1.2, 1.0, 0.9])
    with c1:
        search_q = st.text_input("Search ID / filename / type", placeholder="Filter audit log...", key="vh_search")
    with c2:
        doc_types = sorted({str(r.get("document_type") or "Document") for r in records})
        sel_type = st.selectbox("Document Type", ["All Types"] + doc_types, key="vh_type")
    with c3:
        sel_risk = st.selectbox("Verdict Tier", ["All Verdicts", "Authentic (0-30)", "Needs Review (31-65)", "Suspicious (66-100)"], key="vh_tier")
    with c4:
        st.markdown("<div style='height:26px;'></div>", unsafe_allow_html=True)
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
            ts = str(rec.get("upload_timestamp") or "")[:19].replace("T", " ")

            r1, r2, r3, r4, r5 = st.columns([2.0, 1.4, 1.0, 1.1, 0.9], vertical_alignment="center")
            r1.markdown(
                f"<div style='font-weight:600; font-size:0.86rem; color:var(--ds-text);'>{html.escape(fname[:36])}</div>"
                f"<div style='font-size:0.74rem; color:var(--ds-muted);'>{html.escape(doc_id)}</div>",
                unsafe_allow_html=True,
            )
            r2.markdown(f"<span style='font-size:0.82rem; color:var(--ds-muted);'>{html.escape(dtype)}</span>", unsafe_allow_html=True)
            r3.markdown(render_status_badge(score), unsafe_allow_html=True)
            r4.markdown(f"<span style='font-size:0.78rem; color:var(--ds-muted);'>{html.escape(ts)}</span>", unsafe_allow_html=True)
            if r5.button("Open Report", key=f"vh_open_{cur_pg}_{idx}_{doc_id}", use_container_width=True):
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
            f"<div style='text-align:center; font-size:0.82rem; color:var(--ds-muted); padding-top:6px;'>Page {cur_pg} of {total_pages}</div>",
            unsafe_allow_html=True,
        )
        if p3.button("Next →", disabled=cur_pg >= total_pages, key="vh_next"):
            st.session_state["vh_page"] = cur_pg + 1
            st.rerun()

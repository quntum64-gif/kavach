"""Reports page for inspecting individual forensic verdicts and downloading PDF reports."""

from __future__ import annotations

import html
from typing import Any, Dict, List

import streamlit as st

from core.pipeline import AnalysisOutput
from ui.components import render_empty_state, render_topbar, render_verdict_card
from ui.theme import render_html


def render(records: List[Dict[str, Any]], fb_connected: bool, analyst_id: str) -> None:
    """Render detailed forensic report viewer and PDF download center."""
    flagged_cnt = sum(1 for r in records if int(r.get("risk_score", 0) or 0) > 65)
    render_topbar("Reports", "DocuShield AI / Forensic Reports", fb_connected, analyst_id, flagged_cnt, "rp")

    session_results: List[Dict[str, Any]] = st.session_state.get("session_results", [])
    session_by_id = {item["document_id"]: item["output"] for item in session_results if item.get("output")}

    all_ids = [str(r.get("document_id")) for r in records if r.get("document_id")]
    for sid in session_by_id:
        if sid not in all_ids:
            all_ids.insert(0, sid)

    if not all_ids:
        render_empty_state(
            "file_text",
            "No forensic reports available yet",
            "Analyze a document on Verify Document to generate a full PDF report and risk breakdown.",
        )
        return

    default_id = st.session_state.get("selected_report_doc_id")
    default_idx = all_ids.index(default_id) if default_id in all_ids else 0
    chosen_id = st.selectbox("Select Document ID", all_ids, index=default_idx, key="rp_select_id")
    st.session_state["selected_report_doc_id"] = chosen_id

    out: AnalysisOutput | None = session_by_id.get(chosen_id)
    if out is not None:
        render_verdict_card(
            doc_id=out.document_id,
            doc_type=out.document_type,
            filename=out.validation.sanitized_filename,
            score=out.risk.score,
            summary=out.risk.summary,
            duplicate_hit=bool(out.cached_match),
        )
        c1, c2 = st.columns([1.2, 2.8])
        with c1:
            st.download_button(
                "Download Full Forensic PDF",
                data=out.pdf_report_bytes,
                file_name=f"{out.document_id}_forensic_report.pdf",
                mime="application/pdf",
                type="primary",
                use_container_width=True,
            )
        with st.container(border=True):
            render_html("<div style='font-weight:700; color:var(--ds-text); margin-bottom:8px;'>Weighted Risk Factors</div>")
            for fac in out.risk.factors:
                st.markdown(f"- **{fac.factor}** (`{fac.source}`, +{fac.points} pts): {fac.rationale}")
            if not out.risk.factors:
                st.success("Zero penalty risk factors triggered.")
    else:
        rec = next((r for r in records if str(r.get("document_id")) == chosen_id), {})
        score = int(rec.get("risk_score", 0) or 0)
        render_verdict_card(
            doc_id=chosen_id,
            doc_type=str(rec.get("document_type") or "Document"),
            filename=str(rec.get("filename") or "archived_document"),
            score=score,
            summary=str(rec.get("risk_level") or "Archived Firestore verification summary."),
        )
        with st.container(border=True):
            render_html("<div style='font-weight:700; color:var(--ds-text); margin-bottom:6px;'>Stored Masked Metadata (Cloud Firestore)</div>")
            info = rec.get("extracted_info") or {}
            if info:
                st.json(info)
            else:
                st.caption("Full binary preview and PDF artifact are only generated for documents scanned in the active session unless archived to Cloud Storage.")

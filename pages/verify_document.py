"""Verify Document page: card type selector, live 6-step pipeline, ELA panel, and verdict card."""

from __future__ import annotations

import base64
import html
import io
import time
from typing import Any, Dict, List, Optional

import streamlit as st
from PIL import Image

from core.config import ALLOWED_EXTENSIONS, DOCUMENT_TYPES, MAX_FILE_SIZE_MB, SHORT_DISCLAIMER
from core.document_loader import DocumentLoadError
from core.firebase_service import FirebaseService
from core.pipeline import AnalysisOutput, analyze_document
from core.sample_generator import generate_synthetic_invoice_png, generate_synthetic_tampered_pdf
from ui.components import (
    render_empty_state,
    render_status_badge,
    render_topbar,
    render_verdict_card,
)
from ui.icons import lucide_svg
from ui.theme import render_html

_DOC_TYPE_META = {
    "Auto-detect": ("sparkles", "Auto classification from text & layout"),
    "Business Invoice": ("file_text", "GSTIN Mod-36, line items & tax totals"),
    "GST Registration Certificate": ("file_text", "GSTIN checksum & issuer metadata"),
    "Payment / UPI Screenshot": ("credit_card", "VPA handle, 12-digit UTR, UI colors & replay"),
    "Marksheet / Academic Transcript": ("graduation_cap", "Marks arithmetic, % / CGPA & seal check"),
    "Government ID (Aadhaar / PAN / DL)": ("id_card", "Verhoeff / PAN checksum, QR & photo ELA"),
    "Bank Statement / Salary Slip": ("landmark", "Row-by-row running balance & IFSC/PAN"),
    "Supplier / Vendor Document": ("file_text", "Vendor entity, IFSC/GST & duplicates"),
}


def _np_to_data_uri(img_rgb) -> str:
    pil = Image.fromarray(img_rgb)
    pil.thumbnail((720, 720))
    buf = io.BytesIO()
    pil.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _render_result_panel(
    out: AnalysisOutput,
    fb_service: FirebaseService,
    sync_fb: bool,
    upload_storage: bool,
    analyst_id: str,
) -> None:
    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
    render_verdict_card(
        doc_id=out.document_id,
        doc_type=out.document_type,
        filename=out.validation.sanitized_filename,
        score=out.risk.score,
        summary=out.risk.summary,
        duplicate_hit=bool(out.cached_match),
    )

    if out.quality_warnings:
        st.warning("Image quality note: " + " ".join(out.quality_warnings))

    if out.cached_match:
        st.info(
            f"Exact SHA-256 hash match found in history (`{out.cached_match.get('document_id')}` uploaded "
            f"{str(out.cached_match.get('upload_timestamp', ''))[:10]})."
        )

    # Action bar: Download PDF Report | Save to History | Re-scan
    a1, a2, a3 = st.columns([1.2, 1.1, 0.9], gap="medium")
    with a1:
        st.download_button(
            "Download Forensic PDF Report",
            data=out.pdf_report_bytes,
            file_name=f"{out.document_id}_forensic_report.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )
    with a2:
        if st.button("Save / Sync to History", use_container_width=True, key=f"save_hist_{out.document_id}"):
            if not fb_service.is_connected:
                st.toast("Saved in local session (Firestore not connected).", icon="💾")
            else:
                st.toast(out.firebase_message or "Synced to Cloud Firestore.", icon="☁️")
    with a3:
        if st.button("Re-scan Document", use_container_width=True, key=f"rescan_{out.document_id}"):
            st.session_state["last_analysis"] = None
            st.session_state["trigger_rescan"] = True
            st.rerun()

    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

    # Side-by-side visual forensics & consistency breakdown
    left_col, right_col = st.columns([1.15, 1.0], gap="medium")

    with left_col:
        with st.container(border=True):
            render_html(
                "<div style='font-size:0.96rem; font-weight:700; color:var(--ds-text); margin-bottom:6px;'>Visual Forensics &amp; Tamper Heatmap (ELA)</div>"
            )
            page_nums = sorted(out.annotated_pages_rgb.keys())
            sel_pg = 1
            if len(page_nums) > 1:
                sel_pg = st.selectbox("Page", page_nums, key=f"ela_pg_{out.document_id}")
            t_ann, t_ela = st.tabs(["Annotated Regions", "ELA Tamper Heatmap"])
            with t_ann:
                if sel_pg in out.annotated_pages_rgb:
                    st.image(out.annotated_pages_rgb[sel_pg], use_container_width=True, caption=f"Page {sel_pg} — Bounding Boxes & Metadata Overlays")
            with t_ela:
                if sel_pg in out.tampering.ela_previews_rgb:
                    st.image(out.tampering.ela_previews_rgb[sel_pg], use_container_width=True, caption=f"Page {sel_pg} — Error Level Analysis (brighter regions = elevated compression diff)")

    with right_col:
        with st.container(border=True):
            render_html(
                "<div style='font-size:0.96rem; font-weight:700; color:var(--ds-text); margin-bottom:6px;'>Verification Checks Checklist</div>"
            )
            if not out.consistency_checks and not out.tampering.indicators:
                render_empty_state("check_circle", "Clean Verification", "No rule or pixel anomalies flagged.")
            else:
                for chk in out.consistency_checks:
                    icon_k = "check_circle" if chk.status == "pass" else ("alert_triangle" if chk.status == "warning" else "x_circle")
                    col_hex = "#22C55E" if chk.status == "pass" else ("#F59E0B" if chk.status == "warning" else "#EF4444")
                    ic = lucide_svg(icon_k, size=15, color=col_hex)
                    render_html(
                        f"<div style='display:flex; gap:10px; align-items:flex-start; padding:8px 10px; margin-bottom:6px; border-radius:8px; background:var(--ds-surface-2); border:1px solid var(--ds-border);'>"
                        f"<div style='padding-top:2px;'>{ic}</div>"
                        f"<div style='flex:1;'>"
                        f"<div style='font-size:0.84rem; font-weight:700; color:var(--ds-text);'>{html.escape(chk.check_name)} <span style='font-size:0.72rem; color:{col_hex}; margin-left:6px;'>+{chk.points} pts</span></div>"
                        f"<div style='font-size:0.77rem; color:var(--ds-muted); margin-top:2px;'>{html.escape(chk.details)}</div>"
                        f"</div></div>"
                    )
                for ind in out.tampering.indicators:
                    ic = lucide_svg("alert_triangle", size=15, color="#EF4444" if ind.severity == "High" else "#F59E0B")
                    render_html(
                        f"<div style='display:flex; gap:10px; align-items:flex-start; padding:8px 10px; margin-bottom:6px; border-radius:8px; background:rgba(239,68,68,0.06); border:1px solid rgba(239,68,68,0.22);'>"
                        f"<div style='padding-top:2px;'>{ic}</div>"
                        f"<div style='flex:1;'>"
                        f"<div style='font-size:0.84rem; font-weight:700; color:var(--ds-text);'>[Page {ind.page}] {html.escape(ind.title)} <span style='font-size:0.72rem; color:#EF4444; margin-left:6px;'>+{ind.points} pts</span></div>"
                        f"<div style='font-size:0.77rem; color:var(--ds-muted); margin-top:2px;'>{html.escape(ind.description)}</div>"
                        f"</div></div>"
                    )

    # Masked Extracted Fields Table
    with st.container(border=True):
        render_html(
            "<div style='font-size:0.96rem; font-weight:700; color:var(--ds-text); margin-bottom:6px;'>Extracted Fields &amp; Cryptographic Digest (PII Masked)</div>"
        )
        merged_fields = {**out.fields.to_safe_dict(), **(out.detector_fields or {})}
        merged_fields["sha256_hash"] = (out.sha256_hash or "")[:24] + "..." if out.sha256_hash else "—"
        merged_fields["perceptual_dhash"] = out.perceptual_dhash or "—"
        rows = [
            {"Field": k.replace("_", " ").title(), "Extracted Value": str(v) if v not in (None, "", []) else "—"}
            for k, v in merged_fields.items()
            if k not in ("raw_text", "ocr_tokens", "line_items")
        ]
        st.dataframe(rows, use_container_width=True, hide_index=True)

    render_html(
        f"<div style='font-size:0.76rem; color:var(--ds-muted); margin-top:6px;'>{html.escape(SHORT_DISCLAIMER)}</div>"
    )


def render(
    records: List[Dict[str, Any]],
    fb_service: FirebaseService,
    sync_fb: bool,
    upload_storage: bool,
    analyst_id: str,
) -> None:
    """Render Verify Document interactive scanning workflow."""
    flagged_cnt = sum(1 for r in records if int(r.get("risk_score", 0) or 0) > 65)
    render_topbar("Verify Document", "DocuShield AI / Forensic Pipeline", fb_service.is_connected, analyst_id, flagged_cnt, "vf")

    # 1. Card-based Document Type Selector (with Auto-detect)
    render_html(
        "<div style='font-size:0.86rem; font-weight:700; color:var(--ds-text); margin-bottom:6px;'>1. Select Document Category</div>"
    )
    selected_type = st.session_state.get("selected_doc_type", DOCUMENT_TYPES[0])
    if selected_type not in DOCUMENT_TYPES:
        selected_type = DOCUMENT_TYPES[0]
        st.session_state["selected_doc_type"] = selected_type

    row1 = st.columns(4, gap="small")
    row2 = st.columns(4, gap="small")
    all_slots = list(zip(row1 + row2, DOCUMENT_TYPES))
    for col_slot, dtype in all_slots:
        icon_name, desc = _DOC_TYPE_META.get(dtype, ("file_text", "Standard document inspection"))
        is_sel = dtype == selected_type
        border_col = "#3B82F6" if is_sel else "var(--ds-border)"
        bg_col = "rgba(59,130,246,0.10)" if is_sel else "var(--ds-surface)"
        with col_slot:
            render_html(
                f"<div style='padding:10px 12px; border-radius:10px; border:1px solid {border_col}; background:{bg_col}; margin-bottom:4px;'>"
                f"<div style='display:flex; align-items:center; gap:7px; font-size:0.82rem; font-weight:700; color:var(--ds-text);'>"
                f"{lucide_svg(icon_name, size=15, color='#3B82F6' if is_sel else '#14B8A6')} {html.escape(dtype)}</div>"
                f"<div style='font-size:0.72rem; color:var(--ds-muted); margin-top:3px;'>{html.escape(desc)}</div>"
                "</div>"
            )
            if st.button(
                "Selected" if is_sel else "Select",
                key=f"dtype_btn_{dtype}",
                type="primary" if is_sel else "secondary",
                use_container_width=True,
            ):
                st.session_state["selected_doc_type"] = dtype
                st.rerun()

    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

    # 2. Upload Dropzone + Synthetic Demo Controls (Load Demo PDF preserved!)
    col_up, col_demo = st.columns([1.65, 1.0], gap="medium")
    with col_up:
        with st.container(border=True):
            ext_chips = "".join(
                f"<span class='ds-chip'>{ext.upper()}</span>" for ext in sorted(ALLOWED_EXTENSIONS)
            )
            render_html(
                f"<div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;'>"
                f"<div style='font-size:0.9rem; font-weight:700; color:var(--ds-text);'>2. Upload Document for Forensic Inspection</div>"
                f"<div style='font-size:0.75rem; color:var(--ds-muted);'>Max {MAX_FILE_SIZE_MB} MB</div>"
                f"</div><div style='display:flex; gap:6px; flex-wrap:wrap; margin-bottom:8px;'>{ext_chips}</div>"
            )
            uploaded = st.file_uploader(
                "Drop PDF or image file here",
                type=sorted(ALLOWED_EXTENSIONS),
                label_visibility="collapsed",
                key="ds_file_uploader",
            )
            c_opt1, c_opt2 = st.columns([1, 1])
            with c_opt1:
                force_ocr = st.checkbox("Force Deep EasyOCR on PDFs", value=False, key="ds_force_ocr")
            with c_opt2:
                run_clicked = st.button("Run Forensic Scan", type="primary", use_container_width=True, disabled=uploaded is None and not st.session_state.get("pending_demo"))

    with col_demo:
        with st.container(border=True):
            render_html(
                "<div style='font-size:0.9rem; font-weight:700; color:var(--ds-text); margin-bottom:4px;'>Synthetic Demo Suite</div>"
                "<div style='font-size:0.76rem; color:var(--ds-muted); margin-bottom:10px;'>Pre-built safe synthetic files to test defensive detectors.</div>"
            )
            if st.button("Load Demo PDF (Tampered Invoice)", use_container_width=True, key="btn_demo_pdf"):
                fn, raw = generate_synthetic_tampered_pdf()
                st.session_state["pending_demo"] = (fn, raw, "Business Invoice / Tax Receipt")
                st.toast("Loaded synthetic tampered demo PDF.", icon="📄")
            d1, d2 = st.columns(2, gap="small")
            if d1.button("Clean Invoice PNG", use_container_width=True, key="btn_demo_clean"):
                fn, raw = generate_synthetic_invoice_png(tampered=False)
                st.session_state["pending_demo"] = (fn, raw, "Business Invoice / Tax Receipt")
                st.toast("Loaded synthetic clean PNG.", icon="✅")
            if d2.button("Tampered PNG", use_container_width=True, key="btn_demo_tamp"):
                fn, raw = generate_synthetic_invoice_png(tampered=True)
                st.session_state["pending_demo"] = (fn, raw, "Business Invoice / Tax Receipt")
                st.toast("Loaded synthetic tampered PNG.", icon="⚠️")

    # Determine payload to scan
    target_payload: Optional[tuple] = None
    if run_clicked and uploaded is not None:
        target_payload = (uploaded.name, uploaded.getvalue(), selected_type)
        st.session_state["pending_demo"] = None
    elif st.session_state.get("pending_demo"):
        target_payload = st.session_state.pop("pending_demo")
    elif st.session_state.pop("trigger_rescan", False) and st.session_state.get("last_input_payload"):
        target_payload = st.session_state["last_input_payload"]

    if target_payload is not None:
        fname, fbytes, dtype_arg = target_payload
        st.session_state["last_input_payload"] = target_payload
        preview_slot = st.empty()

        # Quick thumbnail preview with animated scanning line while pipeline runs
        try:
            if not fname.lower().endswith(".pdf"):
                pil_p = Image.open(io.BytesIO(fbytes)).convert("RGB")
                import numpy as np

                uri = _np_to_data_uri(np.asarray(pil_p))
                preview_slot.markdown(
                    f"<div class='ds-scan-box' style='max-width:440px; margin:8px auto;'>"
                    f"<img src='{uri}' style='width:100%; display:block; opacity:0.85;' />"
                    f"<div class='ds-scan-line'></div></div>",
                    unsafe_allow_html=True,
                )
        except Exception:
            pass

        with st.status(f"Inspecting `{fname}`...", expanded=True) as status_box:
            try:
                st.write("1/6 Validating file signature, magic bytes & size limits...")
                time.sleep(0.08)
                st.write("2/6 Preprocessing document pages & resolution diagnostics...")
                st.write("3/6 Extracting text tokens (Embedded spans / cached EasyOCR)...")
                st.write("4/6 Running parallel pixel ELA, noise variance & ORB copy-move...")
                st.write(f"5/6 Executing rule validation (`{dtype_arg}`)...")
                output = analyze_document(
                    filename=fname,
                    file_bytes=fbytes,
                    document_type=dtype_arg,
                    firebase_service=fb_service if sync_fb else None,
                    persist_to_firebase=bool(sync_fb and fb_service.is_connected),
                    upload_to_storage=bool(upload_storage),
                    force_ocr=force_ocr,
                    analyst_id=analyst_id,
                )
                st.write(f"6/6 Computed Risk Score: **{output.risk.score}/100 ({output.verdict})**")
                status_box.update(
                    label=f"Scan Complete — {output.verdict} ({output.risk.score}/100)",
                    state="complete",
                    expanded=False,
                )
                preview_slot.empty()
                st.session_state["last_analysis"] = output
                history_list = st.session_state.setdefault("session_results", [])
                history_list.insert(
                    0,
                    {
                        "document_id": output.document_id,
                        "filename": output.validation.sanitized_filename,
                        "document_type": output.document_type,
                        "risk_score": output.risk.score,
                        "risk_level": output.risk.level,
                        "verdict": output.verdict,
                        "output": output,
                    },
                )
                st.toast(f"Verification complete: {output.verdict} ({output.risk.score}/100)", icon="🛡️")
            except (DocumentLoadError, ValueError) as exc:
                preview_slot.empty()
                status_box.update(label="Document rejected by input safety gate", state="error", expanded=True)
                st.error(f"Could not process document: {exc}")
                st.toast("Document validation failed.", icon="❌")
                return
            except Exception as exc:
                preview_slot.empty()
                status_box.update(label="Pipeline error occurred", state="error", expanded=True)
                st.error(f"Unexpected verification error: {exc}")
                st.toast("Scan failed unexpectedly.", icon="❌")
                return

    last_out: Optional[AnalysisOutput] = st.session_state.get("last_analysis")
    if last_out is not None:
        _render_result_panel(last_out, fb_service, sync_fb, upload_storage, analyst_id)
    else:
        render_empty_state(
            "upload",
            "Ready for forensic inspection",
            "Select a document category above and upload a PDF/image or load a Synthetic Demo sample.",
        )

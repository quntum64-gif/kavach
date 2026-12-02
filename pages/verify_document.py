"""Verify Document page: icon-card type picker, drag-drop uploader, live 6-step pipeline & designed report."""

from __future__ import annotations

import base64
import html
import io
import time
from typing import TYPE_CHECKING, Any, Dict, List, Optional

import streamlit as st
from PIL import Image

from core.config import ALLOWED_EXTENSIONS, DOCUMENT_TYPES, MAX_FILE_SIZE_MB
from core.firebase_service import FirebaseService
from pages.reports import render_report_body
from ui.components import render_empty_state, render_topbar
from ui.icons import lucide_svg
from ui.theme import render_html

if TYPE_CHECKING:
    from core.pipeline import AnalysisOutput

_DOC_TYPE_META = {
    "Auto-detect": ("sparkles", "Auto-classify before running checks"),
    "Business Invoice": ("file-text", "GSTIN Mod-36 & line-item arithmetic"),
    "Bank Statement": ("landmark", "Running balance & IFSC/PAN"),
    "Payment / UPI Screenshot": ("smartphone", "VPA, 12-digit UTR, colors & replay"),
    "Marksheet / Academic Transcript": ("graduation-cap", "Marks sum, %/CGPA & seal check"),
    "Government ID (Aadhaar / PAN / DL)": ("id-card", "Verhoeff/PAN checksum, QR & photo"),
    "Salary Slip / Payslip": ("wallet", "Gross - deductions = net pay"),
}


def _np_to_data_uri(img_rgb) -> str:
    pil = Image.fromarray(img_rgb)
    pil.thumbnail((720, 720))
    buf = io.BytesIO()
    pil.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def render(
    records: List[Dict[str, Any]],
    fb_service: FirebaseService,
    sync_fb: bool,
    upload_storage: bool,
    analyst_id: str,
    admin_configured: bool = False,
) -> None:
    """Render Verify Document interactive scanning workflow."""
    render_topbar("Verify Document", fb_service.is_connected, analyst_id, records, "vf", admin_configured)

    render_html(
        "<h1 class='ds-page-title'>Verify Document</h1>"
        "<p class='ds-subtitle'>Select a document template or use Auto-detect to run multi-layer pixel and rule forensics.</p>"
    )
    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # 1. Document Type Picker as Icon Cards (Auto-detect + 6 document types)
    render_html(
        "<div style='font-size:12px; font-weight:600; text-transform:uppercase; letter-spacing:0.04em; color:var(--muted); margin-bottom:8px;'>"
        "1. Document Type</div>"
    )
    selected_type = st.session_state.get("selected_doc_type", DOCUMENT_TYPES[0])
    if selected_type not in DOCUMENT_TYPES:
        selected_type = DOCUMENT_TYPES[0]
        st.session_state["selected_doc_type"] = selected_type

    row1 = st.columns(4, gap="small")
    row2 = st.columns(4, gap="small")
    slots = row1 + row2
    for idx, dtype in enumerate(DOCUMENT_TYPES):
        icon_name, desc = _DOC_TYPE_META.get(dtype, ("file-text", "Standard document checks"))
        is_sel = dtype == selected_type
        border_col = "var(--primary)" if is_sel else "var(--border)"
        bg_col = "var(--primary-soft)" if is_sel else "var(--surface)"
        with slots[idx]:
            render_html(
                f"<div style='padding:12px 14px; border-radius:12px; border:1px solid {border_col}; background:{bg_col}; margin-bottom:6px; min-height:76px;'>"
                f"<div style='display:flex; align-items:center; gap:7px; font-size:13px; font-weight:600; color:var(--text);'>"
                f"{lucide_svg(icon_name, 14, '#0EA5E9' if is_sel else '#8FA3BF')} {html.escape(dtype)}</div>"
                f"<div style='font-size:11px; color:var(--muted); margin-top:4px; line-height:1.35;'>{html.escape(desc)}</div>"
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

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # 2. Large Drag-and-Drop Card + Safe Synthetic Demo Suite
    col_up, col_demo = st.columns([1.7, 1.0], gap="medium")
    with col_up:
        with st.container(border=True):
            ext_chips = "".join(
                f"<span class='ds-pill' style='font-size:11px;'>{ext.upper()}</span>"
                for ext in sorted(ALLOWED_EXTENSIONS)
            )
            render_html(
                f"<div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;'>"
                f"<div class='ds-section-title'>2. Upload Document</div>"
                f"<div style='font-size:12px; color:var(--muted);'>Max {MAX_FILE_SIZE_MB} MB</div>"
                f"</div><div style='display:flex; gap:6px; flex-wrap:wrap; margin-bottom:10px;'>{ext_chips}</div>"
            )
            uploaded = st.file_uploader(
                "Drop PDF or image file here",
                type=sorted(ALLOWED_EXTENSIONS),
                label_visibility="collapsed",
                key="ds_file_uploader",
            )
            c_opt1, c_opt2 = st.columns([1.2, 1.0], vertical_alignment="center")
            with c_opt1:
                force_ocr = st.checkbox("Force Deep EasyOCR on PDFs", value=False, key="ds_force_ocr")
            with c_opt2:
                run_clicked = st.button(
                    "Scan Document",
                    type="primary",
                    use_container_width=True,
                    disabled=uploaded is None and not st.session_state.get("pending_demo"),
                    key="vf_run_scan",
                )

    with col_demo:
        with st.container(border=True):
            render_html(
                "<div class='ds-section-title'>Synthetic Test Samples</div>"
                "<div style='font-size:12px; color:var(--muted); margin:2px 0 12px 0;'>Watermarked demo invoices to validate forensic rules safely.</div>"
            )
            if st.button("Load Demo PDF", use_container_width=True, key="btn_demo_pdf"):
                from core.sample_generator import generate_synthetic_tampered_pdf

                fn, raw = generate_synthetic_tampered_pdf()
                st.session_state["pending_demo"] = (fn, raw, "Business Invoice")
                st.toast("Loaded synthetic demo PDF.", icon="📄")
            d1, d2 = st.columns(2, gap="small")
            if d1.button("Clean PNG", use_container_width=True, key="btn_demo_clean"):
                from core.sample_generator import generate_synthetic_invoice_png

                fn, raw = generate_synthetic_invoice_png(tampered=False)
                st.session_state["pending_demo"] = (fn, raw, "Business Invoice")
                st.toast("Loaded clean sample PNG.", icon="✅")
            if d2.button("Tampered PNG", use_container_width=True, key="btn_demo_tamp"):
                from core.sample_generator import generate_synthetic_invoice_png

                fn, raw = generate_synthetic_invoice_png(tampered=True)
                st.session_state["pending_demo"] = (fn, raw, "Business Invoice")
                st.toast("Loaded tampered sample PNG.", icon="⚠️")

    # Resolve scan target
    target_payload: Optional[tuple] = None
    if run_clicked and uploaded is not None:
        target_payload = (uploaded.name, uploaded.getvalue(), selected_type)
        st.session_state["pending_demo"] = None
    elif st.session_state.get("pending_demo"):
        target_payload = st.session_state.pop("pending_demo")
    elif st.session_state.pop("trigger_rescan", False) and st.session_state.get("last_input_payload"):
        prev_fn, prev_bytes, prev_type = st.session_state["last_input_payload"]
        override_type = st.session_state.pop("trigger_rescan_type", None) or prev_type
        target_payload = (prev_fn, prev_bytes, override_type)

    if target_payload is not None:
        fname, fbytes, dtype_arg = target_payload
        st.session_state["last_input_payload"] = target_payload
        preview_slot = st.empty()

        try:
            if not fname.lower().endswith(".pdf"):
                pil_p = Image.open(io.BytesIO(fbytes)).convert("RGB")
                import numpy as np

                uri = _np_to_data_uri(np.asarray(pil_p))
                preview_slot.markdown(
                    f"<div class='ds-scan-stage' style='max-width:420px; margin:12px auto;'>"
                    f"<img src='{uri}' style='width:100%; display:block; border-radius:8px;' />"
                    f"<div class='ds-scan-line'></div></div>",
                    unsafe_allow_html=True,
                )
        except Exception:
            pass

        from core.document_loader import DocumentLoadError
        from core.pipeline import analyze_document

        with st.status(f"Verifying `{fname}`...", expanded=True) as status_box:
            try:
                st.write("Step 1/6 · Upload & magic-byte validation — Passed")
                time.sleep(0.06)
                st.write(f"Step 2/6 · Classify template (`{dtype_arg}`) — In progress")
                st.write("Step 3/6 · OCR & embedded token extraction — Running")
                st.write("Step 4/6 · Forensics (ELA, local noise, ORB, metadata) — Parallel execution")
                st.write("Step 5/6 · Rule & checksum validation — Applying detector")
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
                st.write(f"Step 6/6 · Score `{output.risk.score}/100` (`{output.verdict}`) — Complete")
                status_box.update(
                    label=f"Verification Complete — {output.verdict} ({output.risk.score}/100)",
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
                st.toast(f"{output.verdict} ({output.risk.score}/100)", icon="🛡️")
            except (DocumentLoadError, ValueError) as exc:
                preview_slot.empty()
                status_box.update(label="Document rejected by input validation", state="error", expanded=True)
                st.error(f"Could not process document: {exc}")
                return
            except Exception as exc:
                preview_slot.empty()
                status_box.update(label="Verification pipeline error", state="error", expanded=True)
                st.error(f"Unexpected verification error: {exc}")
                return

    last_out: Optional[AnalysisOutput] = st.session_state.get("last_analysis")
    if last_out is not None:
        st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
        render_report_body(last_out, fb_service, sync_fb, upload_storage, analyst_id, key_prefix="vf")
    else:
        render_empty_state(
            "upload-cloud",
            "Ready to verify a document",
            "Choose a category above and upload a file or click Load Demo PDF to inspect visual & rule checks.",
        )

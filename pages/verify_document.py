"""Verify Document page: icon-card type picker, drag-drop uploader, live 6-step pipeline & designed report."""

from __future__ import annotations

import base64
import html
import io
from typing import TYPE_CHECKING, Any, Dict, List, Optional

import streamlit as st

from core.config import ALLOWED_EXTENSIONS, DOCUMENT_TYPES, MAX_FILE_SIZE_MB
from core.firebase_service import FirebaseService
from pages.reports import render_report_body
from ui.components import render_empty_state, render_topbar
from ui.theme import STRETCH_KW, render_html

if TYPE_CHECKING:
    from core.pipeline import AnalysisOutput


def _np_to_data_uri(img_rgb) -> str:
    from PIL import Image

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
        "<div class='ds-eyebrow'>Document Verification</div>"
        "<h1 class='ds-page-title'>Verify <span class='ds-accent-it'>Document</span></h1>"
        "<p class='ds-subtitle'>Upload any PDF or image to scan rapidly, highlight tampered or edited areas, and download the marked image &amp; PDF report.</p>"
    )
    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    selected_type = st.session_state.get("selected_doc_type", DOCUMENT_TYPES[0])
    if selected_type not in DOCUMENT_TYPES:
        selected_type = DOCUMENT_TYPES[0]
        st.session_state["selected_doc_type"] = selected_type

    # Clean Upload Card + Compact Demo Samples (No cluttered 8-card grid)
    col_up, col_demo = st.columns([1.85, 1.0], gap="medium")
    with col_up:
        with st.container(border=True):
            ext_chips = "".join(
                f"<span class='ds-pill' style='font-size:11px;'>{ext.upper()}</span>"
                for ext in sorted(ALLOWED_EXTENSIONS)
            )
            render_html(
                f"<div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;'>"
                f"<div class='ds-section-title'>Upload Document</div>"
                f"<div style='font-size:12px; color:var(--muted);'>Max {MAX_FILE_SIZE_MB} MB</div>"
                f"</div><div style='display:flex; gap:6px; flex-wrap:wrap; margin-bottom:10px;'>{ext_chips}</div>"
            )
            chosen_sel = st.selectbox(
                "Document Type (Auto-detect works for marksheets, IDs, invoices, certificates & more)",
                options=DOCUMENT_TYPES,
                index=DOCUMENT_TYPES.index(selected_type),
                key="vf_doc_type_select",
            )
            if chosen_sel != selected_type:
                selected_type = chosen_sel
                st.session_state["selected_doc_type"] = chosen_sel

            uploaded = st.file_uploader(
                "Drop PDF or image file here",
                type=sorted(ALLOWED_EXTENSIONS),
                label_visibility="collapsed",
                key="ds_file_uploader",
            )
            if uploaded is not None:
                prev_staged = st.session_state.get("_staged_upload")
                if not prev_staged or prev_staged[0] != uploaded.name or len(prev_staged[1]) != uploaded.size:
                    st.session_state["_staged_upload"] = (uploaded.name, uploaded.getvalue())
            else:
                st.session_state.pop("_staged_upload", None)

            def _trigger_scan_cb() -> None:
                st.session_state["_scan_requested"] = True

            c_opt1, c_opt2 = st.columns([1.2, 1.0], vertical_alignment="center")
            with c_opt1:
                force_ocr = st.checkbox(
                    "High-Res Deep OCR (slower — PDFs only)",
                    value=bool(st.session_state.get("pref_default_deep_ocr", False)),
                    key="ds_force_ocr",
                    help="Only needed for scanned PDFs with tiny text. Images already run fast OCR automatically.",
                )
            with c_opt2:
                st.button(
                    "Scan Document",
                    type="primary",
                    **STRETCH_KW,
                    disabled=uploaded is None and not st.session_state.get("pending_demo"),
                    key="vf_run_scan",
                    on_click=_trigger_scan_cb,
                )

    def _queue_demo_pdf() -> None:
        from core.sample_generator import generate_synthetic_tampered_pdf

        fn, raw = generate_synthetic_tampered_pdf()
        st.session_state["pending_demo"] = (fn, raw, "Business Invoice")

    def _queue_demo_clean() -> None:
        from core.sample_generator import generate_synthetic_invoice_png

        fn, raw = generate_synthetic_invoice_png(tampered=False)
        st.session_state["pending_demo"] = (fn, raw, "Business Invoice")

    def _queue_demo_tampered() -> None:
        from core.sample_generator import generate_synthetic_invoice_png

        fn, raw = generate_synthetic_invoice_png(tampered=True)
        st.session_state["pending_demo"] = (fn, raw, "Business Invoice")

    def _queue_demo_clean_ms() -> None:
        from core.sample_generator import generate_synthetic_marksheet_png

        fn, raw = generate_synthetic_marksheet_png(tampered=False)
        st.session_state["pending_demo"] = (fn, raw, "Marksheet / Academic Transcript")

    def _queue_demo_tamp_ms() -> None:
        from core.sample_generator import generate_synthetic_marksheet_png

        fn, raw = generate_synthetic_marksheet_png(tampered=True)
        st.session_state["pending_demo"] = (fn, raw, "Marksheet / Academic Transcript")

    with col_demo:
        with st.container(border=True):
            render_html(
                "<div class='ds-section-title'>Synthetic Test Samples</div>"
                "<div style='font-size:12px; color:var(--muted); margin:2px 0 12px 0;'>Safe demo invoices &amp; marksheets to test forensic rules immediately.</div>"
            )
            st.button("Load Demo PDF (Invoice)", **STRETCH_KW, key="btn_demo_pdf", on_click=_queue_demo_pdf)
            d1, d2 = st.columns(2, gap="small")
            d1.button("Clean Invoice", **STRETCH_KW, key="btn_demo_clean", on_click=_queue_demo_clean)
            d2.button("Tampered Invoice", **STRETCH_KW, key="btn_demo_tamp", on_click=_queue_demo_tampered)
            m1, m2 = st.columns(2, gap="small")
            m1.button("Clean Marksheet", **STRETCH_KW, key="btn_demo_ms_clean", on_click=_queue_demo_clean_ms)
            m2.button("Tampered Marksheet", **STRETCH_KW, key="btn_demo_ms_tamp", on_click=_queue_demo_tamp_ms)

    # Resolve scan target (on_click callback ensures first click always executes immediately)
    target_payload: Optional[tuple] = None
    is_rescan_req = False
    scan_req = st.session_state.pop("_scan_requested", False)
    if scan_req and (uploaded is not None or st.session_state.get("_staged_upload")):
        if uploaded is not None:
            target_payload = (uploaded.name, uploaded.getvalue(), selected_type)
        else:
            up_fn, up_bytes = st.session_state["_staged_upload"]
            target_payload = (up_fn, up_bytes, selected_type)
        st.session_state["pending_demo"] = None
    elif st.session_state.get("pending_demo"):
        target_payload = st.session_state.pop("pending_demo")
    elif st.session_state.pop("trigger_rescan", False) and st.session_state.get("last_input_payload"):
        prev_fn, prev_bytes, prev_type = st.session_state["last_input_payload"]
        override_type = st.session_state.pop("trigger_rescan_type", None) or prev_type
        target_payload = (prev_fn, prev_bytes, override_type)
        is_rescan_req = True

    if target_payload is not None:
        fname, fbytes, dtype_arg = target_payload
        st.session_state["last_input_payload"] = target_payload

        status_slot = st.empty()
        with status_slot.container():
            render_html(
                f"<div class='ds-scan-stage' style='margin-top:12px;'>"
                f"<div class='ds-scan-line'></div>"
                f"<div style='font-size:14px; font-weight:600; color:var(--text);'>Scanning {html.escape(fname)}...</div>"
                f"<div style='font-size:12px; color:var(--muted); margin-top:4px;'>Running pixel ELA forensics, noise analysis, and fast OCR checks.</div>"
                f"</div>"
            )

        from core.document_loader import DocumentLoadError
        from core.pipeline import analyze_document

        user_obj = st.session_state.get("user") or {}
        owner_uid = str(user_obj.get("uid") or user_obj.get("email") or analyst_id).strip()
        try:
            output = analyze_document(
                filename=fname,
                file_bytes=fbytes,
                document_type=dtype_arg,
                firebase_service=fb_service if sync_fb else None,
                persist_to_firebase=bool(sync_fb and fb_service.is_connected),
                upload_to_storage=bool(upload_storage),
                force_ocr=force_ocr,
                analyst_id=analyst_id,
                persist_async=not bool(upload_storage),
                owner_uid=owner_uid,
                is_rescan=is_rescan_req,
                known_records=records,
            )
            status_slot.empty()
            st.session_state["last_analysis"] = output
            history_list = st.session_state.setdefault("session_results", [])
            # Replace prior session entry for the exact same file hash + type so re-scans never pile up duplicates
            history_list[:] = [
                item
                for item in history_list
                if not (
                    getattr(item.get("output"), "sha256_hash", None) == output.sha256_hash
                    and item.get("document_type") == output.document_type
                )
            ]
            history_list.insert(
                0,
                {
                    "document_id": output.document_id,
                    "filename": output.validation.sanitized_filename,
                    "document_type": output.document_type,
                    "risk_score": output.risk.score,
                    "risk_level": output.risk.level,
                    "verdict": output.verdict,
                    "sha256_hash": output.sha256_hash,
                    "output": output,
                },
            )
            # Keep full bitmap payloads only on latest 2 session scans so RAM stays well below 512MB
            for old_item in history_list[2:]:
                old_item.pop("output", None)
        except (DocumentLoadError, ValueError) as exc:
            status_slot.empty()
            st.error(f"Could not process document: {exc}")
            return
        except Exception as exc:
            status_slot.empty()
            st.error(f"Unexpected verification error: {exc}")
            return

    last_out: Optional[AnalysisOutput] = st.session_state.get("last_analysis")
    if last_out is not None:
        st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
        render_report_body(
            last_out,
            fb_service,
            sync_fb,
            upload_storage,
            analyst_id,
            show_header_banner=True,
            key_prefix="vf",
        )
    else:
        render_empty_state(
            "upload-cloud",
            "Ready to verify a document",
            "Choose a category above and upload a file or click Load Demo PDF to inspect visual & rule checks.",
        )

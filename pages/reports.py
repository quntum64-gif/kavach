"""Designed Forensic Reports Page: Preview + ELA toggle on left; Verdict Ring, Why-this-Score & Clean Fields on right."""

from __future__ import annotations

import html
import io
import json
from typing import TYPE_CHECKING, Any, Dict, List, Optional

import streamlit as st

from core.firebase_service import FirebaseService
if TYPE_CHECKING:
    from core.pipeline import AnalysisOutput
from ui.components import (
    _go,
    render_empty_state,
    render_extracted_details_grid,
    render_topbar,
    render_verdict_card,
)
from ui.icons import lucide_svg
from ui.theme import STRETCH_KW, render_html


def _rgb_to_fast_jpeg_bytes(arr: Any, cache_key: str) -> bytes:
    """Compress RGB numpy array to lightweight JPEG bytes (~50-80 KB) for instant browser display."""
    cache = st.session_state.setdefault("_preview_jpeg_cache", {})
    if cache_key in cache:
        return cache[cache_key]
    from PIL import Image

    pil = Image.fromarray(arr)
    if max(pil.size) > 760:
        pil.thumbnail((760, 760), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    pil.save(buf, format="JPEG", quality=78)
    raw = buf.getvalue()
    if len(cache) >= 16:
        cache.pop(next(iter(cache)))
    cache[cache_key] = raw
    return raw


def render_report_body(
    out: AnalysisOutput,
    fb_service: FirebaseService,
    sync_fb: bool,
    upload_storage: bool,
    analyst_id: str,
    show_header_banner: bool = False,
    key_prefix: str = "rp",
) -> None:
    """Shared designed 2-column forensic report view (reused by both Reports and Verify Document)."""
    marked_inds = [ind for ind in out.tampering.indicators if ind.bbox is not None]
    failed_checks = [
        chk for chk in out.consistency_checks
        if (chk.status or "").strip().lower() in ("fail", "warning", "warn")
    ]
    if show_header_banner:
        if out.risk.score > 65:
            status_bg, status_fg, status_bd = "var(--pill-danger-bg)", "var(--pill-danger-fg)", "var(--danger)"
            status_head = f"HIGH RISK — TAMPERED OR EDITED DETECTED ({out.risk.score}/100)"
            status_ico = "shield-alert"
        elif out.risk.score > 30:
            status_bg, status_fg, status_bd = "var(--pill-warning-bg)", "var(--pill-warning-fg)", "var(--warning)"
            status_head = f"MID RISK — POSSIBLE EDITS / REVIEW NEEDED ({out.risk.score}/100)"
            status_ico = "alert-triangle"
        else:
            status_bg, status_fg, status_bd = "var(--pill-success-bg)", "var(--pill-success-fg)", "var(--success)"
            status_head = f"LOW RISK — AUTHENTIC DOCUMENT ({out.risk.score}/100)"
            status_ico = "check-circle-2"

        mark_bits = [f"{ind.id}: {ind.title} (Page {ind.page})" for ind in out.tampering.indicators[:4]]
        mark_bits.extend(f"{chk.check_name}" for chk in failed_checks[:3])
        marks_line = (
            " &bull; ".join(html.escape(m) for m in mark_bits)
            if mark_bits
            else "All pixel, metadata, and rule checks passed."
        )
        render_html(
            f"<div style='padding:12px 16px; border-radius:12px; background:{status_bg}; color:{status_fg}; border:1.5px solid {status_bd}; margin-bottom:10px;'>"
            f"<div style='display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap;'>"
            f"<div style='display:flex; align-items:center; gap:9px; font-size:15px; font-weight:700; color:{status_fg};'>"
            f"{lucide_svg(status_ico, 18, status_fg)} <span style='color:{status_fg} !important;'>{status_head}</span></div>"
            f"<span class='ds-pill' style='background:var(--surface-solid); color:{status_fg} !important;'>"
            f"{len(marked_inds)} Marked Region(s) &bull; {len(out.tampering.indicators) + len(failed_checks)} Flag(s)</span></div>"
            f"<div style='font-size:12px; margin-top:4px; color:{status_fg}; opacity:0.95;'>{marks_line}</div></div>"
        )

    col_prev, col_det = st.columns([1.05, 1.3], gap="large")

    # LEFT: Preview + Tamper Heatmap Overlay Toggle
    with col_prev:
        with st.container(border=True):
            p_head, p_tog = st.columns([1.2, 1.0], vertical_alignment="center")
            p_head.markdown("<div class='ds-section-title'>Document Preview</div>", unsafe_allow_html=True)
            show_ela = p_tog.toggle(
                "ELA Heatmap",
                value=bool(st.session_state.get("pref_default_ela", False)),
                key=f"{key_prefix}_ela_{out.document_id}",
            )

            pages = sorted(out.annotated_pages_rgb.keys())
            sel_pg = 1
            if len(pages) > 1:
                sel_pg = st.selectbox("Page", pages, key=f"{key_prefix}_pg_{out.document_id}")

            if show_ela and sel_pg in out.tampering.ela_previews_rgb:
                ela_bytes = _rgb_to_fast_jpeg_bytes(
                    out.tampering.ela_previews_rgb[sel_pg],
                    f"{out.document_id}_ela_{sel_pg}",
                )
                st.image(
                    ela_bytes,
                    **STRETCH_KW,
                    caption=f"Page {sel_pg} — Error Level Analysis (ELA) Overlay",
                )
            elif sel_pg in out.annotated_pages_rgb:
                pg_marks = [ind for ind in out.tampering.indicators if ind.page == sel_pg and ind.bbox is not None]
                cap = (
                    f"Page {sel_pg} — {len(pg_marks)} Tampered/Suspicious Region(s) Marked"
                    if pg_marks
                    else f"Page {sel_pg} — Annotated Visual Evidence"
                )
                ann_bytes = _rgb_to_fast_jpeg_bytes(
                    out.annotated_pages_rgb[sel_pg],
                    f"{out.document_id}_ann_{sel_pg}",
                )
                st.image(
                    ann_bytes,
                    **STRETCH_KW,
                    caption=cap,
                )
            if sel_pg in out.annotated_pages_rgb:
                from PIL import Image as _PilImg

                _png_buf = io.BytesIO()
                _PilImg.fromarray(out.annotated_pages_rgb[sel_pg]).save(_png_buf, format="PNG")
                st.download_button(
                    f"Download Marked Image (Page {sel_pg} PNG)",
                    data=_png_buf.getvalue(),
                    file_name=f"{out.document_id}_page{sel_pg}_marked.png",
                    mime="image/png",
                    type="primary",
                    **STRETCH_KW,
                    key=f"{key_prefix}_dl_marked_png_{out.document_id}_{sel_pg}",
                )
            if marked_inds or failed_checks:
                loc_lines = "".join(
                    f"<span class='ds-pill {'danger' if ind.severity == 'High' else 'warning'}'>"
                    f"{html.escape(ind.id)} · Page {ind.page} · ({ind.bbox[0]},{ind.bbox[1]}→{ind.bbox[2]},{ind.bbox[3]}) · {html.escape(ind.title[:34])}</span>"
                    if ind.bbox is not None
                    else f"<span class='ds-pill {'danger' if ind.severity == 'High' else 'warning'}'>"
                    f"{html.escape(ind.id)} · Page {ind.page} · {html.escape(ind.title[:36])}</span>"
                    for ind in out.tampering.indicators[:8]
                )
                if loc_lines:
                    render_html(
                        "<div style='font-size:11.5px; font-weight:600; color:var(--muted); margin:8px 0 4px 0;'>Marked Edited / Tampered Areas:</div>"
                        f"<div style='display:flex; flex-wrap:wrap; gap:6px;'>{loc_lines}</div>"
                    )

    # RIGHT: Verdict Card -> Classification Bar -> Why this score -> Clean Extracted Details -> Export Actions
    with col_det:
        render_verdict_card(
            doc_id=out.document_id,
            doc_type=out.document_type,
            filename=out.validation.sanitized_filename,
            score=out.risk.score,
            summary=out.risk.summary,
            duplicate_hit=bool(out.cached_match),
        )

        # Detected classification badge + 1-click Override bar (kept in right column so preview image stays top-left)
        from core.config import DOCUMENT_TYPES

        conf_pct = int(round(out.classification_confidence * 100))
        verdict_conf = int(getattr(out.risk, "confidence", conf_pct) or conf_pct)
        src_cls = str((out.tampering.metadata_summary or {}).get("source_classification") or "Document")
        c_cls_l, c_cls_m, c_cls_r = st.columns([1.8, 1.2, 0.75], vertical_alignment="center")
        c_cls_l.markdown(
            f"<div style='font-size:12.5px; color:var(--canvas-muted);'>"
            f"Type: <strong style='color:var(--canvas-text);'>{html.escape(out.document_type)}</strong> "
            f"<span class='ds-pill primary' style='margin-left:4px;'>{conf_pct}%</span> "
            f"<span class='ds-pill' style='margin-left:4px;'>{html.escape(src_cls)}</span> "
            f"<span class='ds-pill' style='margin-left:4px;'>Verdict Conf: {verdict_conf}%</span></div>",
            unsafe_allow_html=True,
        )
        override_opts = [t for t in DOCUMENT_TYPES if t != "Auto-detect"]
        default_ov = override_opts.index(out.document_type) if out.document_type in override_opts else 0
        picked_ov = c_cls_m.selectbox(
            "Override Type",
            override_opts,
            index=default_ov,
            key=f"{key_prefix}_ov_sel_{out.document_id}",
            label_visibility="collapsed",
        )
        if c_cls_r.button("Override", key=f"{key_prefix}_ov_btn_{out.document_id}", **STRETCH_KW):
            st.session_state["trigger_rescan_type"] = picked_ov
            st.session_state["trigger_rescan"] = True
            _go("Verify Document", picked_ov)
            st.rerun()

        if out.classification_unsure and out.suggested_type:
            c_warn, c_fix = st.columns([2.2, 1.0], vertical_alignment="center")
            c_warn.warning(
                f"Moderate match ({conf_pct}%). Suggested: **{out.suggested_type}**."
            )
            if c_fix.button(f"Use {out.suggested_type}", key=f"{key_prefix}_switch_type_{out.document_id}", **STRETCH_KW):
                st.session_state["trigger_rescan_type"] = out.suggested_type
                st.session_state["trigger_rescan"] = True
                _go("Verify Document", out.suggested_type)
                st.rerun()

        with st.container(border=True):
            render_html(
                "<div class='ds-section-title' style='margin-bottom:10px;'>Why this score</div>"
            )
            passed_chks = [c for c in out.consistency_checks if (c.status or "").strip().lower() == "pass"]
            skipped_chks = [c for c in out.consistency_checks if (c.status or "").strip().lower() in ("skipped", "info")]
            flagged_chks = [c for c in out.consistency_checks if (c.status or "").strip().lower() not in ("pass", "skipped", "info")]

            for ind in out.tampering.indicators:
                tone = "danger" if ind.severity == "High" else ("warning" if ind.severity == "Medium" else "info")
                col_h = "#B91C1C" if ind.severity == "High" else ("#B45309" if ind.severity == "Medium" else "#1D4ED8")
                ic = lucide_svg("alert-triangle", 15, col_h)
                render_html(
                    f"<div style='display:flex; gap:10px; align-items:flex-start; padding:11px 13px; margin-bottom:8px; border-radius:10px; background:var(--stone-50); border:1px solid var(--border);'>"
                    f"<div style='padding-top:2px;'>{ic}</div>"
                    f"<div style='flex:1; min-width:0;'>"
                    f"<div style='display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap;'>"
                    f"<span style='font-size:13px; font-weight:600; color:var(--text);'>[{html.escape(ind.id)} &bull; Page {ind.page}] {html.escape(ind.title)}</span>"
                    f"<span class='ds-pill {tone}'>{html.escape(ind.severity)} &bull; +{ind.points}</span></div>"
                    f"<div style='font-size:12px; color:var(--muted); margin-top:3px;'>{html.escape(ind.description)}</div>"
                    f"</div></div>"
                )
            for chk in flagged_chks:
                ic_k, tone, col_h = (
                    ("alert-triangle", "warning", "#B45309")
                    if (chk.status or "").strip().lower() in ("warning", "warn")
                    else ("x-circle", "danger", "#B91C1C")
                )
                ic = lucide_svg(ic_k, 15, col_h)
                render_html(
                    f"<div style='display:flex; gap:10px; align-items:flex-start; padding:11px 13px; margin-bottom:8px; border-radius:10px; background:var(--stone-50); border:1px solid var(--border);'>"
                    f"<div style='padding-top:2px;'>{ic}</div>"
                    f"<div style='flex:1; min-width:0;'>"
                    f"<div style='display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap;'>"
                    f"<span style='font-size:13px; font-weight:600; color:var(--text);'>{html.escape(chk.check_name)}</span>"
                    f"<span class='ds-pill {tone}'>{html.escape(chk.severity)} &bull; +{chk.points}</span></div>"
                    f"<div style='font-size:12px; color:var(--muted); margin-top:3px;'>{html.escape(chk.details)}</div>"
                    f"</div></div>"
                )
            for chk in passed_chks:
                ic = lucide_svg("check-circle-2", 15, "#15803D")
                render_html(
                    f"<div style='display:flex; gap:10px; align-items:flex-start; padding:11px 13px; margin-bottom:8px; border-radius:10px; background:var(--stone-50); border:1px solid var(--border);'>"
                    f"<div style='padding-top:2px;'>{ic}</div>"
                    f"<div style='flex:1; min-width:0;'>"
                    f"<div style='display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap;'>"
                    f"<span style='font-size:13px; font-weight:600; color:var(--text);'>{html.escape(chk.check_name)}</span>"
                    f"<span class='ds-pill success'>Passed &bull; +0</span></div>"
                    f"<div style='font-size:12px; color:var(--muted); margin-top:3px;'>{html.escape(chk.details)}</div>"
                    f"</div></div>"
                )
            if skipped_chks:
                with st.expander(f"Checks skipped / external info ({len(skipped_chks)})", expanded=False):
                    for chk in skipped_chks:
                        ic = lucide_svg("minus-circle", 15, "#55665E")
                        render_html(
                            f"<div style='display:flex; gap:10px; align-items:flex-start; padding:8px 10px; margin-bottom:6px; border-radius:8px; background:var(--surface-2); border:1px solid var(--border);'>"
                            f"<div style='padding-top:2px;'>{ic}</div>"
                            f"<div style='flex:1; min-width:0;'>"
                            f"<div style='font-size:12.5px; font-weight:600; color:var(--text);'>{html.escape(chk.check_name)}</div>"
                            f"<div style='font-size:12px; color:var(--muted); margin-top:2px;'>{html.escape(chk.details)}</div>"
                            f"</div></div>"
                        )

        with st.container(border=True):
            render_html(
                "<div class='ds-section-title' style='margin-bottom:10px;'>Extracted details</div>"
            )
            render_extracted_details_grid(out.detector_fields, out.missing_fields)

        # Action Bar: Download PDF | Export JSON | Re-scan | False Alarm | Delete
        b1, b2, b3, b4, b5 = st.columns(5, gap="small")
        with b1:
            st.download_button(
                "Download PDF",
                data=out.pdf_report_bytes,
                file_name=f"{out.document_id}_report.pdf",
                mime="application/pdf",
                type="primary",
                **STRETCH_KW,
                key=f"{key_prefix}_dl_pdf_{out.document_id}",
            )
        with b2:
            json_payload = json.dumps(
                {
                    "document_id": out.document_id,
                    "file_type": src_cls,
                    "doc_type": out.document_type,
                    "verdict": out.verdict,
                    "confidence": verdict_conf,
                    "risk_score": out.risk.score,
                    "findings": [
                        {
                            "region_id": ind.id,
                            "page": ind.page,
                            "bbox": list(ind.bbox) if ind.bbox else None,
                            "signal_type": ind.category,
                            "severity": ind.severity,
                            "score": ind.points,
                            "reason": ind.description,
                        }
                        for ind in out.tampering.indicators
                    ]
                    + [
                        {
                            "region_id": c.check_name,
                            "signal_type": c.scope,
                            "severity": c.severity,
                            "score": c.points,
                            "reason": c.details,
                        }
                        for c in flagged_chks
                    ],
                    "checks_passed": [c.check_name for c in passed_chks],
                    "checks_skipped": [{"check": c.check_name, "reason": c.details} for c in skipped_chks],
                    "extracted_fields": out.detector_fields,
                    "missing_fields": out.missing_fields,
                },
                indent=2,
            ).encode("utf-8")
            st.download_button(
                "Export JSON",
                data=json_payload,
                file_name=f"{out.document_id}_report.json",
                mime="application/json",
                **STRETCH_KW,
                key=f"{key_prefix}_dl_json_{out.document_id}",
            )
        with b3:
            if st.button("Re-scan", **STRETCH_KW, key=f"{key_prefix}_rescan_{out.document_id}"):
                st.session_state["last_analysis"] = None
                st.session_state["trigger_rescan"] = True
                _go("Verify Document")
                st.rerun()
        with b4:
            if st.button("False Alarm", **STRETCH_KW, key=f"{key_prefix}_fa_{out.document_id}"):
                fa_log = st.session_state.setdefault("false_alarm_log", [])
                fa_entry = {
                    "document_id": out.document_id,
                    "doc_type": out.document_type,
                    "file_type": src_cls,
                    "score": out.risk.score,
                }
                if fa_entry not in fa_log:
                    fa_log.append(fa_entry)
                if fb_service and fb_service.is_connected:
                    from services.firestore import log_audit_event

                    log_audit_event(
                        fb_service,
                        document_id=out.document_id,
                        event_type="mark_false_alarm",
                        analyst_id=analyst_id,
                        details=fa_entry,
                    )
                st.toast("Marked as False Alarm for quality tracking ✓")
        with b5:
            if st.button("Delete", **STRETCH_KW, key=f"{key_prefix}_del_{out.document_id}"):
                from services.firestore import delete_user_records

                user_obj = st.session_state.get("user") or {}
                owner_uid = str(user_obj.get("uid") or user_obj.get("email") or analyst_id).strip()
                delete_user_records(
                    [out.document_id],
                    fb_service=fb_service if (sync_fb and fb_service.is_connected) else None,
                    owner_uid=owner_uid,
                )
                st.rerun()

    # Raw Technical Details strictly inside collapsed expander
    with st.expander("Technical details", expanded=False):
        st.json(
            {
                "document_id": out.document_id,
                "sha256_hash": out.sha256_hash,
                "perceptual_dhash": out.perceptual_dhash,
                "ocr_engine": out.fields.ocr_engine_used,
                "classification_confidence": out.classification_confidence,
                "metadata_summary": out.tampering.metadata_summary,
                "raw_extracted_fields": out.detector_fields,
            }
        )


def render(
    records: List[Dict[str, Any]],
    fb_service: FirebaseService,
    sync_fb: bool,
    upload_storage: bool,
    analyst_id: str,
    admin_configured: bool = False,
) -> None:
    """Render designed Reports center with live session & archived Firestore views."""
    render_topbar("Forensic Reports", fb_connected=fb_service.is_connected, analyst_id=analyst_id, records=records, active_key="rp", admin_configured=admin_configured)

    render_html(
        "<div class='ds-eyebrow'>Evidence &amp; Explainability</div>"
        "<h1 class='ds-page-title'>Forensic <span class='ds-accent-it'>Reports</span></h1>"
        "<p class='ds-subtitle'>Inspect score evidence, tamper overlays, and verified extracted attributes.</p>"
    )
    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    session_results: List[Dict[str, Any]] = st.session_state.get("session_results", [])
    session_by_id = {item["document_id"]: item["output"] for item in session_results if item.get("output")}

    all_ids = [str(r.get("document_id")) for r in records if r.get("document_id")]
    for sid in session_by_id:
        if sid not in all_ids:
            all_ids.insert(0, sid)

    if not all_ids:
        render_empty_state(
            "file-text",
            "No forensic reports available",
            "Analyze a document in Verify Document to generate a full visual & rule report.",
        )
        return

    default_id = st.session_state.get("selected_report_doc_id")
    default_idx = all_ids.index(default_id) if default_id in all_ids else 0
    chosen_id = st.selectbox("Select Verification Record", all_ids, index=default_idx, key="rp_select_id")
    st.session_state["selected_report_doc_id"] = chosen_id

    out: Optional[AnalysisOutput] = session_by_id.get(chosen_id)
    if out is not None:
        render_report_body(out, fb_service, sync_fb, upload_storage, analyst_id, key_prefix="rp")
        return

    # Designed view for historical Firestore record (never raw top-level st.json!)
    rec = next((r for r in records if str(r.get("document_id")) == chosen_id), {})
    user_obj = st.session_state.get("user") or {}
    owner_uid = str(user_obj.get("uid") or user_obj.get("email") or analyst_id).strip()
    detail_cache = st.session_state.setdefault("_archived_detail_cache", {})
    if chosen_id not in detail_cache:
        detail_cache[chosen_id] = (
            fb_service.fetch_analysis_detail(chosen_id, owner_uid=owner_uid)
            if fb_service and fb_service.is_connected
            else None
        )
    detail: Dict[str, Any] = detail_cache.get(chosen_id) or {}

    score = int(rec.get("risk_score", 0) or 0)
    dtype = str(rec.get("document_type") or "Document")
    fname = str(rec.get("filename") or "archived_document")
    info: Dict[str, Any] = rec.get("extracted_info") or {}
    clean_info = {
        k: v
        for k, v in info.items()
        if v not in (None, "", [], 0) and k not in ("ocr_engine_used", "line_item_count")
    }

    col_left, col_right = st.columns([1.0, 1.35], gap="large")
    with col_left:
        with st.container(border=True):
            render_html("<div class='ds-section-title' style='margin-bottom:8px;'>Document Preview</div>")
            preview_b64 = str(detail.get("preview_jpeg_b64") or "").strip()
            if preview_b64:
                try:
                    import base64

                    _prev_raw = base64.b64decode(preview_b64)
                    st.image(
                        _prev_raw,
                        **STRETCH_KW,
                        caption=f"{fname} — Marked Visual Evidence",
                    )
                    st.download_button(
                        "Download Marked Image (JPG)",
                        data=_prev_raw,
                        file_name=f"{chosen_id}_marked.jpg",
                        mime="image/jpeg",
                        type="primary",
                        **STRETCH_KW,
                        key=f"rp_hist_img_{chosen_id}",
                    )
                except Exception:
                    preview_b64 = ""
            if not preview_b64:
                trig = rec.get("triggered_indicators") or []
                flag_txt = f"{len(trig)} flagged check(s)" if trig else "No anomalies flagged"
                render_html(
                    f"<div style='padding:16px; border-radius:10px; background:var(--surface-2); border:1px solid var(--border);'>"
                    f"<div style='font-size:14px; font-weight:600; color:var(--text); margin-bottom:6px;'>{html.escape(fname)}</div>"
                    f"<div style='font-size:12.5px; color:var(--muted); line-height:1.5;'>"
                    f"Type: <strong style='color:var(--text);'>{html.escape(dtype)}</strong><br>"
                    f"Status: <strong style='color:var(--text);'>{html.escape(flag_txt)}</strong><br>"
                    f"Legacy record scanned before preview snapshots were enabled; re-scan to inspect marked regions."
                    f"</div></div>"
                )
            st.caption(f"Timestamp: `{str(rec.get('upload_timestamp') or '')[:19].replace('T', ' ')}`")

    with col_right:
        render_verdict_card(
            doc_id=chosen_id,
            doc_type=dtype,
            filename=fname,
            score=score,
            summary=str(detail.get("risk_summary") or rec.get("risk_level") or "Archived verification verdict stored in Cloud Firestore."),
        )
        arch_inds = detail.get("tampering_indicators") or []
        arch_chks = [c for c in (detail.get("consistency_checks") or []) if c.get("status") in ("fail", "warning")]
        if arch_inds or arch_chks:
            with st.container(border=True):
                render_html("<div class='ds-section-title' style='margin-bottom:8px;'>Why this score</div>")
                for c in arch_chks[:4]:
                    st.markdown(f"- **{c.get('check_name')}**: {c.get('details')}")
                for ind in arch_inds[:4]:
                    st.markdown(f"- **[Page {ind.get('page', 1)}] {ind.get('title')}**: {ind.get('description')}")
        with st.container(border=True):
            render_html("<div class='ds-section-title' style='margin-bottom:10px;'>Extracted details</div>")
            render_extracted_details_grid(clean_info)

        json_bytes = json.dumps(
            {
                "document_id": chosen_id,
                "filename": fname,
                "document_type": dtype,
                "risk_score": score,
                "extracted_fields": clean_info,
            },
            indent=2,
        ).encode("utf-8")
        ab1, ab2 = st.columns(2, gap="small")
        ab1.download_button(
            "Export JSON",
            data=json_bytes,
            file_name=f"{chosen_id}_summary.json",
            mime="application/json",
            **STRETCH_KW,
            key=f"rp_hist_json_{chosen_id}",
        )
        if ab2.button("Delete Record", **STRETCH_KW, key=f"rp_hist_del_{chosen_id}"):
            from services.firestore import delete_user_records

            user_obj = st.session_state.get("user") or {}
            owner_uid = str(user_obj.get("uid") or user_obj.get("email") or analyst_id).strip()
            delete_user_records(
                [chosen_id],
                fb_service=fb_service if (sync_fb and fb_service.is_connected) else None,
                owner_uid=owner_uid,
            )
            st.rerun()

    with st.expander("Technical details", expanded=False):
        st.json(rec)

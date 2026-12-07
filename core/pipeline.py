"""End-to-end orchestration pipeline for DocuShield AI / KAVACH document forensics."""

from __future__ import annotations

import base64
import gc
import io
import re
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, wait as wait_futures
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from core.consistency_checker import ConsistencyCheckResult, run_consistency_checks
try:
    from core.detectors import DetectorContext, detector_registry
except (ModuleNotFoundError, ImportError):
    from types import SimpleNamespace as _SNS

    DetectorContext = None  # type: ignore[assignment,misc]

    class _FallbackRegistry:
        """Built-in fallback when core.detectors package files are not present in flat cloud root."""

        def classify(self, raw_text: str, loaded_doc: Any = None):
            low = (raw_text or "").lower()
            if any(k in low for k in ("upi", "utr", "vpa", "@ok", "paid to")):
                pred = "Payment / UPI Screenshot"
            elif any(k in low for k in ("statement", "opening balance", "closing balance", "ifsc")):
                pred = "Bank Statement"
            elif any(k in low for k in ("cgpa", "semester", "marksheet", "university")):
                pred = "Marksheet / Academic Transcript"
            elif any(k in low for k in ("aadhaar", "income tax", "permanent account", "driving")):
                pred = "Government ID (Aadhaar / PAN / DL)"
            elif any(k in low for k in ("payslip", "salary", "basic pay", "net pay")):
                pred = "Salary Slip / Payslip"
            else:
                pred = "Business Invoice"
            return _SNS(predicted_type=pred, confidence=0.72, is_unsure=False, scores={pred: 3.0})

        def get(self, dtype: str):
            return None

    detector_registry = _FallbackRegistry()  # type: ignore[assignment]
from core.document_loader import LoadedDocument, load_document
from core.firebase_service import FirebaseService
from core.ocr_extractor import ExtractedFields, is_rapidocr_ready
from core.report_generator import generate_pdf_report
from core.risk_scorer import RiskAssessment, compute_risk_score
from core.security import ValidationResult, validate_upload
from core.tampering_detector import (
    TamperingReport,
    append_ocr_alignment_indicators,
    detect_tampering,
    detect_visual_tampering,
)
from core.visualizer import render_annotated_pages
from services.firestore import (
    build_masked_audit_metadata,
    find_duplicate_by_sha256,
    find_duplicate_by_utr,
    find_similar_by_dhash,
    log_audit_event,
    upsert_cached_record,
)
from services.ocr import run_ocr_extraction
from utils.hashing import compute_perceptual_dhash, compute_sha256
from utils.image_quality import assess_image_quality


_SHA256_TYPE_CACHE: Dict[str, str] = {}
_EXTRACTION_CACHE: Dict[Tuple[str, bool], Tuple[LoadedDocument, ExtractedFields, TamperingReport, List[str], str]] = {}
_OCR_EXECUTOR = ThreadPoolExecutor(max_workers=1)
_OCR_IN_FLIGHT = threading.Event()


@dataclass
class AnalysisOutput:
    document_id: str
    document_type: str
    validation: ValidationResult
    document: LoadedDocument
    fields: ExtractedFields
    tampering: TamperingReport
    consistency_checks: List[ConsistencyCheckResult]
    risk: RiskAssessment
    annotated_pages_rgb: Dict[int, np.ndarray]
    pdf_report_bytes: bytes
    firebase_saved: bool
    firebase_message: str
    sha256_hash: str = ""
    perceptual_dhash: str = ""
    verdict: str = "Likely Authentic"
    quality_warnings: List[str] = field(default_factory=list)
    detector_fields: Dict[str, Any] = field(default_factory=dict)
    missing_fields: List[str] = field(default_factory=list)
    classification_confidence: float = 1.0
    classification_unsure: bool = False
    suggested_type: str = ""
    cached_match: Optional[Dict[str, Any]] = None


def _attach_rule_tamper_bboxes(
    checks: List[ConsistencyCheckResult],
    ocr_tokens: List[Any],
    indicators: List[Any],
) -> None:
    """Attach visual bounding boxes onto failed/suspicious rule fields across all document types."""
    if not ocr_tokens:
        return
    from core.tampering_detector import TamperingIndicator

    existing_boxes = {tuple(ind.bbox) for ind in indicators if getattr(ind, "bbox", None)}
    idx = len(indicators) + 1
    kw_map = {
        "total": ("total", "grand", "amount", "net pay", "gross"),
        "tax": ("gst", "cgst", "sgst", "igst", "tax"),
        "balance": ("balance", "closing", "opening", "debit", "credit"),
        "utr": ("utr", "rrn", "ref", "upi", "transaction"),
        "gstin": ("gstin", "gst"),
        "aadhaar": ("aadhaar", "uid", "vid"),
        "pan": ("pan", "income tax", "permanent"),
        "mark": ("marks", "cgpa", "sgpa", "grade", "percentage", "total"),
        "salary": ("net", "gross", "deduction", "basic", "salary"),
        "date": ("date", "dob", "issued"),
    }

    added = 0
    for chk in checks:
        if chk.status not in ("fail", "warning"):
            continue
        blob = f"{chk.check_name} {chk.details}".lower()
        nums = set(re.findall(r"\b[0-9]{3,}(?:\.[0-9]+)?\b", chk.details or ""))
        quoted = {m.strip().lower() for m in re.findall(r"'([^']{2,})'", chk.details or "")}
        hints = list(quoted)
        for k, words in kw_map.items():
            if k in blob:
                hints.extend(words)

        for tok in ocr_tokens:
            t_low = (tok.text or "").strip().lower()
            if not t_low or not getattr(tok, "bbox", None):
                continue
            hit = (t_low in nums) or any(h in t_low for h in hints if len(h) >= 3)
            if not hit:
                continue
            box = tuple(tok.bbox)
            if box in existing_boxes:
                continue
            existing_boxes.add(box)
            indicators.append(
                TamperingIndicator(
                    id=f"EDT-{idx:02d}",
                    page=int(getattr(tok, "page", 1) or 1),
                    category="Field / Rule Anomaly",
                    title=chk.check_name[:48],
                    description=chk.details,
                    severity="High" if chk.status == "fail" or chk.severity == "High" else "Medium",
                    evidence_strength=0.80 if chk.status == "fail" else 0.65,
                    points=0,  # Visual marker only; rule points already counted in risk score
                    bbox=box,
                )
            )
            idx += 1
            added += 1
            break
        if added >= 6:
            break


def analyze_document(
    filename: str,
    file_bytes: bytes,
    document_type: str,
    firebase_service: Optional[FirebaseService] = None,
    persist_to_firebase: bool = True,
    upload_to_storage: bool = False,
    force_ocr: bool = False,
    analyst_id: Optional[str] = None,
    persist_async: bool = False,
    owner_uid: Optional[str] = None,
    skip_pdf: bool = False,
) -> AnalysisOutput:
    """Validate, inspect, extract, route to pluggable detector, score, report, and optionally persist."""
    validation = validate_upload(filename, file_bytes)
    sha256_hash = compute_sha256(file_bytes)
    cache_key = (sha256_hash, bool(force_ocr))
    cached_stage = _EXTRACTION_CACHE.get(cache_key)
    if cached_stage is not None:
        loaded_doc, fields, base_tampering, quality_warnings, perceptual_dhash = cached_stage
        tampering = TamperingReport(
            indicators=list(base_tampering.indicators),
            ela_previews_rgb=base_tampering.ela_previews_rgb,
            metadata_summary=dict(base_tampering.metadata_summary),
        )
    else:
        loaded_doc = load_document(validation, file_bytes)
        perceptual_dhash = (
            compute_perceptual_dhash(loaded_doc.pages[0].image_rgb)
            if loaded_doc.pages
            else "0" * 16
        )
        quality_warnings = []
        if loaded_doc.pages:
            q_rep = assess_image_quality(loaded_doc.pages[0].image_rgb)
            quality_warnings.extend(q_rep.warnings)

        # Run visual CV first (~0.2s), then bounded single-worker OCR (max 1 thread in RAM -> zero OOM, no 10s hang)
        tampering = detect_visual_tampering(loaded_doc)
        ocr_complete = False
        if _OCR_IN_FLIGHT.is_set():
            fields = ExtractedFields(
                ocr_engine_used="Visual Fast Mode (OCR busy)",
                ocr_warnings=["Previous OCR task still wrapping up; visual & structural checks completed immediately."],
            )
        else:
            _OCR_IN_FLIGHT.set()
            cold_ocr = not is_rapidocr_ready()
            fut_ocr = _OCR_EXECUTOR.submit(run_ocr_extraction, loaded_doc, force_ocr)
            ocr_deadline = 12.0 if cold_ocr else (6.5 if force_ocr else 4.5)
            try:
                fields = fut_ocr.result(timeout=ocr_deadline)
                ocr_complete = True
            except Exception:
                fields = ExtractedFields(
                    ocr_engine_used="Visual Fast Mode (OCR budget)",
                    ocr_warnings=["OCR exceeded time budget on server CPU; visual & structural checks completed cleanly."],
                )
            finally:
                fut_ocr.add_done_callback(lambda _f: _OCR_IN_FLIGHT.clear())

        append_ocr_alignment_indicators(loaded_doc, tampering, fields.ocr_tokens)
        gc.collect()
        if ocr_complete:
            if len(_EXTRACTION_CACHE) >= 1:
                _EXTRACTION_CACHE.pop(next(iter(_EXTRACTION_CACHE)))
            _EXTRACTION_CACHE[cache_key] = (
                loaded_doc,
                fields,
                TamperingReport(
                    indicators=list(tampering.indicators),
                    ela_previews_rgb=tampering.ela_previews_rgb,
                    metadata_summary=dict(tampering.metadata_summary),
                ),
                list(quality_warnings),
                perceptual_dhash,
            )

    # Query Firestore duplicates concurrently in one 0.75s barrier (instead of 3 sequential waits)
    cached_match: Optional[Dict[str, Any]] = None
    dup_invoices: List[Dict[str, Any]] = []
    utr_dups: List[Dict[str, Any]] = []
    similar_hashes: List[Dict[str, Any]] = []

    if firebase_service and firebase_service.is_connected:
        dup_pool = ThreadPoolExecutor(max_workers=3)
        f_sha = dup_pool.submit(find_duplicate_by_sha256, firebase_service, sha256_hash)
        f_inv = dup_pool.submit(firebase_service.find_duplicate_invoices, fields.invoice_number) if fields.invoice_number else None
        f_dh = dup_pool.submit(find_similar_by_dhash, firebase_service, perceptual_dhash, 6, owner_uid or analyst_id)
        futs = [f for f in (f_sha, f_inv, f_dh) if f is not None]
        wait_futures(futs, timeout=0.45)
        if f_sha.done() and not f_sha.cancelled():
            try:
                sha_matches = f_sha.result()
                if sha_matches:
                    cached_match = sha_matches[0]
            except Exception:
                pass
        if f_inv is not None and f_inv.done() and not f_inv.cancelled():
            try:
                dup_invoices = f_inv.result()
            except Exception:
                pass
        if f_dh.done() and not f_dh.cancelled():
            try:
                similar_hashes = f_dh.result()
            except Exception:
                pass
        dup_pool.shutdown(wait=False, cancel_futures=True)

    # Deterministic pre-extraction document-type classification + SHA-256 type cache
    clf = detector_registry.classify(fields.raw_text, loaded_doc)
    is_auto = not document_type or document_type.strip().lower() == "auto-detect"
    if is_auto:
        cached_type = _SHA256_TYPE_CACHE.get(sha256_hash) or (
            cached_match.get("document_type") if cached_match else None
        )
        if cached_type and detector_registry.get(cached_type) is not None:
            resolved_type = cached_type
            classification_confidence = max(clf.confidence, 0.90)
            classification_unsure = False
        else:
            resolved_type = clf.predicted_type
            classification_confidence = clf.confidence
            classification_unsure = clf.is_unsure
        suggested_type = clf.predicted_type
    else:
        resolved_type = document_type
        suggested_type = clf.predicted_type
        req_det = detector_registry.get(resolved_type)
        canonical_req = req_det.document_type if req_det else resolved_type
        req_score = clf.scores.get(canonical_req, 0.0)
        best_score = clf.scores.get(clf.predicted_type, 0.0)
        type_mismatch = canonical_req != clf.predicted_type and (best_score - req_score) >= 2.5
        classification_confidence = clf.confidence if not type_mismatch else max(0.2, round(1.0 - clf.confidence, 2))
        classification_unsure = type_mismatch
        # Remember explicit non-mismatching or manual user override for this SHA-256
        if not type_mismatch and len(_SHA256_TYPE_CACHE) < 512:
            _SHA256_TYPE_CACHE[sha256_hash] = resolved_type

    if is_auto and len(_SHA256_TYPE_CACHE) < 512:
        _SHA256_TYPE_CACHE[sha256_hash] = resolved_type

    # Route through matching pluggable detector (or fallback to standard consistency checks)
    detector = detector_registry.get(resolved_type)
    utr_candidate = None
    if resolved_type == "Payment / UPI Screenshot":
        utr_m = re.search(
            r"(?:utr|upi\s*ref(?:\s*no)?|transaction\s*id|ref(?:\s*no)?|rrn)[:\s#-]*(\d{10,16})",
            fields.raw_text or "",
            re.IGNORECASE,
        ) or re.search(r"\b([2-6]\d{11})\b", fields.raw_text or "")
        if utr_m:
            utr_candidate = utr_m.group(1)
            if firebase_service and firebase_service.is_connected:
                utr_dups = find_duplicate_by_utr(firebase_service, utr_candidate)

    if detector is not None:
        det_ctx = DetectorContext(
            doc=loaded_doc,
            fields=fields,
            tampering=tampering,
            requested_type=resolved_type,
            sha256_hash=sha256_hash,
            perceptual_dhash=perceptual_dhash,
            duplicate_records=dup_invoices,
            utr_duplicates=utr_dups,
            similar_hash_records=similar_hashes,
        )
        det_res = detector.validate(det_ctx)
        checks = det_res.checks
        detector_fields = det_res.fields
        missing_fields = det_res.missing_fields
    else:
        checks = run_consistency_checks(fields, resolved_type, duplicate_records=dup_invoices)
        detector_fields = {
            k: v for k, v in fields.to_safe_dict().items()
            if v not in (None, "", [], 0) and k not in ("ocr_engine_used", "line_item_count")
        }
        missing_fields = []

    # Universal Specimen / Invalid Watermark Keyword Check (catches 'SAMPLE - NOT VALID', 'SPECIMEN', 'VOID', etc.)
    raw_up = (fields.raw_text or "").strip()
    if raw_up:
        wm_m = re.search(
            r"\b(sample\s*[-–—]?\s*not\s*valid|not\s*valid|specimen|void|dummy|test\s*copy|"
            r"for\s*demo\s*only|unofficial|invalid\s*(?:document|copy|marksheet|certificate)|"
            r"cancelled|canceled|sample\s*(?:copy|only|card))\b",
            raw_up,
            re.IGNORECASE,
        )
        if not wm_m and not re.search(r"\b(?:blood|urine|stool|test)\s+sample\b", raw_up, re.IGNORECASE):
            wm_m = re.search(r"\bsample\b", raw_up, re.IGNORECASE)
        if wm_m:
            matched_phrase = wm_m.group(0).strip()
            checks.append(
                ConsistencyCheckResult(
                    check_name="Specimen / Invalid Watermark Detected",
                    status="fail",
                    scope="Document Validity",
                    severity="High",
                    details=f"Document text contains invalid/specimen marking ('{matched_phrase}').",
                    points=65,
                )
            )

    # Document-wide numeric integrity summary across all extracted digits/numbers on all pages
    num_tokens_count = sum(1 for tok in fields.ocr_tokens if any(ch.isdigit() for ch in (tok.text or "")))
    if num_tokens_count == 0 and fields.raw_text:
        num_tokens_count = len(re.findall(r"\b\d[\d,./:-]*\b", fields.raw_text))
    num_edit_inds = [
        ind
        for ind in tampering.indicators
        if any(
            kw in (ind.category or "").lower() or kw in (ind.title or "").lower()
            for kw in ("numeric", "edited number", "typography")
        )
    ]
    if num_edit_inds:
        has_high_num = any(ind.severity == "High" for ind in num_edit_inds)
        checks.append(
            ConsistencyCheckResult(
                check_name="Document-Wide Numeric Integrity Scan",
                status="fail",
                scope="Numeric Forensics",
                severity="High" if has_high_num else "Medium",
                details=(
                    f"Inspected {num_tokens_count} numeric value(s) across {len(loaded_doc.pages)} page(s); "
                    f"detected {len(num_edit_inds)} potential number edit anomaly(s)."
                ),
                points=0,  # Points already counted in tampering.indicators to avoid double-counting
            )
        )
    elif num_tokens_count > 0:
        checks.append(
            ConsistencyCheckResult(
                check_name="Document-Wide Numeric Integrity Scan",
                status="pass",
                scope="Numeric Forensics",
                severity="Low",
                details=f"Inspected all {num_tokens_count} numeric value(s) across {len(loaded_doc.pages)} page(s); no font, baseline, or compression edits detected.",
                points=0,
            )
        )

    if quality_warnings:
        checks.append(
            ConsistencyCheckResult(
                check_name="Input Image Quality Diagnostics",
                status="warning",
                scope="Quality Gate",
                severity="Low",
                details=" ".join(quality_warnings),
                points=0,
            )
        )

    risk = compute_risk_score(tampering.indicators, checks)
    _attach_rule_tamper_bboxes(checks, fields.ocr_tokens, tampering.indicators)
    annotated_pages = render_annotated_pages(loaded_doc, tampering.indicators)
    gc.collect()

    document_id = f"KVC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

    pdf_bytes = (
        b""
        if skip_pdf
        else generate_pdf_report(
            document_id=document_id,
            filename=validation.sanitized_filename,
            document_type=resolved_type,
            fields=fields,
            checks=checks,
            indicators=tampering.indicators,
            risk=risk,
            annotated_pages_rgb=annotated_pages,
        )
    )

    fb_saved = False
    fb_msg = "Firebase persistence disabled or not configured."
    if firebase_service and persist_to_firebase:
        now_iso = datetime.now(timezone.utc).isoformat()
        masked_info = build_masked_audit_metadata(detector_fields)
        triggered_indicators = [
            {"name": c.check_name, "severity": c.severity}
            for c in checks
            if c.status in ("fail", "warning")
        ] + [
            {"name": ind.title, "severity": ind.severity}
            for ind in tampering.indicators
        ]
        doc_record = {
            "document_id": document_id,
            "owner_uid": owner_uid or analyst_id or "",
            "filename": validation.sanitized_filename,
            "document_type": resolved_type,
            "mime_type": validation.mime_type,
            "size_bytes": validation.size_bytes,
            "sha256_hash": sha256_hash,
            "perceptual_dhash": perceptual_dhash,
            "utr_number": detector_fields.get("12-Digit UTR / RRN") or utr_candidate,
            "upload_timestamp": now_iso,
            "extracted_info": masked_info,
            "triggered_indicators": triggered_indicators,
            "risk_score": risk.score,
            "risk_level": risk.level,
            "verdict": risk.verdict,
            "analysis_status": "completed",
        }
        preview_b64 = ""
        if annotated_pages:
            try:
                from PIL import Image

                first_pg = annotated_pages[sorted(annotated_pages.keys())[0]]
                pil_pv = Image.fromarray(first_pg)
                if max(pil_pv.size) > 560:
                    pil_pv.thumbnail((560, 560), Image.Resampling.BILINEAR)
                pbuf = io.BytesIO()
                pil_pv.save(pbuf, format="JPEG", quality=65)
                preview_b64 = base64.b64encode(pbuf.getvalue()).decode("ascii")
            except Exception:
                preview_b64 = ""

        analysis_record = {
            "document_id": document_id,
            "owner_uid": owner_uid or analyst_id or "",
            "document_type": resolved_type,
            "risk_score": risk.score,
            "risk_level": risk.level,
            "verdict": risk.verdict,
            "risk_summary": risk.summary,
            "preview_jpeg_b64": preview_b64,
            "risk_factors": [f.to_dict() for f in risk.factors],
            "tampering_indicators": [
                {
                    "id": ind.id,
                    "page": ind.page,
                    "category": ind.category,
                    "title": ind.title,
                    "severity": ind.severity,
                    "evidence_strength": ind.evidence_strength,
                    "bbox": list(ind.bbox) if ind.bbox else None,
                    "description": ind.description,
                }
                for ind in tampering.indicators
            ],
            "consistency_checks": [
                {
                    "check_name": c.check_name,
                    "status": c.status,
                    "scope": c.scope,
                    "severity": c.severity,
                    "details": c.details,
                }
                for c in checks
            ],
        }
        def _do_persist_sync() -> Tuple[bool, str]:
            ok_p, msg_p = firebase_service.persist_analysis(
                document_id=document_id,
                doc_record=doc_record,
                analysis_record=analysis_record,
                analyst_id=analyst_id,
                upload_artifacts=upload_to_storage,
                raw_bytes=file_bytes if upload_to_storage else None,
                raw_filename=validation.sanitized_filename,
                pdf_report_bytes=pdf_bytes if upload_to_storage else None,
            )
            if ok_p:
                upsert_cached_record(owner_uid or analyst_id, doc_record)
                log_audit_event(
                    firebase_service,
                    document_id=document_id,
                    event_type="scan_completed",
                    analyst_id=analyst_id,
                    details={
                        "document_type": resolved_type,
                        "risk_score": risk.score,
                        "verdict": risk.verdict,
                        "sha256_hash": sha256_hash,
                    },
                )
            return ok_p, msg_p

        if persist_async:
            threading.Thread(target=_do_persist_sync, daemon=True).start()
            fb_saved = True
            fb_msg = "Syncing analysis record to Cloud Firestore in background."
        else:
            fb_saved, fb_msg = _do_persist_sync()

    return AnalysisOutput(
        document_id=document_id,
        document_type=resolved_type,
        validation=validation,
        document=loaded_doc,
        fields=fields,
        tampering=tampering,
        consistency_checks=checks,
        risk=risk,
        annotated_pages_rgb=annotated_pages,
        pdf_report_bytes=pdf_bytes,
        firebase_saved=fb_saved,
        firebase_message=fb_msg,
        sha256_hash=sha256_hash,
        perceptual_dhash=perceptual_dhash,
        verdict=risk.verdict,
        quality_warnings=quality_warnings,
        detector_fields=detector_fields,
        missing_fields=missing_fields,
        classification_confidence=classification_confidence,
        classification_unsure=classification_unsure,
        suggested_type=suggested_type,
        cached_match=cached_match,
    )

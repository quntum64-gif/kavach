"""Automated pytest suite for DocuShield AI / KAVACH defensive document forensics."""

from __future__ import annotations

import numpy as np
import pytest

from core.consistency_checker import ConsistencyCheckResult, validate_gstin_checksum
from core.detectors import DetectorContext, detector_registry
from core.document_loader import DocumentLoadError, LoadedDocument, LoadedPage, load_document
from core.ocr_extractor import ExtractedFields
from core.pipeline import analyze_document
from core.risk_scorer import compute_risk_score
from core.sample_generator import (
    generate_synthetic_invoice_png,
    generate_synthetic_tampered_pdf,
)
from core.security import ValidationResult, mask_account_number, redact_sensitive_text, validate_upload
from core.tampering_detector import TamperingReport
from utils.hashing import compute_perceptual_dhash, compute_sha256, hamming_distance
from utils.image_quality import assess_image_quality
from utils.validators import (
    mask_sensitive_id,
    validate_aadhaar_verhoeff,
    validate_driving_licence,
    validate_ifsc,
    validate_pan_format,
    validate_upi_utr,
    validate_upi_vpa,
)


def test_security_magic_bytes_and_sanitization():
    with pytest.raises(ValueError):
        validate_upload("fake.pdf", b"not-a-real-pdf-header")

    with pytest.raises(ValueError):
        validate_upload("disguised.png", b"%PDF-1.7 fake pdf bytes")

    name, png_bytes = generate_synthetic_invoice_png(tampered=False)
    res = validate_upload(f"../../{name}", png_bytes)
    assert res.sanitized_filename == name
    assert res.mime_type == "image/png"


def test_account_masking_and_redaction():
    assert mask_account_number("123456789012") == "XXXXXXXX9012"
    raw = "Please remit to Account No: 987654321098 at Fictional Bank."
    redacted = redact_sensitive_text(raw)
    assert "987654321098" not in redacted
    assert "XXXXXXXX1098" in redacted


def test_gstin_checksum_validation():
    valid, _ = validate_gstin_checksum("29AABCS1429B1ZQ")
    assert valid is True

    invalid_chk, msg = validate_gstin_checksum("29AABCS1429B1Z9")
    assert invalid_chk is False
    assert "check digit" in msg.lower()


def test_malformed_pdf_handled_gracefully():
    val = validate_upload("corrupt.pdf", b"%PDF-1.7\n%%corrupted_body_bytes")
    with pytest.raises(DocumentLoadError):
        load_document(val, b"%PDF-1.7\n%%corrupted_body_bytes")


def test_end_to_end_tampered_pdf_pipeline():
    fname, pdf_bytes = generate_synthetic_tampered_pdf()
    output = analyze_document(
        filename=fname,
        file_bytes=pdf_bytes,
        document_type="Business Invoice",
        firebase_service=None,
        persist_to_firebase=False,
    )
    assert output.risk.score >= 60
    assert output.risk.level == "High Risk"
    assert len(output.tampering.indicators) >= 3
    assert output.pdf_report_bytes.startswith(b"%PDF-")


def test_aadhaar_verhoeff_pan_and_dl_validators():
    # Compute valid 12-digit Verhoeff example check (499118675248 has Verhoeff residue 0)
    ok_aadh, _ = validate_aadhaar_verhoeff("4991 1867 5248")
    assert ok_aadh is True
    bad_aadh, _ = validate_aadhaar_verhoeff("4991 1867 5249")
    assert bad_aadh is False

    ok_pan, _, holder = validate_pan_format("ABCDE1234F")
    assert ok_pan is False  # 'E' is not a valid PAN 4th holder category
    assert holder is None
    ok_pan_p, _, holder_p = validate_pan_format("ABCPZ1234F")
    assert ok_pan_p is True
    assert holder_p == "Individual"

    ok_dl, _ = validate_driving_licence("MH12 20190012345")
    assert ok_dl is True
    bad_dl, _ = validate_driving_licence("ZZ99 20990012345")
    assert bad_dl is False
    assert mask_sensitive_id("499118675248") == "********5248"


def test_upi_validators_and_masking():
    assert validate_upi_vpa("merchant@okicici")[0] is True
    assert validate_upi_vpa("invalid_vpa_without_at")[0] is False
    assert validate_upi_utr("412345678901")[0] is True
    assert validate_upi_utr("111111111111")[0] is False
    assert validate_ifsc("HDFC0001234")[0] is True
    assert validate_ifsc("HDFC1001234")[0] is False


def test_hashing_and_quality_diagnostics():
    d1 = compute_sha256(b"docushield-sample")
    d2 = compute_sha256(b"docushield-sample")
    assert d1 == d2 and len(d1) == 64

    blank = np.zeros((200, 200, 3), dtype=np.uint8)
    q = assess_image_quality(blank)
    assert q.is_low_resolution is True
    assert q.is_blurry is True

    h_a = compute_perceptual_dhash(blank)
    assert hamming_distance(h_a, h_a) == 0


def _make_dummy_ctx(raw_text: str, doc_type: str) -> DetectorContext:
    img = np.full((600, 800, 3), 245, dtype=np.uint8)
    page = LoadedPage(page_number=1, image_rgb=img, width=800, height=600)
    val = ValidationResult("sample.png", "png", "image/png", 1024)
    doc = LoadedDocument(validation=val, raw_bytes=b"0", is_pdf=False, pages=[page])
    fields = ExtractedFields(raw_text=raw_text)
    return DetectorContext(
        doc=doc,
        fields=fields,
        tampering=TamperingReport(),
        requested_type=doc_type,
        sha256_hash="0" * 64,
        perceptual_dhash="0" * 16,
    )


def test_non_upi_pipeline_ocr_and_marksheet_flow(monkeypatch):
    """Ensure non-UPI types with extracted OCR text (marksheets, invoices) never hit UnboundLocalError."""
    import services.ocr as ocr_svc
    from core import ocr_extractor

    def _fake_extract(doc, force_ocr=False):
        return ExtractedFields(
            raw_text="UNIVERSITY STATEMENT OF MARKS\nRoll No: UNI2025001\nMath 80 / 100\nPhysics 70 / 100\nGrand Total: 150 / 200\nPercentage: 75.0%",
            ocr_engine_used="MockOCR",
        )

    monkeypatch.setattr(ocr_extractor, "extract_document_fields", _fake_extract)
    monkeypatch.setattr(ocr_svc, "extract_document_fields", _fake_extract)
    fname, png_bytes = generate_synthetic_invoice_png(tampered=False)
    output = analyze_document(
        filename="marksheet.png",
        file_bytes=png_bytes,
        document_type="Marksheet / Academic Transcript",
        firebase_service=None,
        persist_to_firebase=False,
        skip_pdf=True,
    )
    assert output.document_type == "Marksheet / Academic Transcript"
    assert output.risk.score >= 0


def test_pluggable_detectors_marksheet_and_bank_balance():
    ms_text = (
        "UNIVERSITY STATEMENT OF MARKS\nRoll No: UNI2025001\n"
        "Math 80 / 100\nPhysics 70 / 100\nGrand Total: 190 / 200\nPercentage: 95.0%"
    )
    clf_ms = detector_registry.classify(ms_text, _make_dummy_ctx(ms_text, "Auto-detect").doc)
    assert clf_ms.predicted_type == "Marksheet / Academic Transcript"
    assert clf_ms.is_unsure is False
    ms_det = detector_registry.get("Marksheet / Academic Transcript")
    ms_res = ms_det.validate(_make_dummy_ctx(ms_text, "Marksheet / Academic Transcript"))
    assert any(c.status == "fail" and "Sum" in c.check_name for c in ms_res.checks)
    assert "GSTIN" not in ms_res.fields and "Subtotal" not in ms_res.fields

    bank_text = (
        "BANK ACCOUNT STATEMENT\nOpening Balance: 1000.00\nClosing Balance: 2000.00\nIFSC: HDFC0001234\n"
        "01/04/2026 Opening Balance 1000.00 Cr 1000.00\n"
        "02/04/2026 UPI Deposit 500.00 Cr 2000.00\n"  # deliberate arithmetic break (1000 + 500 != 2000)
    )
    clf_bk = detector_registry.classify(bank_text, _make_dummy_ctx(bank_text, "Auto-detect").doc)
    assert clf_bk.predicted_type == "Bank Statement"
    bk_det = detector_registry.get("Bank Statement")
    bk_res = bk_det.validate(_make_dummy_ctx(bank_text, "Bank Statement"))
    assert any(c.status == "fail" and "Running Balance" in c.check_name for c in bk_res.checks)
    # Must NOT dump NULL invoice template fields into bank statements
    assert "Invoice Number" not in bk_res.fields and "Subtotal" not in bk_res.fields

    slip_text = "MONTHLY SALARY SLIP\nPay Period: Oct 2026\nGross Earnings: 80000\nTotal Deductions: 10000\nNet Pay: 75000"
    clf_slip = detector_registry.classify(slip_text, _make_dummy_ctx(slip_text, "Auto-detect").doc)
    assert clf_slip.predicted_type == "Salary Slip / Payslip"
    slip_det = detector_registry.get("Salary Slip / Payslip")
    slip_res = slip_det.validate(_make_dummy_ctx(slip_text, "Salary Slip / Payslip"))
    assert any(c.status == "fail" and "Net Pay" in c.check_name for c in slip_res.checks)


def test_calibrated_risk_thresholds():
    ok = compute_risk_score([], [ConsistencyCheckResult("OK", "pass", "Test", "Low", "Good", points=0)])
    assert ok.score == 0 and ok.verdict == "Likely Authentic" and ok.level == "Low Risk"

    med = compute_risk_score([], [ConsistencyCheckResult("Rev", "warning", "Test", "Medium", "Warn", points=40)])
    assert med.verdict == "Needs Review" and med.level == "Medium Risk"

    high = compute_risk_score([], [ConsistencyCheckResult("Sus", "fail", "Test", "High", "Bad", points=72)])
    assert high.verdict == "Likely Suspicious" and high.level == "High Risk"


def test_spatial_ocr_row_reconstruction_and_bank_upi_credit():
    from core.ocr_extractor import OCRToken, _reconstruct_spatial_lines

    tokens = [
        OCRToken(page=1, text="1000.00", confidence=0.98, bbox=(320, 102, 410, 120)),
        OCRToken(page=1, text="Sub-Total", confidence=0.99, bbox=(40, 100, 140, 118)),
        OCRToken(page=1, text="1180.00", confidence=0.98, bbox=(320, 142, 410, 160)),
        OCRToken(page=1, text="Grand Total", confidence=0.99, bbox=(40, 140, 150, 158)),
    ]
    rebuilt = _reconstruct_spatial_lines(tokens)
    assert "Sub-Total 1000.00" in rebuilt
    assert "Grand Total 1180.00" in rebuilt

    bank_ok = (
        "BANK ACCOUNT STATEMENT\nOpening Balance: 1000.00\nClosing Balance: 1500.00\n"
        "01/04/2026 Opening Balance 1000.00 Cr 1000.00\n"
        "02/04/2026 UPI/CR/412345678901 Refund 500.00 Cr 1500.00\n"
    )
    bk_det = detector_registry.get("Bank Statement")
    bk_res = bk_det.validate(_make_dummy_ctx(bank_ok, "Bank Statement"))
    assert any(c.status == "pass" and "Running Balance" in c.check_name for c in bk_res.checks)


def test_pdf_embedded_raster_overlay_detection():
    from core.tampering_detector import detect_visual_tampering

    img = np.full((800, 600, 3), 255, dtype=np.uint8)
    page = LoadedPage(
        page_number=1,
        image_rgb=img,
        width=600,
        height=800,
        embedded_text="Tax Invoice sample text " * 5,
        text_spans=[{"text": "1,000.00", "font": "Helvetica", "size": 11.0, "color": 0, "bbox": (100, 200, 180, 218)}],
        image_rects=[(95, 195, 220, 230)],
    )
    val = ValidationResult("overlay.pdf", "pdf", "application/pdf", 2048)
    doc = LoadedDocument(validation=val, raw_bytes=b"%PDF-1.7", is_pdf=True, pages=[page], pdf_metadata={})
    rep = detect_visual_tampering(doc)
    assert any(ind.title == "Embedded Raster Patch Over PDF Text" for ind in rep.indicators)


def test_whole_document_numeric_edit_detection_on_image_and_pdf():
    from core.ocr_extractor import OCRToken
    from core.tampering_detector import TamperingReport, append_ocr_alignment_indicators, detect_visual_tampering

    # 1. Raster image: numeric token shifted vertically & spliced at a higher compression residual
    rng = np.random.default_rng(7)
    base_img = np.clip(242 + rng.normal(0, 2, (400, 600, 3)), 0, 255).astype(np.uint8)
    # Paint a spliced bright-sharp JPEG block over the edited number region (300..380, 110..145)
    base_img[110:145, 300:380] = 255
    base_img[118:136, 310:370] = 15  # crisp high-frequency edited digits block
    page_img = LoadedPage(page_number=1, image_rgb=base_img, width=600, height=400)
    val_img = ValidationResult("edited_num.png", "png", "image/png", 4096)
    doc_img = LoadedDocument(validation=val_img, raw_bytes=b"png", is_pdf=False, pages=[page_img])
    toks = [
        OCRToken(page=1, text="Total", confidence=0.99, bbox=(40, 120, 120, 142)),
        OCRToken(page=1, text="Amount", confidence=0.99, bbox=(130, 120, 220, 142)),
        OCRToken(page=1, text="9500", confidence=0.97, bbox=(302, 108, 378, 144)),  # vertically shifted + taller + spliced
    ]
    rep_img = append_ocr_alignment_indicators(doc_img, TamperingReport(), toks)
    assert len(rep_img.indicators) >= 1
    assert any("9500" in ind.description for ind in rep_img.indicators)

    # 2. Digital PDF: numeric span with mismatched ink color or font/baseline in column
    pdf_page = LoadedPage(
        page_number=1,
        image_rgb=np.full((800, 600, 3), 255, dtype=np.uint8),
        width=600,
        height=800,
        embedded_text="Invoice Subtotal 1000.00 Grand Total 9999.00",
        text_spans=[
            {"text": "Grand Total", "font": "AAA+Helvetica", "size": 11.0, "color": 0x111111, "origin_y": 212.0, "bbox": (50, 200, 150, 215)},
            {"text": "9999.00", "font": "AAA+Helvetica", "size": 11.0, "color": 0x0000FF, "origin_y": 212.0, "bbox": (260, 200, 330, 215)},
            {"text": "20", "font": "AAA+Times", "size": 11.0, "color": 0x111111, "origin_y": 260.0, "bbox": (400, 248, 420, 263)},
            {"text": "25", "font": "AAA+Times", "size": 11.0, "color": 0x111111, "origin_y": 290.0, "bbox": (400, 278, 420, 293)},
            {"text": "94", "font": "BBB+Arial", "size": 11.0, "color": 0x111111, "origin_y": 320.0, "bbox": (400, 308, 420, 323)},
        ],
    )
    val_pdf = ValidationResult("edited_num.pdf", "pdf", "application/pdf", 2048)
    doc_pdf = LoadedDocument(validation=val_pdf, raw_bytes=b"%PDF-1.7", is_pdf=True, pages=[pdf_page], pdf_metadata={})
    rep_pdf = detect_visual_tampering(doc_pdf)
    assert any(ind.title == "Edited Number Ink Color Mismatch" and ind.bbox == (260, 200, 330, 215) for ind in rep_pdf.indicators)
    assert any(ind.title == "Edited Number in Table Column (PDF)" and ind.bbox == (400, 308, 420, 323) for ind in rep_pdf.indicators)

    # 3. Crisp printed black-on-white multi-line text must NOT trigger Noise Floor Anomaly false positives
    import cv2

    clean_sheet = np.full((512, 512, 3), 255, dtype=np.uint8)
    cv2.putText(clean_sheet, "ANALYSIS & DESIGN OF", (130, 215), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (15, 15, 15), 2)
    cv2.putText(clean_sheet, "ALGORITHMS LAB", (130, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (15, 15, 15), 2)
    clean_pg = LoadedPage(page_number=1, image_rgb=clean_sheet, width=512, height=512)
    clean_doc = LoadedDocument(
        validation=ValidationResult("clean_sheet.png", "png", "image/png", 4096),
        raw_bytes=b"png",
        is_pdf=False,
        pages=[clean_pg],
    )
    clean_rep = detect_visual_tampering(clean_doc)
    assert not any(ind.category == "Noise Floor Anomaly" for ind in clean_rep.indicators)

    # 4. PDF grayscale (1.0,) whiteout rectangle over numeric span + CID appended stream -> scores >= 31 (not Low Risk!)
    whiteout_pg = LoadedPage(
        page_number=1,
        image_rgb=np.full((800, 600, 3), 255, dtype=np.uint8),
        width=600,
        height=800,
        embedded_text="Marksheet Internal 94",
        text_spans=[{"text": "94", "font": "Helvetica", "size": 11.0, "color": 0, "bbox": (298, 415, 315, 428)}],
        drawings=[{"rect": (296, 414, 316, 429), "fill": (1.0,), "color": None}],
        appended_stream_tokens=["__APPENDED_CID_TEXT_STREAM__"],
    )
    wo_doc = LoadedDocument(
        validation=ValidationResult("wo.pdf", "pdf", "application/pdf", 2048),
        raw_bytes=b"%PDF-1.7",
        is_pdf=True,
        pages=[whiteout_pg],
        pdf_metadata={},
    )
    wo_rep = detect_visual_tampering(wo_doc)
    wo_risk = compute_risk_score(wo_rep.indicators, [])
    assert wo_risk.score >= 31
    assert any(ind.bbox == (296, 414, 316, 429) for ind in wo_rep.indicators)

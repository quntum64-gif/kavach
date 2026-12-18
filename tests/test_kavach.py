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


def test_numeric_token_and_pdf_mark_edit_forensics():
    import cv2
    from core.ocr_extractor import OCRToken
    from core.tampering_detector import TamperingReport, append_ocr_alignment_indicators, detect_visual_tampering

    # 1. Raster marksheet: crisp uniform numeric tokens vs 1 spliced/whiteout numeric token
    rng = np.random.default_rng(11)
    sheet = np.clip(236 + rng.normal(0, 4.5, (500, 600, 3)), 200, 252).astype(np.uint8)
    toks = []
    for row_idx, val in enumerate(["20", "32", "36", "25", "27", "94"]):
        y_base = 120 + row_idx * 48
        if val == "94":
            # Simulate clean whiteout erase rectangle (bright + ultra-smooth) + darker pasted digits
            sheet[y_base - 18 : y_base + 6, 296:336] = 255
            cv2.putText(sheet, val, (300, y_base), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (0, 0, 0), 2)
        else:
            cv2.putText(sheet, val, (300, y_base), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (45, 45, 45), 1)
        toks.append(OCRToken(page=1, text=val, confidence=0.98, bbox=(298, y_base - 16, 334, y_base + 4)))

    # Add non-numeric subject text to ensure boxes only target edited numeric tokens
    cv2.putText(sheet, "ALGORITHMS LAB", (60, 264), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (45, 45, 45), 1)
    toks.append(OCRToken(page=1, text="ALGORITHMS LAB", confidence=0.98, bbox=(58, 246, 230, 268)))

    pg = LoadedPage(page_number=1, image_rgb=sheet, width=600, height=500)
    doc = LoadedDocument(
        validation=ValidationResult("marksheet.png", "png", "image/png", 4096),
        raw_bytes=b"png",
        is_pdf=False,
        pages=[pg],
    )
    rep = append_ocr_alignment_indicators(doc, TamperingReport(), toks)
    assert any(ind.title == "Edited / Tampered Number Detected" and "94" in ind.description for ind in rep.indicators)
    assert not any("ALGORITHMS" in ind.description for ind in rep.indicators)

    # 2. Digital PDF: numeric span font/color mismatch + grayscale (1.0,) whiteout rectangle
    pdf_pg = LoadedPage(
        page_number=1,
        image_rgb=np.full((700, 550, 3), 255, dtype=np.uint8),
        width=550,
        height=700,
        embedded_text="Marksheet Internal 94",
        text_spans=[
            {"text": "BYOK459", "font": "AAA+Times", "size": 10.5, "color": 0x111111, "bbox": (40, 300, 100, 314)},
            {"text": "YOGA", "font": "AAA+Times", "size": 10.5, "color": 0x111111, "bbox": (120, 300, 170, 314)},
            {"text": "94", "font": "BBB+Helvetica", "size": 11.5, "color": 0x0000FF, "bbox": (298, 298, 316, 315)},
            {"text": "0", "font": "AAA+Times", "size": 10.5, "color": 0x111111, "bbox": (360, 300, 372, 314)},
        ],
        drawings=[{"rect": (296, 297, 318, 316), "fill": (1.0,), "color": None}],
    )
    pdf_doc = LoadedDocument(
        validation=ValidationResult("ms_edit.pdf", "pdf", "application/pdf", 2048),
        raw_bytes=b"%PDF-1.7",
        is_pdf=True,
        pages=[pdf_pg],
        pdf_metadata={},
    )
    pdf_rep = detect_visual_tampering(pdf_doc)
    assert any(ind.bbox == (298, 298, 316, 315) for ind in pdf_rep.indicators)
    assert any(ind.bbox == (296, 297, 318, 316) for ind in pdf_rep.indicators)


def test_signed_session_token_roundtrip(monkeypatch):
    from services import auth

    monkeypatch.setenv("SESSION_SECRET", "unit-test-session-secret-xyz")
    sample_user = {
        "uid": "u123",
        "email": "analyst@example.com",
        "display_name": "Test Analyst",
        "provider": "email",
        "is_demo": False,
    }
    tok = auth.issue_session_token(sample_user)
    assert tok and "." in tok
    restored = auth.verify_session_token(tok)
    assert restored == sample_user
    # Tampered signature must fail cleanly
    tampered = tok[:-4] + ("abcd" if not tok.endswith("abcd") else "efgh")
    assert auth.verify_session_token(tampered) is None


def test_clean_marksheet_with_seal_and_table_rows_zero_false_positives():
    import cv2
    from core.ocr_extractor import OCRToken
    from core.tampering_detector import detect_tampering

    # Simulate an authentic printed VTU marksheet with central circular seal, horizontal table borders, and repeated dates
    img = np.full((600, 500, 3), 252, dtype=np.uint8)
    # Central circular pinkish/grey watermark seal
    cv2.circle(img, (265, 310), 125, (232, 222, 224), 4)
    cv2.circle(img, (265, 310), 95, (234, 226, 228), 2)

    rows = [
        ("PRINCIPLES OF", "PROGRAMMING", 38, 13, 51),
        ("COMMUNICATIVE", "ENGLISH", 44, 28, 72),
        ("INDIAN", "CONSTITUTION", 48, 15, 63),
        ("SCIENTIFIC", "HEALTH", 28, 36, 64),
        ("CIVIL ENGG", "BASICS", 35, 18, 53),
        ("RENEWABLE", "ENERGY", 35, 23, 58),
    ]
    toks = []
    for r_idx, (sub1, sub2, m1, m2, tot) in enumerate(rows):
        y = 190 + r_idx * 45
        cv2.line(img, (30, y + 12), (470, y + 12), (185, 185, 185), 1)
        cv2.putText(img, f"BENG10{r_idx}", (40, y), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (25, 25, 25), 1)
        cv2.putText(img, sub1, (105, y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (25, 25, 25), 1)
        cv2.putText(img, sub2, (105, y + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (25, 25, 25), 1)
        cv2.putText(img, str(m1), (210, y), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (30, 30, 30), 1)
        cv2.putText(img, str(m2), (275, y), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (30, 30, 30), 1)
        cv2.putText(img, str(tot), (335, y), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (30, 30, 30), 1)
        cv2.putText(img, "2025-03-13", (395, y), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (30, 30, 30), 1)
        toks.extend(
            [
                OCRToken(page=1, text=str(m1), confidence=0.98, bbox=(208, y - 14, 232, y + 4)),
                OCRToken(page=1, text=str(m2), confidence=0.98, bbox=(273, y - 14, 297, y + 4)),
                OCRToken(page=1, text=str(tot), confidence=0.98, bbox=(333, y - 14, 357, y + 4)),
            ]
        )

    pg = LoadedPage(page_number=1, image_rgb=img, width=500, height=600)
    doc = LoadedDocument(
        validation=ValidationResult("orig_marksheet.png", "png", "image/png", 4096),
        raw_bytes=b"png",
        is_pdf=False,
        pages=[pg],
    )
    rep = detect_tampering(doc, toks)
    assert rep.indicators == []
    assert rep.metadata_summary.get("source_classification") == "Screenshot / Re-compressed Image"


def test_vtu_pass_fail_rules_dates_and_screenshot_risk_calibration():
    from core.consistency_checker import ConsistencyCheckResult
    from core.ocr_extractor import OCRToken
    from core.risk_scorer import compute_risk_score
    from core.tampering_detector import TamperingIndicator

    # 1. Valid VTU rows: External=13 -> F (even when Total=51), uniform dates, valid USN
    rows_valid = [
        ("BMATS101 MATHEMATICS 41 35 76 P 2025-03-13", 190),
        ("BPHYS102 PHYSICS 37 28 65 P 2025-03-13", 230),
        ("BPOPS103 PROGRAMMING 38 13 51 F 2025-03-13", 270),
        ("BICOK107 CONSTITUTION 48 15 63 F 2025-03-13", 310),
    ]
    toks_valid = []
    txt_lines = ["VTU PROVISIONAL RESULTS", "University Seat Number : 2AG24AD007"]
    for line, y in rows_valid:
        txt_lines.append(line)
        for i_w, w in enumerate(line.split()):
            toks_valid.append(OCRToken(page=1, text=w, confidence=0.98, bbox=(30 + i_w * 55, y, 75 + i_w * 55, y + 14)))

    ctx_ok = _make_dummy_ctx("\n".join(txt_lines), "Marksheet / Academic Transcript")
    ctx_ok.fields.ocr_tokens = toks_valid
    det = detector_registry.get("Marksheet / Academic Transcript")
    res_ok = det.validate(ctx_ok)
    assert any(c.check_name == "Result Grade vs Minimum Marks Consistency" and c.status == "pass" for c in res_ok.checks)
    assert any(c.check_name == "Row Announced Date Uniformity" and c.status == "pass" for c in res_ok.checks)

    # Noisy pixel-only ELA on verified screenshot must be downgraded cleanly to Low Risk
    noisy_ela = [
        TamperingIndicator(
            id="IND-01",
            page=1,
            category="Compression Anomaly (ELA)",
            title="Edited / Re-compressed Region (ELA)",
            description="ELA spike on screenshot",
            severity="High",
            evidence_strength=0.85,
            points=18,
            bbox=(100, 100, 180, 150),
        ),
        TamperingIndicator(
            id="IND-02",
            page=1,
            category="Noise Floor Anomaly",
            title="Local Sensor/Compression Noise Discrepancy",
            description="Noise variance",
            severity="Medium",
            evidence_strength=0.72,
            points=11,
            bbox=(120, 200, 184, 264),
        ),
    ]
    risk_clean_ss = compute_risk_score(noisy_ela, res_ok.checks, source_classification="Screenshot / Re-compressed Image")
    assert risk_clean_ss.level == "Low Risk"
    assert risk_clean_ss.score <= 16

    # 2. Forged VTU row: External=13 marked P while sibling External=15 is F -> FAIL!
    rows_forged = [
        ("BMATS101 MATHEMATICS 41 35 76 P 2025-03-13", 190),
        ("BPHYS102 PHYSICS 37 28 65 P 2025-03-13", 230),
        ("BPOPS103 PROGRAMMING 38 13 51 P 2025-03-13", 270),
        ("BICOK107 CONSTITUTION 48 15 63 F 2025-03-13", 310),
    ]
    toks_bad = []
    txt_bad = ["VTU PROVISIONAL RESULTS", "University Seat Number : 2AG24AD007"]
    for line, y in rows_forged:
        txt_bad.append(line)
        for i_w, w in enumerate(line.split()):
            toks_bad.append(OCRToken(page=1, text=w, confidence=0.98, bbox=(30 + i_w * 55, y, 75 + i_w * 55, y + 14)))
    ctx_bad = _make_dummy_ctx("\n".join(txt_bad), "Marksheet / Academic Transcript")
    ctx_bad.fields.ocr_tokens = toks_bad
    res_bad = det.validate(ctx_bad)
    assert any(c.check_name == "Result Grade vs Minimum Marks Consistency" and c.status == "fail" for c in res_bad.checks)
    # Failed rule prevents downgrade -> stays Medium/High Risk
    risk_forged = compute_risk_score(noisy_ela, res_bad.checks, source_classification="Screenshot / Re-compressed Image")
    assert risk_forged.score >= 31


def test_universal_checks_unknown_doc_chronology_and_multi_signal_corroboration():
    from core.consistency_checker import run_universal_content_checks
    from core.ocr_extractor import ExtractedFields
    from core.risk_scorer import compute_risk_score
    from core.tampering_detector import TamperingIndicator, _corroborate_multi_signal_regions
    from core.visualizer import render_annotated_pages

    # 1. Unknown document (e.g. generic letter/contract/medical note) falls back cleanly
    generic_text = "To Whom It May Concern\nProject Confirmation Letter\nDate of Issue: 2025-05-01"
    clf_gen = detector_registry.classify(generic_text, _make_dummy_ctx(generic_text, "Auto-detect").doc)
    assert clf_gen.predicted_type == "General / Unknown Document"
    assert clf_gen.is_unsure is True

    # 2. Date chronology mismatch (DOB after Issue Date) + arithmetic mismatch caught universally
    bad_fields = ExtractedFields(
        raw_text="Medical Certificate\nBirth Date: 2024-06-15\nIssue Date: 2022-01-10\nFee breakdown: 500 + 200 = 900"
    )
    univ_bad = run_universal_content_checks(bad_fields, None, [])
    assert any(c.check_name == "Universal Date & Chronology Check" and c.status == "fail" for c in univ_bad)
    assert any(c.check_name == "Universal Arithmetic Consistency" and c.status == "fail" for c in univ_bad)

    # 3. Single weak ELA indicator => Low, no box drawn; overlapping 2nd signal => High!
    pg = LoadedPage(page_number=1, image_rgb=np.full((300, 300, 3), 255, dtype=np.uint8), width=300, height=300)
    doc = LoadedDocument(ValidationResult("a.png", "png", "image/png", 1024), b"png", False, [pg])
    lone_ela = [
        TamperingIndicator("IND-01", 1, "Compression Anomaly (ELA)", "ELA", "Weak ELA", "High", 0.8, 18, (50, 50, 120, 120))
    ]
    _corroborate_multi_signal_regions(lone_ela)
    assert lone_ela[0].severity == "Low" and lone_ela[0].points == 6
    # Canvas should remain untouched white (no red/yellow box drawn for single weak signal)
    rendered = render_annotated_pages(doc, lone_ela)[1]
    assert int(np.min(rendered)) == 255

    two_signals = [
        TamperingIndicator("IND-01", 1, "Compression Anomaly (ELA)", "ELA", "ELA", "Medium", 0.7, 10, (50, 50, 120, 120)),
        TamperingIndicator("IND-02", 1, "Numeric Field Forensics", "Edited", "Ink/whiteout", "High", 0.85, 20, (60, 60, 100, 90)),
    ]
    _corroborate_multi_signal_regions(two_signals)
    assert two_signals[0].severity == "High" and two_signals[0].points >= 22

    # 4. Insufficient evidence => Cannot Determine
    cant_det = compute_risk_score([], [], insufficient_evidence=True)
    assert cant_det.verdict == "Cannot Determine" and cant_det.confidence <= 30


def test_duplicate_and_pdf_subset_tamper_detection(monkeypatch):
    import io
    from PIL import Image, ImageDraw
    import core.pipeline as pipe
    from core.ocr_extractor import ExtractedFields
    from core.tampering_detector import detect_visual_tampering

    # 1. PDF modified with a second font-subset prefix (AAAAAA+Times vs ZZZZZZ+Times) + ModDate + %%EOF >= 2 -> >= 31
    pg_sub = LoadedPage(
        page_number=1,
        image_rgb=np.full((700, 550, 3), 255, dtype=np.uint8),
        width=550,
        height=700,
        embedded_text="Marksheet Internal 94",
        text_spans=[
            {"text": "BYOK459", "font": "AAAAAA+Times", "size": 10.5, "color": 0x111111, "bbox": (40, 300, 100, 314)},
            {"text": "YOGA", "font": "AAAAAA+Times", "size": 10.5, "color": 0x111111, "bbox": (120, 300, 170, 314)},
            {"text": "94", "font": "ZZZZZZ+Times", "size": 10.5, "color": 0x111111, "bbox": (298, 298, 316, 315)},
            {"text": "0", "font": "AAAAAA+Times", "size": 10.5, "color": 0x111111, "bbox": (360, 300, 372, 314)},
        ],
    )
    doc_sub = LoadedDocument(
        validation=ValidationResult("vishwa_duplicate.pdf", "pdf", "application/pdf", 2048),
        raw_bytes=b"%PDF-1.7",
        is_pdf=True,
        pages=[pg_sub],
        pdf_metadata={"creationDate": "D:20260723", "modDate": "D:20261207", "eof_marker_count": 2},
    )
    rep_sub = detect_visual_tampering(doc_sub)
    from core.risk_scorer import compute_risk_score

    risk_sub = compute_risk_score(rep_sub.indicators, [])
    assert risk_sub.score >= 31
    assert any(ind.bbox == (298, 298, 316, 315) for ind in rep_sub.indicators)

    # 2. Uploading original image then modified near-duplicate triggers Near-Duplicate Altered Document Replay (>= 44 pts)
    pipe._RECENT_HASH_HISTORY.clear()
    monkeypatch.setattr(
        pipe,
        "run_ocr_extraction",
        lambda doc, force_ocr=False: ExtractedFields(raw_text="VTU PROVISIONAL RESULTS\nUSN: 2AG24AD060"),
    )
    img1 = Image.new("RGB", (400, 300), "white")
    d1 = ImageDraw.Draw(img1)
    d1.rectangle((20, 20, 380, 280), outline="black", width=2)
    for ry in range(50, 260, 35):
        d1.line((20, ry, 380, ry), fill="gray", width=1)
        d1.text((40, ry + 8), f"SUBJECT {ry}   20   26   46   P", fill="black")
    b1 = io.BytesIO()
    img1.save(b1, format="PNG")

    out1 = pipe.analyze_document(
        "vishwa_original.png",
        b1.getvalue(),
        "Marksheet / Academic Transcript",
        persist_to_firebase=False,
        owner_uid="dup-test-user",
        skip_pdf=True,
    )

    # Create a near-duplicate altered image (1 mark overwritten in one cell, same overall layout)
    img2 = img1.copy()
    d2 = ImageDraw.Draw(img2)
    d2.rectangle((185, 196, 212, 212), fill="white")
    d2.text((186, 198), "94", fill="black")
    b2 = io.BytesIO()
    img2.save(b2, format="PNG")

    out2 = pipe.analyze_document(
        "vishwa_duplicate.png",
        b2.getvalue(),
        "Marksheet / Academic Transcript",
        persist_to_firebase=False,
        owner_uid="dup-test-user",
        skip_pdf=True,
    )
    assert out1.sha256_hash != out2.sha256_hash
    assert any(c.check_name == "Near-Duplicate Altered Document Replay" and c.status == "fail" for c in out2.consistency_checks)
    assert out2.risk.score >= 31


def test_vtu_pdf_with_embedded_watermark_and_edited_overlay_accuracy():
    import io
    import pymupdf as fitz
    from PIL import Image, ImageDraw
    import core.pipeline as pipe

    pipe._RECENT_HASH_HISTORY.clear()
    pipe._EXTRACTION_CACHE.clear()

    # Build a realistic VTU Provisional Results PDF with an embedded circular pink raster watermark behind the table
    wm_img = Image.new("RGBA", (320, 320), (255, 255, 255, 0))
    wm_draw = ImageDraw.Draw(wm_img)
    wm_draw.ellipse((15, 15, 305, 305), outline=(225, 175, 185, 130), width=10)
    wm_draw.ellipse((45, 45, 275, 275), outline=(225, 175, 185, 110), width=4)
    wm_buf = io.BytesIO()
    wm_img.save(wm_buf, format="PNG")
    wm_bytes = wm_buf.getvalue()

    doc = fitz.open()
    pg = doc.new_page(width=595, height=842)
    # Place watermark over 30% of page behind text spans (mimicking VTU PDF portal export)
    pg.insert_image(fitz.Rect(175, 175, 540, 595), stream=wm_bytes, overlay=False)
    pg.insert_text((80, 70), "VISVESVARAYA TECHNOLOGICAL UNIVERSITY, BELAGAVI", fontsize=14, fontname="helv")
    pg.insert_text((90, 95), "VTU PROVISIONAL RESULTS OF UG / PG EXAMINATION", fontsize=11, fontname="helv")
    pg.insert_text((60, 195), "University Seat Number", fontsize=10, fontname="helv")
    pg.insert_text((310, 195), ": 2AG24AD007", fontsize=10, fontname="helv")
    pg.insert_text((60, 215), "Student Name", fontsize=10, fontname="helv")
    pg.insert_text((310, 215), ": ARPIT ANIL PATIL", fontsize=10, fontname="helv")
    pg.insert_text((250, 250), "Semester : 1", fontsize=10, fontname="helv")

    vtu_rows = [
        ("BMATS101", "MATHEMATICS FOR CSE", "41", "35", "76", "P", "2025-03-13"),
        ("BPHYS102", "PHYSICS FOR CSE", "37", "28", "65", "P", "2025-03-13"),
        ("BPOPS103", "PROGRAMMING USING C", "38", "13", "51", "F", "2025-03-13"),
        ("BENGK106", "COMMUNICATIVE ENGLISH", "44", "28", "72", "P", "2025-03-13"),
        ("BICOK107", "INDIAN CONSTITUTION", "48", "15", "63", "F", "2025-03-13"),
        ("BSFHK158", "SCIENTIFIC HEALTH", "28", "36", "64", "P", "2025-03-13"),
    ]
    for idx, (code, name, im, ex, tot, res, dt) in enumerate(vtu_rows):
        y = 300 + idx * 45
        pg.insert_text((45, y), code, fontsize=9.5, fontname="helv")
        pg.insert_text((115, y), name, fontsize=9.5, fontname="helv")
        pg.insert_text((260, y), im, fontsize=9.5, fontname="helv")
        pg.insert_text((320, y), ex, fontsize=9.5, fontname="helv")
        pg.insert_text((380, y), tot, fontsize=9.5, fontname="helv")
        pg.insert_text((430, y), res, fontsize=9.5, fontname="helv")
        pg.insert_text((475, y), dt, fontsize=9.5, fontname="helv")

    clean_pdf_bytes = doc.tobytes()
    doc.close()

    clean_out = pipe.analyze_document(
        "vtu_clean_result.pdf",
        clean_pdf_bytes,
        "Auto-detect",
        persist_to_firebase=False,
        owner_uid="vtu-test-user",
        skip_pdf=True,
    )
    assert clean_out.document_type == "Marksheet / Academic Transcript"
    assert clean_out.risk.level == "Low Risk"
    assert clean_out.risk.score <= 15
    assert [i for i in clean_out.tampering.indicators if i.bbox is not None] == []

    # Now simulate a real small opaque cover-up patch pasted over one mark ('51' -> '78')
    doc_tamp = fitz.open(stream=clean_pdf_bytes, filetype="pdf")
    pt = doc_tamp.load_page(0)
    patch_img = Image.new("RGB", (60, 24), (255, 255, 255))
    ImageDraw.Draw(patch_img).text((6, 4), "78", fill=(0, 0, 0))
    pb = io.BytesIO()
    patch_img.save(pb, format="PNG")
    pt.insert_image(fitz.Rect(374, 378, 412, 396), stream=pb.getvalue(), overlay=True)
    tamp_pdf_bytes = doc_tamp.tobytes()
    doc_tamp.close()

    tamp_out = pipe.analyze_document(
        "vtu_tampered_result.pdf",
        tamp_pdf_bytes,
        "Marksheet / Academic Transcript",
        persist_to_firebase=False,
        owner_uid="vtu-test-user",
        skip_pdf=True,
    )
    assert tamp_out.risk.score >= 31
    assert any(i.category == "PDF Raster Overlay" and i.bbox is not None for i in tamp_out.tampering.indicators)

    # Also verify a re-compressed VTU screenshot PNG whose pink watermark seal crosses '65' & '72'
    ss = Image.new("RGB", (520, 660), (255, 255, 255))
    sd = ImageDraw.Draw(ss)
    sd.ellipse((150, 195, 455, 495), outline=(228, 185, 192), width=12)
    sd.ellipse((190, 235, 415, 455), outline=(232, 195, 200), width=5)
    sd.text((80, 40), "VISVESVARAYA TECHNOLOGICAL UNIVERSITY", fill=(20, 20, 20))
    sd.text((60, 140), "University Seat Number : 2AG24AD007", fill=(20, 20, 20))
    for idx, (code, im, ex, tot, res, dt) in enumerate(
        [
            ("BMATS101", "41", "35", "76", "P", "2025-03-13"),
            ("BPHYS102", "37", "28", "65", "P", "2025-03-13"),
            ("BPOPS103", "38", "13", "51", "F", "2025-03-13"),
            ("BENGK106", "44", "28", "72", "P", "2025-03-13"),
            ("BICOK107", "48", "15", "63", "F", "2025-03-13"),
            ("BSFHK158", "28", "36", "64", "P", "2025-03-13"),
        ]
    ):
        ry = 205 + idx * 52
        sd.line((30, ry + 26, 490, ry + 26), fill=(185, 185, 185), width=1)
        sd.text((40, ry), f"{code}   {im}   {ex}   {tot}   {res}   {dt}", fill=(25, 25, 25))
    jpg_buf = io.BytesIO()
    ss.save(jpg_buf, format="JPEG", quality=82)
    png_buf = io.BytesIO()
    Image.open(io.BytesIO(jpg_buf.getvalue())).save(png_buf, format="PNG")
    ss_out = pipe.analyze_document(
        "vtu_clean_screenshot.png",
        png_buf.getvalue(),
        "Marksheet / Academic Transcript",
        persist_to_firebase=False,
        owner_uid="vtu-ss-user",
        skip_pdf=True,
    )
    assert ss_out.risk.level == "Low Risk"
    assert ss_out.risk.score <= 20
    assert [i for i in ss_out.tampering.indicators if i.bbox is not None and i.severity in ("High", "Medium")] == []


def test_security_password_policy_bcrypt_token_pair_ownership_and_audit(monkeypatch):
    from types import SimpleNamespace
    from core.firebase_service import FirebaseService
    from core.risk_scorer import RISK_WEIGHT_TABLE, compute_risk_score
    from services import auth, firestore as fs_svc

    # 1. Password policy (min 10 chars, mixed case, digit/symbol, reject common passwords)
    assert auth.validate_password_strength("Short1!")[0] is False
    assert auth.validate_password_strength("alllowercase12")[0] is False
    assert auth.validate_password_strength("NoDigitsOrSymsHere")[0] is False
    assert auth.validate_password_strength("Password123")[0] is False
    assert auth.validate_password_strength("DocLocker#2026Valid")[0] is True

    # 2. Bcrypt hash + verification + PBKDF2 legacy backward compatibility
    salt_b, digest_b = auth._hash_password_bcrypt("StrongPass!2026")
    assert digest_b.startswith(("$2a$", "$2b$", "$2y$"))
    assert auth._verify_password_stored("StrongPass!2026", salt_b, digest_b) is True
    assert auth._verify_password_stored("WrongPass!2026", salt_b, digest_b) is False
    salt_p, digest_p = auth._hash_password_pbkdf2("LegacyPass!2026")
    assert auth._verify_password_stored("LegacyPass!2026", salt_p, digest_p) is True

    # 3. Access + Refresh token pair, refresh exchange, and revocation on logout
    monkeypatch.setenv("SESSION_SECRET", "unit-test-secret-key-2026")
    u = {"uid": "user-alpha", "email": "alpha@example.com", "display_name": "Alpha", "provider": "firestore_pbkdf2"}
    pair = auth.issue_token_pair(u)
    assert pair and pair["access_token"] and pair["refresh_token"]
    assert auth.verify_session_token(pair["access_token"], expected_type="access")["uid"] == "user-alpha"
    assert auth.verify_session_token(pair["access_token"], expected_type="refresh") is None
    refreshed = auth.refresh_access_token(pair["refresh_token"])
    assert refreshed and refreshed["user"]["uid"] == "user-alpha"
    auth.revoke_token(pair["refresh_token"])
    assert auth.verify_session_token(pair["refresh_token"], expected_type="refresh") is None

    # 4. Per-user ownership enforcement on fetch_analysis_detail
    fake_svc = FirebaseService.__new__(FirebaseService)
    fake_svc.status = SimpleNamespace(connected=True)
    fake_svc._db = SimpleNamespace(
        collection=lambda _c: SimpleNamespace(
            document=lambda _id: SimpleNamespace(
                get=lambda: SimpleNamespace(
                    exists=True,
                    to_dict=lambda: {"document_id": "KVC-1", "owner_uid": "user-alpha", "risk_score": 12},
                )
            )
        )
    )
    assert fake_svc.fetch_analysis_detail("KVC-1", owner_uid="user-alpha")["risk_score"] == 12
    assert fake_svc.fetch_analysis_detail("KVC-1", owner_uid="user-beta") is None

    # 5. Scoped audit log recording & deterministic risk table reproducibility
    fs_svc._MEM_AUDIT_LOG.clear()
    fs_svc.log_audit_event(None, "KVC-1", "scan_completed", "Alpha", {"account_number": "123456789012"}, owner_uid="user-alpha")
    evs_a = fs_svc.fetch_recent_audit_events(None, owner_uid="user-alpha")
    evs_b = fs_svc.fetch_recent_audit_events(None, owner_uid="user-beta")
    assert len(evs_a) == 1 and evs_a[0]["details"]["account_number"] == "********9012"
    assert evs_b == []
    assert len(RISK_WEIGHT_TABLE) >= 5
    r1 = compute_risk_score([], [])
    r2 = compute_risk_score([], [])
    assert r1.score == r2.score and r1.verdict == r2.verdict


def test_synthetic_marksheet_duplicate_and_general_doc_verification():
    import core.pipeline as pipe
    from core.sample_generator import generate_synthetic_marksheet_png

    pipe._RECENT_HASH_HISTORY.clear()
    pipe._EXTRACTION_CACHE.clear()

    # 1. Clean synthetic marksheet with seal should verify as Low Risk
    fn_c, raw_c = generate_synthetic_marksheet_png(tampered=False)
    out_c = pipe.analyze_document(
        fn_c,
        raw_c,
        "Marksheet / Academic Transcript",
        persist_to_firebase=False,
        owner_uid="ms-suite-user",
        skip_pdf=True,
    )
    assert out_c.risk.level == "Low Risk"
    assert out_c.risk.score <= 25

    # 2. Tampered synthetic marksheet (white-background pasted scores) must be caught (>= 31)
    fn_t, raw_t = generate_synthetic_marksheet_png(tampered=True)
    out_t = pipe.analyze_document(
        fn_t,
        raw_t,
        "Marksheet / Academic Transcript",
        persist_to_firebase=False,
        owner_uid="ms-suite-user",
        skip_pdf=True,
    )
    assert out_t.risk.score >= 31

    # 3. Uploading an exact duplicate copy of clean marksheet (even under new upload) must trigger Duplicate Replay Alert (>= 31)
    out_dup = pipe.analyze_document(
        "copy_of_" + fn_c,
        raw_c,
        "Marksheet / Academic Transcript",
        persist_to_firebase=False,
        owner_uid="ms-suite-user",
        skip_pdf=True,
    )
    assert out_dup.risk.score >= 31
    assert any("Duplicate" in c.check_name and c.status == "fail" for c in out_dup.consistency_checks)

    # 4. Explicit rescan/override skips duplicate penalty
    out_rescan = pipe.analyze_document(
        fn_c,
        raw_c,
        "Marksheet / Academic Transcript",
        persist_to_firebase=False,
        owner_uid="ms-suite-user",
        skip_pdf=True,
        is_rescan=True,
    )
    assert out_rescan.risk.level == "Low Risk"

    # 5. Certificate / General Document type runs universal checks cleanly without crashing
    out_gen = pipe.analyze_document(
        "general_cert.png",
        raw_c,
        "Certificate / General Document",
        persist_to_firebase=False,
        owner_uid="gen-user",
        skip_pdf=True,
    )
    assert out_gen.document_type == "Certificate / General Document"


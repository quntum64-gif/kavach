"""Automated pytest suite for KAVACH defensive document forensics."""

from __future__ import annotations

import pytest

from core.consistency_checker import validate_gstin_checksum
from core.document_loader import DocumentLoadError, load_document
from core.pipeline import analyze_document
from core.sample_generator import (
    generate_synthetic_invoice_png,
    generate_synthetic_tampered_pdf,
)
from core.security import mask_account_number, redact_sensitive_text, validate_upload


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

"""Internal document consistency checks (arithmetic, GSTIN checksum, dates, duplicates)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional, Tuple

from core.config import VALID_GST_RATES, VALID_GST_STATE_CODES
from core.ocr_extractor import ExtractedFields

GSTIN_CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


@dataclass
class ConsistencyCheckResult:
    check_name: str
    status: str  # "PASS", "FAIL", "WARN", "SKIPPED"
    scope: str
    severity: str  # "None", "Low", "Medium", "High"
    details: str
    points: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Serialize consistency check result to a JSON-safe dictionary."""
        return {
            "check_name": self.check_name,
            "status": self.status,
            "scope": self.scope,
            "severity": self.severity,
            "details": self.details,
            "points": self.points,
        }


def validate_gstin_checksum(gstin: str) -> tuple[bool, str]:
    """Validate 15-character Indian GSTIN format, state code, and mod-36 check digit locally."""
    if not gstin:
        return False, "GSTIN is missing."
    code = gstin.strip().upper()
    if len(code) != 15:
        return False, f"GSTIN length is {len(code)} (expected 15 characters)."
    if code[:2] not in VALID_GST_STATE_CODES:
        return False, f"Invalid Indian GST state code '{code[:2]}'."
    if not (code[2:7].isalpha() and code[7:11].isdigit() and code[11].isalpha()):
        return False, "Embedded PAN structure (positions 3-12) does not match AAAAA9999A format."
    if code[13] != "Z":
        return False, f"14th character must be 'Z' (found '{code[13]}')."
    if any(ch not in GSTIN_CHARSET for ch in code):
        return False, "GSTIN contains invalid non-alphanumeric characters."

    # Mod-36 checksum verification
    total = 0
    for idx, ch in enumerate(code[:14]):
        val = GSTIN_CHARSET.index(ch)
        factor = 1 if idx % 2 == 0 else 2
        prod = val * factor
        quotient, remainder = divmod(prod, 36)
        total += quotient + remainder

    check_val = (36 - (total % 36)) % 36
    expected_char = GSTIN_CHARSET[check_val]
    if code[14] != expected_char:
        return False, f"GSTIN mod-36 check digit mismatch (expected '{expected_char}', found '{code[14]}')."

    return True, "Valid 15-character GSTIN format, state code, and mod-36 check digit (local syntax check)."


def _parse_date_flexible(date_str: str) -> Optional[datetime]:
    formats = [
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%d.%m.%Y",
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d-%m-%y",
        "%d/%m/%y",
        "%d %b %Y",
        "%d %B %Y",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(date_str.strip(), fmt)
        except ValueError:
            continue
    return None


def run_consistency_checks(
    fields: ExtractedFields,
    document_type: str,
    duplicate_records: Optional[List[dict]] = None,
) -> List[ConsistencyCheckResult]:
    """Run arithmetic, format, plausibility, and duplicate checks on extracted fields."""
    results: List[ConsistencyCheckResult] = []

    # 1. Line Items vs Subtotal
    if fields.line_items and fields.subtotal is not None:
        item_sum = round(sum(li.amount for li in fields.line_items), 2)
        diff = abs(item_sum - fields.subtotal)
        if diff <= 1.0:
            results.append(
                ConsistencyCheckResult(
                    check_name="Line Items vs. Subtotal",
                    status="PASS",
                    scope="Internal Arithmetic",
                    severity="None",
                    details=f"Sum of {len(fields.line_items)} line items (INR {item_sum:,.2f}) matches Subtotal (INR {fields.subtotal:,.2f}).",
                    points=0,
                )
            )
        else:
            results.append(
                ConsistencyCheckResult(
                    check_name="Line Items vs. Subtotal",
                    status="FAIL",
                    scope="Internal Arithmetic",
                    severity="High",
                    details=f"Sum of line items (INR {item_sum:,.2f}) differs from stated Subtotal (INR {fields.subtotal:,.2f}) by INR {diff:,.2f}.",
                    points=18,
                )
            )
    else:
        results.append(
            ConsistencyCheckResult(
                check_name="Line Items vs. Subtotal",
                status="SKIPPED",
                scope="Internal Arithmetic",
                severity="None",
                details="Insufficient structured line items or subtotal extracted to compare.",
                points=0,
            )
        )

    # 2. Tax Components vs Total Tax & GST Slab Plausibility
    comp_parts = [x for x in (fields.cgst, fields.sgst, fields.igst) if x is not None]
    if comp_parts and fields.total_tax is not None:
        comp_sum = round(sum(comp_parts), 2)
        diff = abs(comp_sum - fields.total_tax)
        if diff <= 1.0:
            results.append(
                ConsistencyCheckResult(
                    check_name="GST Component Sum",
                    status="PASS",
                    scope="Internal Arithmetic",
                    severity="None",
                    details=f"CGST/SGST/IGST sum (INR {comp_sum:,.2f}) matches Total Tax (INR {fields.total_tax:,.2f}).",
                    points=0,
                )
            )
        else:
            results.append(
                ConsistencyCheckResult(
                    check_name="GST Component Sum",
                    status="FAIL",
                    scope="Internal Arithmetic",
                    severity="High",
                    details=f"Tax components sum to INR {comp_sum:,.2f}, conflicting with Total Tax INR {fields.total_tax:,.2f}.",
                    points=15,
                )
            )

    if fields.subtotal and fields.subtotal > 0 and fields.total_tax is not None:
        implied_rate = round((fields.total_tax / fields.subtotal) * 100.0, 2)
        nearest_slab = min(VALID_GST_RATES, key=lambda r: abs(r - implied_rate))
        if abs(implied_rate - nearest_slab) <= 0.35:
            results.append(
                ConsistencyCheckResult(
                    check_name="GST Slab Plausibility",
                    status="PASS",
                    scope="Tax Rate Heuristic",
                    severity="None",
                    details=f"Effective tax rate ({implied_rate:.2f}%) aligns with standard {nearest_slab:g}% GST slab.",
                    points=0,
                )
            )
        else:
            results.append(
                ConsistencyCheckResult(
                    check_name="GST Slab Plausibility",
                    status="WARN",
                    scope="Tax Rate Heuristic",
                    severity="Medium",
                    details=f"Effective tax rate ({implied_rate:.2f}%) does not match standard GST slabs (0%, 5%, 12%, 18%, 28%).",
                    points=10,
                )
            )

    # 3. Subtotal + Total Tax = Grand Total
    if fields.subtotal is not None and fields.total_tax is not None and fields.grand_total is not None:
        expected_gt = round(fields.subtotal + fields.total_tax, 2)
        diff = abs(expected_gt - fields.grand_total)
        if diff <= 1.0:
            results.append(
                ConsistencyCheckResult(
                    check_name="Subtotal + Tax = Grand Total",
                    status="PASS",
                    scope="Internal Arithmetic",
                    severity="None",
                    details=f"INR {fields.subtotal:,.2f} + INR {fields.total_tax:,.2f} = INR {expected_gt:,.2f} (matches Grand Total).",
                    points=0,
                )
            )
        else:
            results.append(
                ConsistencyCheckResult(
                    check_name="Subtotal + Tax = Grand Total",
                    status="FAIL",
                    scope="Internal Arithmetic",
                    severity="High",
                    details=f"Arithmetic mismatch: Subtotal (INR {fields.subtotal:,.2f}) + Tax (INR {fields.total_tax:,.2f}) = INR {expected_gt:,.2f}, but Grand Total states INR {fields.grand_total:,.2f}.",
                    points=22,
                )
            )
    else:
        results.append(
            ConsistencyCheckResult(
                check_name="Subtotal + Tax = Grand Total",
                status="SKIPPED",
                scope="Internal Arithmetic",
                severity="None",
                details="One or more of Subtotal, Total Tax, or Grand Total was not detected.",
                points=0,
            )
        )

    # 4. GSTIN Syntax & Checksum Validation
    if fields.gstin:
        valid, msg = validate_gstin_checksum(fields.gstin)
        if valid:
            results.append(
                ConsistencyCheckResult(
                    check_name="GSTIN Format & Checksum",
                    status="PASS",
                    scope="Local Syntax Check",
                    severity="None",
                    details=f"{fields.gstin}: {msg}",
                    points=0,
                )
            )
        else:
            results.append(
                ConsistencyCheckResult(
                    check_name="GSTIN Format & Checksum",
                    status="FAIL",
                    scope="Local Syntax Check",
                    severity="High",
                    details=f"{fields.gstin}: {msg}",
                    points=18,
                )
            )
    elif "GST" in document_type.upper() or "INVOICE" in document_type.upper():
        results.append(
            ConsistencyCheckResult(
                check_name="GSTIN Format & Checksum",
                status="WARN",
                scope="Completeness Check",
                severity="Low",
                details="No 15-character GSTIN detected on document.",
                points=6,
            )
        )

    # 5. Date Plausibility
    if fields.invoice_date:
        dt = _parse_date_flexible(fields.invoice_date)
        if dt is None:
            results.append(
                ConsistencyCheckResult(
                    check_name="Document Date Plausibility",
                    status="WARN",
                    scope="Format Check",
                    severity="Low",
                    details=f"Could not parse extracted date '{fields.invoice_date}' into a standard calendar date.",
                    points=5,
                )
            )
        else:
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            if dt.year < 2000 or (dt - now).days > 2:
                results.append(
                    ConsistencyCheckResult(
                        check_name="Document Date Plausibility",
                        status="FAIL",
                        scope="Plausibility Check",
                        severity="Medium",
                        details=f"Extracted date '{fields.invoice_date}' is implausible (far past or future-dated).",
                        points=12,
                    )
                )
            else:
                results.append(
                    ConsistencyCheckResult(
                        check_name="Document Date Plausibility",
                        status="PASS",
                        scope="Plausibility Check",
                        severity="None",
                        details=f"Extracted date '{fields.invoice_date}' is calendar-valid and plausible.",
                        points=0,
                    )
                )

    # 6. Duplicate Invoice Number Check (if Firestore history provided)
    if fields.invoice_number and duplicate_records:
        results.append(
            ConsistencyCheckResult(
                check_name="Historical Duplicate Invoice Check",
                status="WARN",
                scope="Firestore History",
                severity="Medium",
                details=f"Invoice/Document number '{fields.invoice_number}' was previously analyzed ({len(duplicate_records)} prior record(s)).",
                points=12,
            )
        )
    elif fields.invoice_number:
        results.append(
            ConsistencyCheckResult(
                check_name="Historical Duplicate Invoice Check",
                status="PASS",
                scope="History Check",
                severity="None",
                details=f"No duplicate records found for '{fields.invoice_number}'.",
                points=0,
            )
        )

    return results


def run_universal_content_checks(
    fields: Any,
    doc: Any,
    existing_checks: List[ConsistencyCheckResult],
) -> List[ConsistencyCheckResult]:
    """Layer 2 universal checks across any document type: arithmetic, date chronology, repeated IDs, QR match."""
    extra: List[ConsistencyCheckResult] = []
    raw_text = (getattr(fields, "raw_text", None) or "").strip()
    existing_names = {c.check_name for c in existing_checks}

    # 1. Universal line/parts arithmetic ("Subtotal + Tax = Total" or "A + B = C") when no domain arithmetic ran
    has_arith = any(
        any(k in (c.check_name + " " + c.scope) for k in ("Arithmetic", "Balance", "Line-Item", "Tax", "Salary"))
        for c in existing_checks
    )
    if not has_arith and raw_text:
        eq_pass = 0
        eq_fails: List[str] = []
        for line in raw_text.splitlines():
            m_eq = re.search(
                r"\b(\d+(?:\.\d{1,2})?)\s*\+\s*(\d+(?:\.\d{1,2})?)\s*=\s*(\d+(?:\.\d{1,2})?)\b",
                line,
            )
            if m_eq:
                a, b, c_val = float(m_eq.group(1)), float(m_eq.group(2)), float(m_eq.group(3))
                if abs((a + b) - c_val) <= 0.5:
                    eq_pass += 1
                else:
                    eq_fails.append(f"{a:g}+{b:g}!={c_val:g}")
        if eq_fails:
            extra.append(
                ConsistencyCheckResult(
                    check_name="Universal Arithmetic Consistency",
                    status="fail",
                    scope="Universal Content",
                    severity="High",
                    details=f"Parts do not add up to total ({', '.join(eq_fails[:3])}).",
                    points=45,
                )
            )
        elif eq_pass > 0:
            extra.append(
                ConsistencyCheckResult(
                    check_name="Universal Arithmetic Consistency",
                    status="pass",
                    scope="Universal Content",
                    severity="Low",
                    details=f"Verified {eq_pass} additive numeric equation(s) in document text ✓.",
                    points=0,
                )
            )

    # 2. Universal Date Validity & Chronological Ordering (e.g. DOB < Issue <= Expiry, non-future issue dates)
    if "Universal Date & Chronology Check" not in existing_names and raw_text:
        date_hits = re.findall(r"\b(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b", raw_text)
        parsed_dates: List[Tuple[str, datetime]] = []
        for raw_d in date_hits[:12]:
            dt_d = _parse_date_flexible(raw_d)
            if dt_d is not None:
                parsed_dates.append((raw_d, dt_d))

        now_dt = datetime.now(timezone.utc).replace(tzinfo=None)
        chron_fails: List[str] = []

        # Labeled date roles for chronology
        dob_m = re.search(r"(?:dob|date\s*of\s*birth|birth\s*date)[:\s-]*(\d{1,4}[-/]\d{1,2}[-/]\d{2,4})", raw_text, re.I)
        iss_m = re.search(r"(?:issue\s*date|issued\s*on|announced|date\s*of\s*issue)[:\s-]*(\d{1,4}[-/]\d{1,2}[-/]\d{2,4})", raw_text, re.I)
        exp_m = re.search(r"(?:expiry|valid\s*(?:upto|until|till)|due\s*date)[:\s-]*(\d{1,4}[-/]\d{1,2}[-/]\d{2,4})", raw_text, re.I)

        dob_dt = _parse_date_flexible(dob_m.group(1)) if dob_m else None
        iss_dt = _parse_date_flexible(iss_m.group(1)) if iss_m else None
        exp_dt = _parse_date_flexible(exp_m.group(1)) if exp_m else None

        if dob_dt and iss_dt and dob_dt >= iss_dt:
            chron_fails.append(f"Birth date ({dob_m.group(1)}) is not before issue date ({iss_m.group(1)})")
        if iss_dt and exp_dt and iss_dt > exp_dt:
            chron_fails.append(f"Issue date ({iss_m.group(1)}) is after expiry date ({exp_m.group(1)})")

        # Check non-expiry dates against far-future bounds (> 30 days ahead)
        exp_raw = exp_m.group(1) if exp_m else ""
        future_bad = [rd for rd, dt_v in parsed_dates if rd != exp_raw and (dt_v - now_dt).days > 30 and dt_v.year <= now_dt.year + 15]
        if future_bad and not exp_m:
            # Only flag clearly labeled issue/exam future dates or >1 year future dates to avoid valid contract maturity dates
            far_future = [rd for rd, dt_v in parsed_dates if (dt_v - now_dt).days > 365]
            if iss_dt and (iss_dt - now_dt).days > 7:
                chron_fails.append(f"Issue date ({iss_m.group(1)}) is in the future")
            elif far_future:
                chron_fails.append(f"Implausible far-future date ({far_future[0]})")

        if chron_fails:
            extra.append(
                ConsistencyCheckResult(
                    check_name="Universal Date & Chronology Check",
                    status="fail",
                    scope="Universal Content",
                    severity="High",
                    details="; ".join(chron_fails[:2]),
                    points=35,
                )
            )
        elif parsed_dates:
            extra.append(
                ConsistencyCheckResult(
                    check_name="Universal Date & Chronology Check",
                    status="pass",
                    scope="Universal Content",
                    severity="Low",
                    details=f"Validated {len(parsed_dates)} calendar date(s) with consistent chronology ✓.",
                    points=0,
                )
            )
        else:
            extra.append(
                ConsistencyCheckResult(
                    check_name="Universal Date & Chronology Check",
                    status="skipped",
                    scope="Universal Content",
                    severity="Low",
                    details="Skipped: no parseable calendar dates extracted.",
                    points=0,
                )
            )

    # 3. Repeated ID / Cross-Page Consistency (PAN / USN / Invoice ID across lines/pages)
    if doc is not None and getattr(doc, "pages", None) and len(doc.pages) >= 2:
        p1_txt = getattr(doc.pages[0], "embedded_text", "") or ""
        p2_txt = getattr(doc.pages[1], "embedded_text", "") or ""
        pan_p1 = re.findall(r"\b([A-Z]{5}\d{4}[A-Z])\b", p1_txt)
        pan_p2 = re.findall(r"\b([A-Z]{5}\d{4}[A-Z])\b", p2_txt)
        if pan_p1 and pan_p2:
            if set(pan_p1) & set(pan_p2):
                extra.append(
                    ConsistencyCheckResult(
                        check_name="Cross-Page Identifier Consistency",
                        status="pass",
                        scope="Cross-Page",
                        severity="Low",
                        details="Primary identifier matches across multi-page document pages ✓.",
                        points=0,
                    )
                )
            else:
                extra.append(
                    ConsistencyCheckResult(
                        check_name="Cross-Page Identifier Consistency",
                        status="fail",
                        scope="Cross-Page",
                        severity="High",
                        details=f"Page 1 ID ({pan_p1[0]}) differs from Page 2 ID ({pan_p2[0]}).",
                        points=38,
                    )
                )

    # 4. Universal QR / Barcode Cross-Verification & External Verification Status (Layer 6)
    has_qr_existing = any("QR" in c.check_name for c in existing_checks)
    if not has_qr_existing and doc is not None and getattr(doc, "pages", None):
        try:
            from utils.image_quality import decode_qr_barcodes

            qr_vals = decode_qr_barcodes(doc.pages[0].image_rgb)
        except Exception:
            qr_vals = []
        if qr_vals:
            qr_join = " ".join(qr_vals)
            # Check if QR tokens (5+ chars) overlap printed text or contain conflicting IDs
            qr_ids = re.findall(r"\b([A-Z0-9]{6,16})\b", qr_join.upper())
            printed_up = raw_text.upper()
            matched_ids = [tok for tok in qr_ids if tok in printed_up]
            if matched_ids or len(qr_join.strip()) >= 8:
                extra.append(
                    ConsistencyCheckResult(
                        check_name="Universal QR / Barcode Verification",
                        status="pass" if matched_ids else "info",
                        scope="External / QR Check",
                        severity="Low",
                        details=(
                            f"QR payload matches printed document reference ('{matched_ids[0]}') ✓."
                            if matched_ids
                            else f"Decoded {len(qr_vals)} QR/barcode payload(s); external issuer portal unavailable — manual cross-check recommended."
                        ),
                        points=0,
                    )
                )
        else:
            extra.append(
                ConsistencyCheckResult(
                    check_name="External Portal / QR Verification",
                    status="skipped",
                    scope="External / QR Check",
                    severity="Low",
                    details="Skipped: no readable QR code on page and live issuer portal is offline — manual verification recommended.",
                    points=0,
                )
            )

    return extra

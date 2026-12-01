"""Detector 1: Fake Payment / UPI Screenshot Forensics."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import numpy as np

from core.consistency_checker import ConsistencyCheckResult
from core.detectors.base import (
    BaseDocumentDetector,
    DetectorContext,
    DetectorResult,
    check_bbox_font_uniformity,
    check_localized_ela_around_tokens,
    compute_verdict_from_score,
    prune_and_track_fields,
)
from core.document_loader import LoadedDocument
from utils.validators import (
    parse_date_flexible,
    parse_english_amount_words,
    validate_upi_utr,
    validate_upi_vpa,
)

_APP_KEYWORDS = {
    "google pay": "Google Pay",
    "gpay": "Google Pay",
    "tez": "Google Pay",
    "phonepe": "PhonePe",
    "paytm": "Paytm",
    "bhim": "BHIM UPI",
    "cred": "CRED Pay",
    "amazon pay": "Amazon Pay",
}


class UPIScreenshotDetector(BaseDocumentDetector):
    document_type = "Payment / UPI Screenshot"

    def score_match(self, full_text: str, doc: LoadedDocument) -> float:
        low = full_text.lower()
        hits = 0.0
        for kw in (
            "upi", "utr", "upi transaction", "upi ref", "paid to", "sent to",
            "payment successful", "completed", "google pay", "phonepe", "paytm", "bhim",
        ):
            if kw in low:
                hits += 1.5
        if re.search(r"\b[a-z0-9.\-_]{2,}@[a-z0-9]{2,}\b", low):
            hits += 2.0
        if not doc.is_pdf and doc.pages:
            h, w = doc.pages[0].width, doc.pages[0].height
            if doc.pages[0].height > doc.pages[0].width * 1.35:
                hits += 0.8  # Portrait mobile aspect ratio
        return hits

    def validate(self, ctx: DetectorContext) -> DetectorResult:
        text = ctx.fields.raw_text or ""
        low = text.lower()
        checks: List[ConsistencyCheckResult] = []
        parsed_fields: Dict[str, Any] = {}

        # Detect UPI app template markers
        detected_app = "Unknown UPI App"
        for kw, label in _APP_KEYWORDS.items():
            if kw in low:
                detected_app = label
                break
        parsed_fields["upi_app"] = detected_app

        # 1. Extract and validate UPI VPA handles
        vpas = list(dict.fromkeys(re.findall(r"\b[a-zA-Z0-9.\-_]{2,64}@[a-zA-Z]{2,20}\b", text)))
        parsed_fields["upi_vpa"] = vpas[0] if vpas else None
        if vpas:
            ok_vpa, vpa_msg = validate_upi_vpa(vpas[0])
            checks.append(
                ConsistencyCheckResult(
                    check_name="UPI VPA & PSP Handle Format",
                    status="pass" if ok_vpa else "warning",
                    scope="UPI Payment",
                    severity="Low" if ok_vpa else "Medium",
                    details=f"Found VPA '{vpas[0]}': {vpa_msg}",
                    points=0 if ok_vpa else 12,
                )
            )
        else:
            checks.append(
                ConsistencyCheckResult(
                    check_name="UPI VPA & PSP Handle Format",
                    status="warning",
                    scope="UPI Payment",
                    severity="Medium",
                    details="No VPA handle (name@psp) extracted from screenshot.",
                    points=8,
                )
            )

        # 2. Extract and validate 12-digit UTR / Transaction Reference ID
        utr_match = re.search(
            r"(?:utr|upi\s*ref(?:\s*no)?|transaction\s*id|ref(?:\s*no)?|rrn)[:\s#-]*(\d{10,16})",
            text,
            re.IGNORECASE,
        )
        if not utr_match:
            utr_match = re.search(r"\b([2-6]\d{11})\b", text)
        utr_val = utr_match.group(1) if utr_match else None
        parsed_fields["utr_number"] = utr_val
        if utr_val:
            ok_utr, utr_msg = validate_upi_utr(utr_val)
            checks.append(
                ConsistencyCheckResult(
                    check_name="12-Digit UTR / RRN Validation",
                    status="pass" if ok_utr else "fail",
                    scope="UPI Payment",
                    severity="Low" if ok_utr else "High",
                    details=f"UTR '{utr_val}': {utr_msg}",
                    points=0 if ok_utr else 22,
                )
            )
        else:
            checks.append(
                ConsistencyCheckResult(
                    check_name="12-Digit UTR / RRN Validation",
                    status="warning",
                    scope="UPI Payment",
                    severity="Medium",
                    details="Missing 12-digit NPCI UTR / Reference ID on payment receipt.",
                    points=12,
                )
            )

        # 3. Extract primary payment amount (digits vs words)
        amt_match = re.search(r"(?:₹|rs\.?|inr)\s*([0-9][0-9,]*(?:\.\d{1,2})?)", text, re.IGNORECASE)
        paid_amt: Optional[float] = ctx.fields.grand_total
        if amt_match:
            try:
                paid_amt = float(amt_match.group(1).replace(",", ""))
            except ValueError:
                pass
        parsed_fields["upi_amount"] = paid_amt
        words_match = re.search(r"(?:rupees|inr)\s+([a-z\s\-]+?)\s+(?:only|rupees)", text, re.IGNORECASE)
        if words_match and paid_amt is not None:
            word_val = parse_english_amount_words(words_match.group(1))
            if word_val is not None and abs(word_val - paid_amt) > 1.0:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Amount Digits vs Words Match",
                        status="fail",
                        scope="UPI Payment",
                        severity="High",
                        details=f"Numeric amount {paid_amt:.2f} conflicts with words value {word_val:.2f}.",
                        points=25,
                    )
                )
            elif word_val is not None:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Amount Digits vs Words Match",
                        status="pass",
                        scope="UPI Payment",
                        severity="Low",
                        details=f"Numeric amount {paid_amt:.2f} matches amount in words.",
                        points=0,
                    )
                )

        # 4. Date & Time plausibility
        parsed_dt = parse_date_flexible(ctx.fields.invoice_date)
        if parsed_dt:
            now = datetime.utcnow()
            if parsed_dt > now + timedelta(days=1):
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Payment Timestamp Plausibility",
                        status="fail",
                        scope="UPI Payment",
                        severity="High",
                        details=f"Payment timestamp '{ctx.fields.invoice_date}' is in the future.",
                        points=20,
                    )
                )
            elif parsed_dt.year < 2016:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Payment Timestamp Plausibility",
                        status="fail",
                        scope="UPI Payment",
                        severity="Medium",
                        details=f"Payment year {parsed_dt.year} predates NPCI UPI launch (2016).",
                        points=15,
                    )
                )
            else:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Payment Timestamp Plausibility",
                        status="pass",
                        scope="UPI Payment",
                        severity="Low",
                        details=f"Payment date '{ctx.fields.invoice_date}' falls within a plausible window.",
                        points=0,
                    )
                )

        # 5. Status text vs UI badge color consistency (green for paid/success, red for failed)
        status_tokens = [
            t for t in ctx.fields.ocr_tokens
            if any(k in t.text.lower() for k in ("success", "completed", "paid", "failed", "declined"))
        ]
        if status_tokens and ctx.doc.pages:
            img = ctx.doc.pages[0].image_rgb
            tok = status_tokens[0]
            h_i, w_i = img.shape[:2]
            x1 = max(0, tok.bbox[0] - 18)
            y1 = max(0, tok.bbox[1] - 18)
            x2 = min(w_i, tok.bbox[2] + 18)
            y2 = min(h_i, tok.bbox[3] + 18)
            patch = img[y1:y2, x1:x2]
            if patch.size > 0:
                mean_r, mean_g, mean_b = np.mean(patch, axis=(0, 1))
                is_success_txt = any(k in tok.text.lower() for k in ("success", "completed", "paid"))
                is_failed_txt = any(k in tok.text.lower() for k in ("failed", "declined"))
                if is_success_txt and mean_r > mean_g * 1.25 and mean_r > 130:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="UI Status Text vs Badge Color",
                            status="fail",
                            scope="UPI Payment",
                            severity="High",
                            details=(
                                f"Status text '{tok.text}' sits inside a predominantly red color zone "
                                f"(R={mean_r:.0f}, G={mean_g:.0f}), suggesting edited status text."
                            ),
                            points=22,
                        )
                    )
                elif is_failed_txt and mean_g > mean_r * 1.25 and mean_g > 130:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="UI Status Text vs Badge Color",
                            status="fail",
                            scope="UPI Payment",
                            severity="High",
                            details=f"Failure text '{tok.text}' appears inside a green success zone.",
                            points=20,
                        )
                    )
                else:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="UI Status Text vs Badge Color",
                            status="pass",
                            scope="UPI Payment",
                            severity="Low",
                            details=f"Status cue '{tok.text}' aligns cleanly with surrounding UI palette.",
                            points=0,
                        )
                    )

        # 6. App Layout & Screenshot Resolution / Metadata checks
        if detected_app == "Unknown UPI App" and ctx.doc.pages:
            checks.append(
                ConsistencyCheckResult(
                    check_name="UPI App Layout Template Heuristics",
                    status="warning",
                    scope="UPI Payment",
                    severity="Medium",
                    details="Screenshot lacks recognized GPay / PhonePe / Paytm / BHIM structural markers.",
                    points=10,
                )
            )
        else:
            checks.append(
                ConsistencyCheckResult(
                    check_name="UPI App Layout Template Heuristics",
                    status="pass",
                    scope="UPI Payment",
                    severity="Low",
                    details=f"Matched structural layout cues for {detected_app}.",
                    points=0,
                )
            )

        # 7. Font consistency + Localized ELA around UTR/VPA
        critical_subs = [s for s in (utr_val, parsed_fields.get("upi_vpa")) if s]
        font_chk = check_bbox_font_uniformity(ctx.fields.ocr_tokens, critical_subs, "UPI Payment")
        if font_chk:
            checks.append(font_chk)
        ela_chk = check_localized_ela_around_tokens(ctx.doc, ctx.fields.ocr_tokens, critical_subs, "UPI Payment")
        if ela_chk:
            checks.append(ela_chk)

        # 8. Duplicate UTR or near-duplicate screenshot perceptual hash
        if ctx.utr_duplicates:
            ids = ", ".join(r.get("document_id", "unknown") for r in ctx.utr_duplicates[:3])
            checks.append(
                ConsistencyCheckResult(
                    check_name="Duplicate UTR Replay Check",
                    status="fail",
                    scope="UPI Payment",
                    severity="Critical",
                    details=f"UTR '{utr_val}' was already recorded in prior scan(s): {ids}.",
                    points=32,
                )
            )
        elif ctx.similar_hash_records:
            other_ids = [
                r.get("document_id", "unknown")
                for r in ctx.similar_hash_records
                if r.get("sha256_hash") != ctx.sha256_hash
            ]
            if other_ids:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Perceptual Screenshot Similarity Check",
                        status="warning",
                        scope="UPI Payment",
                        severity="High",
                        details=(
                            "Near-identical perceptual image hash matches earlier scan(s) with different file hash "
                            f"(possible edited screenshot template): {', '.join(other_ids[:3])}."
                        ),
                        points=20,
                    )
                )

        # Prune empty/None fields so UPI reports show only payment-relevant data
        raw_upi_map = {
            "upi_app": detected_app if detected_app != "Unknown UPI App" else None,
            "upi_vpa": parsed_fields.get("upi_vpa"),
            "utr_number": utr_val,
            "upi_amount": f"{paid_amt:,.2f}" if paid_amt is not None else None,
            "payment_date": ctx.fields.invoice_date,
        }
        detected, missing = prune_and_track_fields(
            raw_upi_map,
            [
                ("upi_app", "Payment App"),
                ("upi_vpa", "UPI VPA Handle"),
                ("utr_number", "12-Digit UTR / RRN"),
                ("upi_amount", "Paid Amount"),
                ("payment_date", "Transaction Timestamp"),
            ],
        )
        local_score = min(100, sum(c.points for c in checks) + sum(i.points for i in ctx.tampering.indicators))
        return DetectorResult(
            document_type=self.document_type,
            fields=detected,
            checks=checks,
            risk_score=local_score,
            verdict=compute_verdict_from_score(local_score),
            missing_fields=missing,
        )

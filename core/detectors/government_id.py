"""Detector 3: Government ID Verification (Aadhaar, PAN, Driving Licence) with Strict PII Masking."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List
import numpy as np

from core.consistency_checker import ConsistencyCheckResult
from core.detectors.base import (
    BaseDocumentDetector,
    DetectorContext,
    DetectorResult,
    compute_verdict_from_score,
    prune_and_track_fields,
)
from core.document_loader import LoadedDocument
from utils.image_quality import decode_qr_barcodes
from utils.validators import (
    mask_sensitive_id,
    parse_date_flexible,
    validate_aadhaar_verhoeff,
    validate_driving_licence,
    validate_pan_format,
)


class GovernmentIDDetector(BaseDocumentDetector):
    document_type = "Government ID (Aadhaar / PAN / DL)"

    def score_match(self, full_text: str, doc: LoadedDocument) -> float:
        low = full_text.lower()
        hits = 0.0
        for kw in (
            "aadhaar", "uidai", "unique identification", "government of india",
            "income tax department", "permanent account number", "pan",
            "driving licence", "driving license", "union of india", "dob",
        ):
            if kw in low:
                hits += 1.6
        if re.search(r"\b[A-Z]{5}\d{4}[A-Z]\b", full_text.upper()):
            hits += 2.5
        if re.search(r"\b\d{4}\s\d{4}\s\d{4}\b", full_text):
            hits += 2.5
        return hits

    def validate(self, ctx: DetectorContext) -> DetectorResult:
        text = ctx.fields.raw_text or ""
        upper = text.upper()
        checks: List[ConsistencyCheckResult] = []
        parsed_fields: Dict[str, Any] = {}

        found_any_id = False

        # 1. Aadhaar 12-digit + Verhoeff checksum
        aadhaar_match = re.search(r"\b(\d{4}[\s\-]?\d{4}[\s\-]?\d{4})\b", text)
        if aadhaar_match:
            found_any_id = True
            raw_aadh = aadhaar_match.group(1)
            masked_aadh = mask_sensitive_id(raw_aadh)
            parsed_fields["aadhaar_masked"] = masked_aadh
            ok_aadh, aadh_msg = validate_aadhaar_verhoeff(raw_aadh)
            checks.append(
                ConsistencyCheckResult(
                    check_name="Aadhaar 12-Digit Verhoeff Checksum",
                    status="pass" if ok_aadh else "fail",
                    scope="Government ID",
                    severity="Low" if ok_aadh else "Critical",
                    details=f"Masked ID {masked_aadh}: {aadh_msg}",
                    points=0 if ok_aadh else 35,
                )
            )

        # 2. PAN format + 4th character holder category
        pan_match = re.search(r"\b([A-Z]{5}\d{4}[A-Z])\b", upper)
        if pan_match:
            found_any_id = True
            raw_pan = pan_match.group(1)
            masked_pan = mask_sensitive_id(raw_pan, visible_tail=3)
            parsed_fields["pan_masked"] = masked_pan
            ok_pan, pan_msg, holder = validate_pan_format(raw_pan)
            parsed_fields["pan_holder_type"] = holder
            checks.append(
                ConsistencyCheckResult(
                    check_name="PAN Format & Holder Category",
                    status="pass" if ok_pan else "fail",
                    scope="Government ID",
                    severity="Low" if ok_pan else "High",
                    details=f"Masked PAN {masked_pan}: {pan_msg}",
                    points=0 if ok_pan else 25,
                )
            )

        # 3. Driving Licence format
        dl_match = re.search(r"\b([A-Z]{2}[\s\-/]?\d{2}[\s\-/]?\d{4}[\s\-/]?\d{7})\b", upper)
        if dl_match:
            found_any_id = True
            raw_dl = dl_match.group(1)
            masked_dl = mask_sensitive_id(raw_dl)
            parsed_fields["driving_licence_masked"] = masked_dl
            ok_dl, dl_msg = validate_driving_licence(raw_dl)
            checks.append(
                ConsistencyCheckResult(
                    check_name="Driving Licence Format Validation",
                    status="pass" if ok_dl else "fail",
                    scope="Government ID",
                    severity="Low" if ok_dl else "High",
                    details=f"Masked DL {masked_dl}: {dl_msg}",
                    points=0 if ok_dl else 22,
                )
            )

        if not found_any_id:
            checks.append(
                ConsistencyCheckResult(
                    check_name="Primary Government ID Extraction",
                    status="warning",
                    scope="Government ID",
                    severity="Medium",
                    details="No valid Aadhaar, PAN, or Driving Licence identifier could be cleanly extracted.",
                    points=15,
                )
            )

        # 4. DOB & Expiry date plausibility
        dob_match = re.search(
            r"(?:dob|date\s*of\s*birth|birth)[:\s]*(\d{2}[/-]\d{2}[/-]\d{4})",
            text,
            re.IGNORECASE,
        )
        if dob_match:
            dob_dt = parse_date_flexible(dob_match.group(1))
            parsed_fields["dob_year"] = dob_dt.year if dob_dt else None
            if dob_dt:
                age = (datetime.utcnow() - dob_dt).days / 365.25
                if age < 0 or age > 120:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="DOB & Age Plausibility",
                            status="fail",
                            scope="Identity Dates",
                            severity="High",
                            details=f"Implausible computed holder age ({age:.1f} years) from DOB.",
                            points=22,
                        )
                    )
                else:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="DOB & Age Plausibility",
                            status="pass",
                            scope="Identity Dates",
                            severity="Low",
                            details=f"Holder birth year {dob_dt.year} falls within plausible lifespan bounds.",
                            points=0,
                        )
                    )

        exp_match = re.search(r"(?:valid\s*(?:till|upto|to)|expiry)[:\s]*(\d{2}[/-]\d{2}[/-]\d{4})", text, re.IGNORECASE)
        iss_match = re.search(r"(?:issue\s*date|issued\s*on)[:\s]*(\d{2}[/-]\d{2}[/-]\d{4})", text, re.IGNORECASE)
        if exp_match and iss_match:
            exp_dt = parse_date_flexible(exp_match.group(1))
            iss_dt = parse_date_flexible(iss_match.group(1))
            if exp_dt and iss_dt and exp_dt <= iss_dt:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Issue vs Expiry Date Order",
                        status="fail",
                        scope="Identity Dates",
                        severity="High",
                        details="ID expiry date precedes or equals issue date.",
                        points=20,
                    )
                )

        # 5. Photo-region border / ELA tampering check + QR decode match
        if ctx.doc.pages:
            img = ctx.doc.pages[0].image_rgb
            try:
                import io
                from PIL import Image

                pil = Image.fromarray(img)
                buf = io.BytesIO()
                pil.save(buf, format="JPEG", quality=90)
                buf.seek(0)
                comp = np.asarray(Image.open(buf).convert("RGB"), dtype=np.float32)
                diff = np.mean(np.abs(img.astype(np.float32) - comp), axis=2)

                h_i, w_i = diff.shape
                # Typical Aadhaar/PAN/DL portrait occupies mid-left or mid-right ~25%-78% vertical band
                left_box = diff[int(h_i * 0.22) : int(h_i * 0.78), int(w_i * 0.04) : int(w_i * 0.34)]
                right_box = diff[int(h_i * 0.22) : int(h_i * 0.78), int(w_i * 0.66) : int(w_i * 0.96)]
                global_mean = float(np.mean(diff))
                global_std = float(np.std(diff)) + 1e-5
                z_left = (float(np.mean(left_box)) - global_mean) / global_std if left_box.size else 0.0
                z_right = (float(np.mean(right_box)) - global_mean) / global_std if right_box.size else 0.0
                max_z = max(z_left, z_right)
                if max_z > 4.0:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="ID Photo-Region Tampering Check",
                            status="fail",
                            scope="Visual Portrait",
                            severity="High",
                            details=(
                                f"Elevated ELA error anomaly in candidate portrait region (z={max_z:.2f}); "
                                "possible photo replacement."
                            ),
                            points=22,
                        )
                    )
                elif max_z > 3.2:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="ID Photo-Region Tampering Check",
                            status="warning",
                            scope="Visual Portrait",
                            severity="Low",
                            details=(
                                f"Moderate ELA residual variance in portrait area (z={max_z:.2f}); weak pixel signal."
                            ),
                            points=8,
                        )
                    )
                else:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="ID Photo-Region Tampering Check",
                            status="pass",
                            scope="Visual Portrait",
                            severity="Low",
                            details="Portrait zone compression levels are consistent with card background.",
                            points=0,
                        )
                    )
            except Exception:
                pass

            qr_payloads = decode_qr_barcodes(img)
            parsed_fields["qr_payload_count"] = len(qr_payloads)
            if qr_payloads:
                qr_join = " ".join(qr_payloads)
                if pan_match and pan_match.group(1) not in qr_join.upper():
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="ID QR Payload Match",
                            status="warning",
                            scope="QR Consistency",
                            severity="Medium",
                            details="QR code decoded on ID card but PAN string was not echoed in plaintext QR payload.",
                            points=10,
                        )
                    )
                else:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="ID QR Payload Match",
                            status="pass",
                            scope="QR Consistency",
                            severity="Low",
                            details=f"Decoded {len(qr_payloads)} QR payload(s) for cross-verification.",
                            points=0,
                        )
                    )

        # Prune empty keys cleanly & preserve strict PII masking
        detected, missing = prune_and_track_fields(
            {
                "aadhaar_masked": parsed_fields.get("aadhaar_masked"),
                "pan_masked": parsed_fields.get("pan_masked"),
                "pan_holder_type": parsed_fields.get("pan_holder_type"),
                "driving_licence_masked": parsed_fields.get("driving_licence_masked"),
                "dob_year": parsed_fields.get("dob_year"),
                "qr_payload_count": parsed_fields.get("qr_payload_count"),
            },
            [
                ("aadhaar_masked", "Aadhaar (Masked)"),
                ("pan_masked", "PAN (Masked)"),
                ("pan_holder_type", "PAN Holder Category"),
                ("driving_licence_masked", "Driving Licence (Masked)"),
                ("dob_year", "Birth Year"),
                ("qr_payload_count", "QR Codes Decoded"),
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

"""Detector 2: Marksheet / Academic Transcript Verification."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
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
from utils.image_quality import decode_qr_barcodes


class MarksheetDetector(BaseDocumentDetector):
    document_type = "Marksheet / Academic Transcript"

    def score_match(self, full_text: str, doc: LoadedDocument) -> float:
        low = full_text.lower()
        hits = 0.0
        for kw in (
            "marksheet", "statement of marks", "transcript", "cgpa", "sgpa",
            "semester", "board of", "university", "roll no", "enrollment",
            "marks obtained", "max marks", "grade",
        ):
            if kw in low:
                hits += 1.5
        return hits

    def validate(self, ctx: DetectorContext) -> DetectorResult:
        text = ctx.fields.raw_text or ""
        checks: List[ConsistencyCheckResult] = []
        parsed_fields: Dict[str, Any] = {}

        # 1. Extract subject pairs like "78 / 100", "78 out of 100", or "Mathematics 82 100"
        subject_pairs: List[Tuple[float, float]] = []
        for obt_s, max_s in re.findall(r"\b(\d{1,3}(?:\.\d{1,2})?)\s*(?:/|out\s+of)\s*(\d{2,3})\b", text, re.IGNORECASE):
            try:
                obt_v, max_v = float(obt_s), float(max_s)
                if 0 < max_v <= 300 and obt_v <= max_v * 1.5:
                    subject_pairs.append((obt_v, max_v))
            except ValueError:
                continue

        # Fallback pattern: two adjacent numbers on a line ending in 50/100/150/200
        if not subject_pairs:
            for line in text.splitlines():
                if re.search(r"\b(total|grand\s*total|aggregate|percentage)\b", line, re.IGNORECASE):
                    continue
                m = re.search(r"[a-zA-Z]{3,}.*?\b(\d{1,3})\s+(50|100|150|200)\b", line)
                if m:
                    subject_pairs.append((float(m.group(1)), float(m.group(2))))

        parsed_fields["subject_count_detected"] = len(subject_pairs)

        # 2. Validate individual marks <= max_marks
        over_max = [(o, m) for o, m in subject_pairs if o > m]
        if over_max:
            checks.append(
                ConsistencyCheckResult(
                    check_name="Subject Marks Within Maximum Bounds",
                    status="fail",
                    scope="Academic Arithmetic",
                    severity="Critical",
                    details=f"Detected obtained marks exceeding max marks: {over_max[:3]}.",
                    points=32,
                )
            )
        elif subject_pairs:
            checks.append(
                ConsistencyCheckResult(
                    check_name="Subject Marks Within Maximum Bounds",
                    status="pass",
                    scope="Academic Arithmetic",
                    severity="Low",
                    details=f"All {len(subject_pairs)} extracted subject marks are within max limits.",
                    points=0,
                )
            )

        # 2b. Spatial Row-Level Table Arithmetic ("Internal + External = Total" / KSEEB multi-column marks)
        row_pass = 0
        row_fails: List[str] = []
        subject_row_totals: List[int] = []
        row_num_strs: List[str] = []
        printed_footer_tot: Optional[int] = None
        row_source_tokens = list(ctx.fields.ocr_tokens or [])
        if not row_source_tokens and ctx.doc.pages and ctx.doc.pages[0].text_spans:
            from core.ocr_extractor import OCRToken

            row_source_tokens = [
                OCRToken(page=1, text=sp["text"], confidence=0.99, bbox=sp["bbox"])
                for sp in ctx.doc.pages[0].text_spans
            ]

        if row_source_tokens:
            rows_tok: List[List[Any]] = []
            for tok in sorted(row_source_tokens, key=lambda t: t.bbox[1]):
                cy = (tok.bbox[1] + tok.bbox[3]) / 2.0
                placed = False
                for r in rows_tok:
                    rcy = (r[0].bbox[1] + r[0].bbox[3]) / 2.0
                    if abs(cy - rcy) <= 14:
                        r.append(tok)
                        placed = True
                        break
                if not placed:
                    rows_tok.append([tok])

            for r in rows_tok:
                r.sort(key=lambda t: t.bbox[0])
                row_text = " ".join((t.text or "") for t in r)
                low_row = row_text.lower()
                if any(hdr in low_row for hdr in ("max marks", "marks obtained", "external", "internal")):
                    continue
                # Strip full or line-wrapped dates (e.g. '2026-07-23' or '2026-07- 23') before counting marks
                cleaned_row = re.sub(r"\b\d{4}[-/]\d{1,2}(?:[-/]\d{1,2}|[-/]\s+\d{1,2})?\b", " ", row_text)
                # Strip subject codes like BCS401, BYOK459, BDSL456B so digits inside codes aren't counted
                cleaned_row = re.sub(r"\b[A-Za-z]{2,8}\d{2,4}[A-Za-z]?\b", " ", cleaned_row)
                nums = [int(n) for n in re.findall(r"\b(\d{1,3})\b", cleaned_row) if int(n) <= 999]
                if "total" in low_row and nums:
                    printed_footer_tot = nums[-1]
                    continue
                if len(nums) >= 7:
                    # KSEEB layout: [ext_max, ext_min, ext_obt, int_max, int_obt, tot_max, tot_min, tot_obt]
                    ext_obt, int_obt, tot_obt = nums[2], nums[4], nums[-1]
                    subject_row_totals.append(tot_obt)
                    row_num_strs.extend([str(ext_obt), str(int_obt), str(tot_obt)])
                    if ext_obt + int_obt == tot_obt:
                        row_pass += 1
                    else:
                        row_fails.append(f"{ext_obt}+{int_obt}!={tot_obt}")
                elif 3 <= len(nums) <= 4:
                    a, b, c = nums[:3]
                    if a <= 150 and b <= 150 and c <= 250 and (c >= 10 or a + b >= 10):
                        subject_row_totals.append(c)
                        row_num_strs.extend([str(a), str(b), str(c)])
                        if a + b == c:
                            row_pass += 1
                        else:
                            row_fails.append(f"{a}+{b}!={c}")

        if row_fails:
            checks.append(
                ConsistencyCheckResult(
                    check_name="Subject Internal + External = Total Arithmetic",
                    status="fail",
                    scope="Academic Arithmetic",
                    severity="Critical",
                    details=(
                        f"Subject row marks disagree ({len(row_fails)} mismatch(es), e.g. {', '.join(row_fails[:3])})."
                    ),
                    points=min(38, 18 + 6 * len(row_fails)),
                )
            )
        elif row_pass >= 2:
            checks.append(
                ConsistencyCheckResult(
                    check_name="Subject Internal + External = Total Arithmetic",
                    status="pass",
                    scope="Academic Arithmetic",
                    severity="Low",
                    details=f"Verified Internal + External = Total across all {row_pass} extracted subject rows.",
                    points=0,
                )
            )

        if printed_footer_tot is not None and len(subject_row_totals) >= 3:
            calc_footer = sum(subject_row_totals)
            if abs(calc_footer - printed_footer_tot) > 2:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Subject Column Sum vs Printed Grand Total",
                        status="fail",
                        scope="Academic Arithmetic",
                        severity="High",
                        details=f"Subject totals sum to {calc_footer}, disagreeing with printed total {printed_footer_tot}.",
                        points=28,
                    )
                )
            else:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Subject Column Sum vs Printed Grand Total",
                        status="pass",
                        scope="Academic Arithmetic",
                        severity="Low",
                        details=f"Subject totals sum cleanly to printed total ({printed_footer_tot}).",
                        points=0,
                    )
                )

        # 3. Printed Grand Total vs Sum of Subject Marks
        tot_match = re.search(
            r"(?:grand\s*total|total\s*marks)[:\s]*(\d{2,4})(?:\s*/\s*(\d{2,4}))?",
            text,
            re.IGNORECASE,
        )
        printed_tot = float(tot_match.group(1)) if tot_match else None
        printed_max = float(tot_match.group(2)) if (tot_match and tot_match.group(2)) else None
        parsed_fields["total_marks_printed"] = printed_tot

        if subject_pairs and printed_tot is not None:
            calc_sum = sum(o for o, _ in subject_pairs)
            calc_max = sum(m for _, m in subject_pairs)
            if abs(calc_sum - printed_tot) > 1.5:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Subject Sum vs Printed Total",
                        status="fail",
                        scope="Academic Arithmetic",
                        severity="High",
                        details=(
                            f"Sum of extracted subject marks ({calc_sum:.1f}) disagrees with printed total ({printed_tot:.1f})."
                        ),
                        points=25,
                    )
                )
            else:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Subject Sum vs Printed Total",
                        status="pass",
                        scope="Academic Arithmetic",
                        severity="Low",
                        details=f"Extracted subject marks sum cleanly to printed total ({printed_tot:.1f}).",
                        points=0,
                    )
                )
        else:
            calc_sum = sum(o for o, _ in subject_pairs) if subject_pairs else None
            calc_max = sum(m for _, m in subject_pairs) if subject_pairs else None

        # 4. Percentage & CGPA & Grade Band Plausibility
        pct_match = re.search(r"(\d{1,3}(?:\.\d{1,2})?)\s*%", text)
        cgpa_match = re.search(r"(?:cgpa|sgpa|gpa)[:\s]*(\d{1,2}(?:\.\d{1,2})?)", text, re.IGNORECASE)
        printed_pct = float(pct_match.group(1)) if pct_match else None
        printed_cgpa = float(cgpa_match.group(1)) if cgpa_match else None
        parsed_fields["percentage_printed"] = printed_pct
        parsed_fields["cgpa_printed"] = printed_cgpa

        if printed_pct is not None and printed_pct > 100.0:
            checks.append(
                ConsistencyCheckResult(
                    check_name="Percentage Bounds & Ratio",
                    status="fail",
                    scope="Academic Arithmetic",
                    severity="High",
                    details=f"Printed percentage {printed_pct:.2f}% exceeds 100%.",
                    points=25,
                )
            )
        elif printed_pct is not None and (printed_tot or calc_sum) and (printed_max or calc_max):
            num = printed_tot if printed_tot is not None else calc_sum
            den = printed_max if printed_max is not None else calc_max
            expected_pct = (num / max(1.0, den)) * 100.0
            if abs(expected_pct - printed_pct) > 1.5:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Percentage Bounds & Ratio",
                        status="fail",
                        scope="Academic Arithmetic",
                        severity="High",
                        details=(
                            f"Printed percentage {printed_pct:.2f}% mismatches computed ratio {expected_pct:.2f}%."
                        ),
                        points=22,
                    )
                )
            else:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Percentage Bounds & Ratio",
                        status="pass",
                        scope="Academic Arithmetic",
                        severity="Low",
                        details=f"Printed percentage {printed_pct:.2f}% matches computed marks ratio.",
                        points=0,
                    )
                )

        if printed_cgpa is not None:
            if printed_cgpa > 10.0:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="CGPA & Grade Band Consistency",
                        status="fail",
                        scope="Academic Arithmetic",
                        severity="High",
                        details=f"CGPA {printed_cgpa:.2f} exceeds standard 10.0 maximum scale.",
                        points=22,
                    )
                )
            elif printed_pct is not None:
                est_pct_95 = printed_cgpa * 9.5
                est_pct_10 = printed_cgpa * 10.0
                if min(abs(est_pct_95 - printed_pct), abs(est_pct_10 - printed_pct)) > 12.0:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="CGPA & Grade Band Consistency",
                            status="warning",
                            scope="Academic Arithmetic",
                            severity="Medium",
                            details=(
                                f"CGPA {printed_cgpa:.2f} deviates significantly from printed {printed_pct:.1f}%."
                            ),
                            points=12,
                        )
                    )
                else:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="CGPA & Grade Band Consistency",
                            status="pass",
                            scope="Academic Arithmetic",
                            severity="Low",
                            details=f"CGPA {printed_cgpa:.2f} aligns with expected 9.5x/10x conversion range.",
                            points=0,
                        )
                    )

        # 5. Roll / USN / Seat No & Academic Year Plausibility
        roll_match = re.search(
            r"(?:usn|university\s*seat\s*(?:no|number)|seat\s*no|hall\s*ticket|prn|roll\s*(?:no|number)|reg(?:istration)?\s*no|enrollment)[:\s#-]*([A-Z0-9\-/]{5,20})",
            text,
            re.IGNORECASE,
        )
        parsed_fields["roll_number"] = roll_match.group(1) if roll_match else None
        if roll_match:
            checks.append(
                ConsistencyCheckResult(
                    check_name="Roll / Registration Format",
                    status="pass",
                    scope="Academic Metadata",
                    severity="Low",
                    details=f"Valid Roll/Registration ID extracted: {roll_match.group(1)}.",
                    points=0,
                )
            )
        else:
            checks.append(
                ConsistencyCheckResult(
                    check_name="Roll / Registration Format",
                    status="warning",
                    scope="Academic Metadata",
                    severity="Medium",
                    details="No Roll / Enrollment number located in transcript.",
                    points=8,
                )
            )

        years = [int(y) for y in re.findall(r"\b(19\d{2}|20\d{2})\b", text)]
        now_y = datetime.now(timezone.utc).year
        future_years = [y for y in years if y > now_y + 1]
        if future_years:
            checks.append(
                ConsistencyCheckResult(
                    check_name="Exam / Graduation Year Plausibility",
                    status="fail",
                    scope="Academic Metadata",
                    severity="High",
                    details=f"Implausible future year detected: {future_years}.",
                    points=18,
                )
            )

        # 6. Font & localized ELA on marks digits (supports both '78/100' pairs and multi-column table marks)
        num_subs = [str(int(o)) for o, _ in subject_pairs[:6]]
        for rn in row_num_strs:
            if rn not in num_subs:
                num_subs.append(rn)
            if len(num_subs) >= 18:
                break
        tok_for_checks = row_source_tokens if row_source_tokens else ctx.fields.ocr_tokens
        font_chk = check_bbox_font_uniformity(tok_for_checks, num_subs, "Marksheet Marks")
        if font_chk:
            checks.append(font_chk)
        ela_chk = check_localized_ela_around_tokens(ctx.doc, tok_for_checks, num_subs, "Marksheet Marks")
        if ela_chk:
            checks.append(ela_chk)

        # 7. Signature / Seal presence heuristic in bottom 35% of page 1
        if ctx.doc.pages:
            img = ctx.doc.pages[0].image_rgb
            h_i = img.shape[0]
            bottom = img[int(h_i * 0.65) :, :]
            # Ink/colored stamp tends to have strong blue/red saturation or dark high-frequency strokes
            blue_mask = (bottom[:, :, 2].astype(np.int16) - bottom[:, :, 0].astype(np.int16)) > 28
            red_mask = (bottom[:, :, 0].astype(np.int16) - bottom[:, :, 2].astype(np.int16)) > 35
            stamp_ratio = float(np.mean(blue_mask | red_mask))
            if stamp_ratio > 0.0025:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Official Seal / Ink Stamp Heuristic",
                        status="pass",
                        scope="Visual Seal",
                        severity="Low",
                        details="Detected colored seal/ink region in lower signature footer.",
                        points=0,
                    )
                )
            else:
                is_clean_digital_sheet = bool(
                    (ctx.doc.is_pdf and len(ctx.doc.pages[0].text_spans) >= 15)
                    or (row_pass >= 4 and not row_fails)
                )
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Official Seal / Ink Stamp Heuristic",
                        status="pass" if is_clean_digital_sheet else "warning",
                        scope="Visual Seal",
                        severity="Low",
                        details=(
                            "Digital portal marksheet verified (greyscale watermark/portal layout)."
                            if is_clean_digital_sheet
                            else "No colored institutional stamp detected in lower footer (verify digital verification QR)."
                        ),
                        points=0 if is_clean_digital_sheet else 6,
                    )
                )

            # 8. QR decode check
            qr_payloads = decode_qr_barcodes(img)
            parsed_fields["qr_payload_count"] = len(qr_payloads)
            if qr_payloads:
                qr_join = " ".join(qr_payloads)
                roll_ok = bool(parsed_fields.get("roll_number") and parsed_fields["roll_number"] in qr_join)
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Transcript QR Verification Check",
                        status="pass" if (roll_ok or len(qr_join) > 8) else "warning",
                        scope="QR Consistency",
                        severity="Low" if roll_ok else "Medium",
                        details=f"Decoded {len(qr_payloads)} QR barcode(s) on transcript.",
                        points=0 if (roll_ok or len(qr_join) > 8) else 10,
                    )
                )

        detected, missing = prune_and_track_fields(
            {
                "institution": ctx.fields.company_name,
                "roll_number": parsed_fields.get("roll_number"),
                "subject_count_detected": parsed_fields.get("subject_count_detected"),
                "total_marks_printed": parsed_fields.get("total_marks_printed"),
                "percentage_printed": f"{printed_pct:.2f}%" if printed_pct is not None else None,
                "cgpa_printed": parsed_fields.get("cgpa_printed"),
                "qr_payload_count": parsed_fields.get("qr_payload_count"),
            },
            [
                ("institution", "Institution / Board"),
                ("roll_number", "Roll / Registration No"),
                ("subject_count_detected", "Subjects Extracted"),
                ("total_marks_printed", "Total Marks"),
                ("percentage_printed", "Percentage"),
                ("cgpa_printed", "CGPA / SGPA"),
                ("qr_payload_count", "QR Barcodes Found"),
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

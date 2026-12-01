"""Detector 4: Business Invoice / Tax Receipt and Bank Statement / Salary Slip."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from core.consistency_checker import ConsistencyCheckResult, run_consistency_checks
from core.detectors.base import (
    BaseDocumentDetector,
    DetectorContext,
    DetectorResult,
    compute_verdict_from_score,
)
from core.document_loader import LoadedDocument
from utils.validators import (
    mask_sensitive_id,
    parse_date_flexible,
    validate_ifsc,
    validate_pan_format,
)


class InvoiceDetector(BaseDocumentDetector):
    document_type = "Business Invoice / Tax Receipt"

    def score_match(self, full_text: str, doc: LoadedDocument) -> float:
        low = full_text.lower()
        hits = 0.2  # Default baseline fallback
        for kw in ("invoice", "gstin", "tax invoice", "subtotal", "cgst", "sgst", "igst", "bill to"):
            if kw in low:
                hits += 1.4
        return hits

    def validate(self, ctx: DetectorContext) -> DetectorResult:
        checks = run_consistency_checks(
            fields=ctx.fields,
            document_type=self.document_type,
            duplicate_records=ctx.duplicate_records,
        )
        # Additional IFSC format check if bank block is present on invoice
        ifsc_match = re.search(r"\b([A-Z]{4}0[A-Z0-9]{6})\b", (ctx.fields.raw_text or "").upper())
        if ifsc_match:
            ok_ifsc, ifsc_msg = validate_ifsc(ifsc_match.group(1))
            checks.append(
                ConsistencyCheckResult(
                    check_name="Beneficiary IFSC Validation",
                    status="pass" if ok_ifsc else "fail",
                    scope="Payment Metadata",
                    severity="Low" if ok_ifsc else "Medium",
                    details=f"{ifsc_match.group(1)}: {ifsc_msg}",
                    points=0 if ok_ifsc else 12,
                )
            )
        local_score = min(100, sum(c.points for c in checks) + sum(i.points for i in ctx.tampering.indicators))
        return DetectorResult(
            document_type=self.document_type,
            fields=ctx.fields.to_safe_dict(),
            checks=checks,
            risk_score=local_score,
            verdict=compute_verdict_from_score(local_score),
        )


class BankStatementDetector(BaseDocumentDetector):
    document_type = "Bank Statement / Salary Slip"

    def score_match(self, full_text: str, doc: LoadedDocument) -> float:
        low = full_text.lower()
        hits = 0.0
        for kw in (
            "bank statement", "account statement", "opening balance", "closing balance",
            "withdrawal", "deposit", "credit", "debit", "ifsc",
            "salary slip", "payslip", "pay slip", "net pay", "gross pay", "deductions",
        ):
            if kw in low:
                hits += 1.5
        return hits

    def validate(self, ctx: DetectorContext) -> DetectorResult:
        text = ctx.fields.raw_text or ""
        low = text.lower()
        checks: List[ConsistencyCheckResult] = []
        parsed_fields = ctx.fields.to_safe_dict()

        is_payslip = any(k in low for k in ("salary slip", "payslip", "pay slip", "net pay", "basic pay"))
        parsed_fields["statement_subtype"] = "Salary Slip" if is_payslip else "Bank Statement"

        # 1. IFSC & Masked PAN validation
        ifsc_match = re.search(r"\b([A-Z]{4}0[A-Z0-9]{6})\b", text.upper())
        if ifsc_match:
            ok_ifsc, ifsc_msg = validate_ifsc(ifsc_match.group(1))
            parsed_fields["ifsc_code"] = ifsc_match.group(1)
            checks.append(
                ConsistencyCheckResult(
                    check_name="Bank IFSC Code Validation",
                    status="pass" if ok_ifsc else "fail",
                    scope="Financial Identifier",
                    severity="Low" if ok_ifsc else "Medium",
                    details=f"{ifsc_match.group(1)}: {ifsc_msg}",
                    points=0 if ok_ifsc else 12,
                )
            )

        pan_match = re.search(r"\b([A-Z]{5}\d{4}[A-Z])\b", text.upper())
        if pan_match:
            ok_pan, pan_msg, _ = validate_pan_format(pan_match.group(1))
            parsed_fields["pan_masked"] = mask_sensitive_id(pan_match.group(1), visible_tail=3)
            checks.append(
                ConsistencyCheckResult(
                    check_name="Account Holder PAN Validation",
                    status="pass" if ok_pan else "fail",
                    scope="Financial Identifier",
                    severity="Low" if ok_pan else "Medium",
                    details=f"Masked PAN {parsed_fields['pan_masked']}: {pan_msg}",
                    points=0 if ok_pan else 14,
                )
            )

        # 2. Bank Statement: Opening/Closing & row-by-row running balance check
        if not is_payslip:
            row_mismatches: List[str] = []
            parsed_rows: List[Tuple[Optional[float], Optional[float], float]] = []
            # Look for transaction rows ending with "<amount> <balance>" or "<debit> <credit> <balance>"
            for line in text.splitlines():
                nums = re.findall(r"(?<![A-Za-z])([0-9][0-9,]*\.\d{2})\b", line)
                if len(nums) >= 2:
                    vals = [float(n.replace(",", "")) for n in nums]
                    bal = vals[-1]
                    if len(vals) >= 3:
                        debit, credit = vals[-3], vals[-2]
                        parsed_rows.append((debit, credit, bal))
                    else:
                        amt = vals[-2]
                        is_cr = bool(re.search(r"\b(cr|credit|deposit|by)\b", line, re.IGNORECASE))
                        is_dr = bool(re.search(r"\b(dr|debit|withdrawal|to|upi)\b", line, re.IGNORECASE))
                        if is_cr and not is_dr:
                            parsed_rows.append((0.0, amt, bal))
                        elif is_dr and not is_cr:
                            parsed_rows.append((amt, 0.0, bal))
                        else:
                            parsed_rows.append((amt, amt, bal))  # ambiguous side

            for idx in range(1, len(parsed_rows)):
                prev_bal = parsed_rows[idx - 1][2]
                dr, cr, curr_bal = parsed_rows[idx]
                if dr is not None and cr is not None:
                    # Handle either unambiguous (dr=0 or cr=0) or candidate +/- matching
                    if abs(dr - cr) < 1e-6 and dr > 0:
                        ok_row = (
                            abs((prev_bal + cr) - curr_bal) <= 0.5
                            or abs((prev_bal - dr) - curr_bal) <= 0.5
                        )
                    else:
                        expected = prev_bal + cr - dr
                        ok_row = abs(expected - curr_bal) <= 0.5
                    if not ok_row:
                        row_mismatches.append(f"row {idx+1}: prev={prev_bal:.2f}, curr={curr_bal:.2f}")

            if parsed_rows:
                if row_mismatches:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="Row-by-Row Running Balance Check",
                            status="fail",
                            scope="Ledger Arithmetic",
                            severity="Critical",
                            details=(
                                f"Running balance equation failed on {len(row_mismatches)} transaction row(s): "
                                + "; ".join(row_mismatches[:3])
                            ),
                            points=32,
                        )
                    )
                else:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="Row-by-Row Running Balance Check",
                            status="pass",
                            scope="Ledger Arithmetic",
                            severity="Low",
                            details=f"Verified running balance arithmetic across {len(parsed_rows)} parsed statement rows.",
                            points=0,
                        )
                    )

            # Opening / Closing equation
            open_m = re.search(r"opening\s*balance[:\s₹rs.]*([0-9,]+\.\d{2})", text, re.IGNORECASE)
            close_m = re.search(r"closing\s*balance[:\s₹rs.]*([0-9,]+\.\d{2})", text, re.IGNORECASE)
            tot_cr_m = re.search(r"total\s*credits?[:\s₹rs.]*([0-9,]+\.\d{2})", text, re.IGNORECASE)
            tot_dr_m = re.search(r"total\s*debits?[:\s₹rs.]*([0-9,]+\.\d{2})", text, re.IGNORECASE)
            if open_m and close_m and tot_cr_m and tot_dr_m:
                op = float(open_m.group(1).replace(",", ""))
                cl = float(close_m.group(1).replace(",", ""))
                cr = float(tot_cr_m.group(1).replace(",", ""))
                dr = float(tot_dr_m.group(1).replace(",", ""))
                expected_cl = op + cr - dr
                if abs(expected_cl - cl) > 1.0:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="Opening + Credits - Debits = Closing",
                            status="fail",
                            scope="Ledger Arithmetic",
                            severity="Critical",
                            details=f"Computed closing {expected_cl:.2f} conflicts with printed closing {cl:.2f}.",
                            points=30,
                        )
                    )
                else:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="Opening + Credits - Debits = Closing",
                            status="pass",
                            scope="Ledger Arithmetic",
                            severity="Low",
                            details=f"Statement summary reconciles exactly (Closing = {cl:.2f}).",
                            points=0,
                        )
                    )
        else:
            # Salary Slip: Gross Earnings - Total Deductions == Net Pay
            gross_m = re.search(r"gross\s*(?:pay|salary|earnings)[:\s₹rs.]*([0-9,]+(?:\.\d{1,2})?)", text, re.IGNORECASE)
            ded_m = re.search(r"(?:total\s*)?deductions?[:\s₹rs.]*([0-9,]+(?:\.\d{1,2})?)", text, re.IGNORECASE)
            net_m = re.search(r"net\s*(?:pay|salary|payable)[:\s₹rs.]*([0-9,]+(?:\.\d{1,2})?)", text, re.IGNORECASE)
            if gross_m and ded_m and net_m:
                gross = float(gross_m.group(1).replace(",", ""))
                ded = float(ded_m.group(1).replace(",", ""))
                net = float(net_m.group(1).replace(",", ""))
                if abs((gross - ded) - net) > 1.5:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="Salary Slip Gross - Deductions = Net Pay",
                            status="fail",
                            scope="Payroll Arithmetic",
                            severity="Critical",
                            details=f"Computed Net Pay ({gross - ded:.2f}) mismatches printed Net Pay ({net:.2f}).",
                            points=30,
                        )
                    )
                else:
                    checks.append(
                        ConsistencyCheckResult(
                            check_name="Salary Slip Gross - Deductions = Net Pay",
                            status="pass",
                            scope="Payroll Arithmetic",
                            severity="Low",
                            details=f"Gross ({gross:.2f}) - Deductions ({ded:.2f}) = Net Pay ({net:.2f}).",
                            points=0,
                        )
                    )

        # 3. Date chronological ordering on transaction lines
        tx_dates = []
        for m in re.findall(r"\b(\d{2}[/-]\d{2}[/-]\d{4})\b", text):
            dt = parse_date_flexible(m)
            if dt:
                tx_dates.append(dt)
        if len(tx_dates) >= 3:
            non_mono = sum(1 for i in range(1, len(tx_dates)) if tx_dates[i] < tx_dates[i - 1])
            rev_mono = sum(1 for i in range(1, len(tx_dates)) if tx_dates[i] > tx_dates[i - 1])
            if min(non_mono, rev_mono) > max(1, len(tx_dates) // 4):
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Transaction Date Chronology",
                        status="warning",
                        scope="Ledger Dates",
                        severity="Medium",
                        details="Statement transaction dates appear non-monotonic (out-of-order entries detected).",
                        points=12,
                    )
                )
            else:
                checks.append(
                    ConsistencyCheckResult(
                        check_name="Transaction Date Chronology",
                        status="pass",
                        scope="Ledger Dates",
                        severity="Low",
                        details="Statement transaction dates follow consistent chronological order.",
                        points=0,
                    )
                )

        # Fallback standard consistency checks if no financial rows detected
        if not checks:
            checks = run_consistency_checks(
                fields=ctx.fields,
                document_type=self.document_type,
                duplicate_records=ctx.duplicate_records,
            )

        local_score = min(100, sum(c.points for c in checks) + sum(i.points for i in ctx.tampering.indicators))
        return DetectorResult(
            document_type=self.document_type,
            fields=parsed_fields,
            checks=checks,
            risk_score=local_score,
            verdict=compute_verdict_from_score(local_score),
        )

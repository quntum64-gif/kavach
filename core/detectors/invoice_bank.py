"""Detectors for Business Invoice, Bank Statement, and Salary Slip / Payslip with scoped field extraction."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from core.consistency_checker import ConsistencyCheckResult, run_consistency_checks
from core.detectors.base import (
    BaseDocumentDetector,
    DetectorContext,
    DetectorResult,
    compute_verdict_from_score,
    prune_and_track_fields,
)
from core.document_loader import LoadedDocument
from utils.validators import (
    mask_sensitive_id,
    parse_date_flexible,
    validate_ifsc,
    validate_pan_format,
)


class InvoiceDetector(BaseDocumentDetector):
    document_type = "Business Invoice"

    def score_match(self, full_text: str, doc: LoadedDocument) -> float:
        low = full_text.lower()
        hits = 0.2
        for kw in ("tax invoice", "invoice no", "invoice #", "bill to", "subtotal", "cgst", "sgst", "igst", "hsn"):
            if kw in low:
                hits += 1.6
        if "gstin" in low:
            hits += 2.2
        if re.search(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b", full_text.upper()):
            hits += 2.5
        return hits

    def validate(self, ctx: DetectorContext) -> DetectorResult:
        checks = run_consistency_checks(
            fields=ctx.fields,
            document_type=self.document_type,
            duplicate_records=ctx.duplicate_records,
        )
        raw_text = ctx.fields.raw_text or ""
        ifsc_match = re.search(r"\b([A-Z]{4}0[A-Z0-9]{6})\b", raw_text.upper())
        ifsc_val = None
        if ifsc_match:
            ifsc_val = ifsc_match.group(1)
            ok_ifsc, ifsc_msg = validate_ifsc(ifsc_val)
            checks.append(
                ConsistencyCheckResult(
                    check_name="Beneficiary IFSC Validation",
                    status="pass" if ok_ifsc else "fail",
                    scope="Payment Metadata",
                    severity="Low" if ok_ifsc else "Medium",
                    details=f"{ifsc_val}: {ifsc_msg}",
                    points=0 if ok_ifsc else 12,
                )
            )

        raw_map = {
            "company_name": ctx.fields.company_name,
            "gstin": ctx.fields.gstin,
            "invoice_number": ctx.fields.invoice_number,
            "invoice_date": ctx.fields.invoice_date,
            "subtotal": f"{ctx.fields.subtotal:,.2f}" if ctx.fields.subtotal is not None else None,
            "total_tax": f"{ctx.fields.total_tax:,.2f}" if ctx.fields.total_tax is not None else None,
            "grand_total": f"{ctx.fields.grand_total:,.2f}" if ctx.fields.grand_total is not None else None,
            "bank_account_masked": ctx.fields.bank_account_masked,
            "bank_ifsc": ifsc_val or ctx.fields.bank_ifsc,
        }
        expected = [
            ("company_name", "Vendor / Issuer"),
            ("gstin", "GSTIN"),
            ("invoice_number", "Invoice Number"),
            ("invoice_date", "Invoice Date"),
            ("subtotal", "Subtotal"),
            ("total_tax", "Total Tax"),
            ("grand_total", "Grand Total"),
            ("bank_account_masked", "Account Number (Masked)"),
            ("bank_ifsc", "IFSC Code"),
        ]
        detected, missing = prune_and_track_fields(raw_map, expected)
        local_score = min(100, sum(c.points for c in checks) + sum(i.points for i in ctx.tampering.indicators))
        return DetectorResult(
            document_type=self.document_type,
            fields=detected,
            checks=checks,
            risk_score=local_score,
            verdict=compute_verdict_from_score(local_score),
            missing_fields=missing,
        )


class BankStatementDetector(BaseDocumentDetector):
    document_type = "Bank Statement"

    def score_match(self, full_text: str, doc: LoadedDocument) -> float:
        low = full_text.lower()
        hits = 0.0
        for kw in (
            "bank statement", "account statement", "statement of account",
            "opening balance", "closing balance", "available balance",
            "withdrawal", "deposit", "debit", "credit", "ifsc", "micr", "cif", "branch",
        ):
            if kw in low:
                hits += 1.6
        # Dense currency-decimal transaction rows strongly indicate bank statement ledger
        tx_rows = len(re.findall(r"\b\d{2}[/-]\d{2}[/-]\d{2,4}\b.*[0-9,]+\.\d{2}", full_text))
        if tx_rows >= 3:
            hits += 3.0
        return hits

    def validate(self, ctx: DetectorContext) -> DetectorResult:
        text = ctx.fields.raw_text or ""
        checks: List[ConsistencyCheckResult] = []

        # Bank-specific regex extraction (independent of invoice template!)
        bank_m = re.search(
            r"([A-Z][A-Za-z&\s]{2,40}?(?:BANK|LIMITED|LTD))",
            text,
            re.IGNORECASE,
        )
        acc_m = re.search(
            r"(?:a/c|acct|account)\s*(?:no|number|#)?[:\s\-]*([X*\d]{6,18})",
            text,
            re.IGNORECASE,
        )
        ifsc_m = re.search(r"\b([A-Z]{4}0[A-Z0-9]{6})\b", text.upper())
        pan_m = re.search(r"\b([A-Z]{5}\d{4}[A-Z])\b", text.upper())
        period_m = re.search(
            r"(?:statement\s*period|from)[:\s]*(\d{2}[/-]\d{2}[/-]\d{2,4})\s*(?:to|-)\s*(\d{2}[/-]\d{2}[/-]\d{2,4})",
            text,
            re.IGNORECASE,
        )
        open_m = re.search(r"opening\s*balance[:\s₹rs.]*([0-9,]+\.\d{2})", text, re.IGNORECASE)
        close_m = re.search(r"closing\s*balance[:\s₹rs.]*([0-9,]+\.\d{2})", text, re.IGNORECASE)
        tot_cr_m = re.search(r"total\s*(?:credits?|deposits?)[:\s₹rs.]*([0-9,]+\.\d{2})", text, re.IGNORECASE)
        tot_dr_m = re.search(r"total\s*(?:debits?|withdrawals?)[:\s₹rs.]*([0-9,]+\.\d{2})", text, re.IGNORECASE)

        if ifsc_m:
            ok_ifsc, ifsc_msg = validate_ifsc(ifsc_m.group(1))
            checks.append(
                ConsistencyCheckResult(
                    check_name="Bank IFSC Code Validation",
                    status="pass" if ok_ifsc else "fail",
                    scope="Financial Identifier",
                    severity="Low" if ok_ifsc else "Medium",
                    details=f"{ifsc_m.group(1)}: {ifsc_msg}",
                    points=0 if ok_ifsc else 12,
                )
            )

        pan_masked = mask_sensitive_id(pan_m.group(1), visible_tail=3) if pan_m else None
        if pan_m:
            ok_pan, pan_msg, _ = validate_pan_format(pan_m.group(1))
            checks.append(
                ConsistencyCheckResult(
                    check_name="Account Holder PAN Validation",
                    status="pass" if ok_pan else "fail",
                    scope="Financial Identifier",
                    severity="Low" if ok_pan else "Medium",
                    details=f"Masked PAN {pan_masked}: {pan_msg}",
                    points=0 if ok_pan else 14,
                )
            )

        # Row-by-row running balance check
        row_mismatches: List[str] = []
        parsed_rows: List[Tuple[float, float, float]] = []
        for line in text.splitlines():
            nums = re.findall(r"(?<![A-Za-z])([0-9][0-9,]*\.\d{2})\b", line)
            if len(nums) >= 2:
                vals = [float(n.replace(",", "")) for n in nums]
                bal = vals[-1]
                if len(vals) >= 3:
                    parsed_rows.append((vals[-3], vals[-2], bal))
                else:
                    amt = vals[-2]
                    cr_explicit = bool(re.search(r"\b(cr|credit|credited|deposit|refund)\b", line, re.IGNORECASE))
                    dr_explicit = bool(re.search(r"\b(dr|debit|debited|withdrawal|withdraw)\b", line, re.IGNORECASE))
                    if cr_explicit and not dr_explicit:
                        parsed_rows.append((0.0, amt, bal))
                    elif dr_explicit and not cr_explicit:
                        parsed_rows.append((amt, 0.0, bal))
                    else:
                        is_cr = bool(re.search(r"\b(by|neft\s*in|imps\s*in)\b", line, re.IGNORECASE))
                        is_dr = bool(re.search(r"\b(to|upi|pos|atm|chq)\b", line, re.IGNORECASE))
                        if is_cr and not is_dr:
                            parsed_rows.append((0.0, amt, bal))
                        elif is_dr and not is_cr:
                            parsed_rows.append((amt, 0.0, bal))
                        else:
                            parsed_rows.append((amt, amt, bal))

        for idx in range(1, len(parsed_rows)):
            prev_bal = parsed_rows[idx - 1][2]
            dr, cr, curr_bal = parsed_rows[idx]
            if abs(dr - cr) < 1e-6 and dr > 0:
                ok_row = abs((prev_bal + cr) - curr_bal) <= 0.5 or abs((prev_bal - dr) - curr_bal) <= 0.5
            else:
                ok_row = abs((prev_bal + cr - dr) - curr_bal) <= 0.5
            if not ok_row:
                row_mismatches.append(f"row {idx + 1}: prev={prev_bal:.2f}, curr={curr_bal:.2f}")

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
                        details=f"Verified running balance arithmetic across {len(parsed_rows)} parsed transaction rows.",
                        points=0,
                    )
                )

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
                        details=f"Computed closing {expected_cl:,.2f} conflicts with printed closing {cl:,.2f}.",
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
                        details=f"Statement summary reconciles cleanly (Closing = {cl:,.2f}).",
                        points=0,
                    )
                )

        # Chronological transaction dates
        tx_dates = [d for m in re.findall(r"\b(\d{2}[/-]\d{2}[/-]\d{4})\b", text) if (d := parse_date_flexible(m))]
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
                        details="Statement transaction dates appear out of order.",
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
                        details=f"Verified chronological ordering across {len(tx_dates)} transaction dates.",
                        points=0,
                    )
                )

        raw_map = {
            "bank_name": ctx.fields.bank_name or (bank_m.group(1).strip() if bank_m else None),
            "account_masked": ctx.fields.bank_account_masked or (mask_sensitive_id(acc_m.group(1)) if acc_m else None),
            "ifsc_code": ifsc_m.group(1) if ifsc_m else ctx.fields.bank_ifsc,
            "pan_masked": pan_masked,
            "period": f"{period_m.group(1)} to {period_m.group(2)}" if period_m else ctx.fields.invoice_date,
            "opening_balance": open_m.group(1) if open_m else None,
            "closing_balance": close_m.group(1) if close_m else None,
            "tx_rows": str(len(parsed_rows)) if parsed_rows else None,
        }
        expected = [
            ("bank_name", "Bank / Institution"),
            ("account_masked", "Account Number (Masked)"),
            ("ifsc_code", "IFSC Code"),
            ("pan_masked", "PAN (Masked)"),
            ("period", "Statement Period"),
            ("opening_balance", "Opening Balance"),
            ("closing_balance", "Closing Balance"),
            ("tx_rows", "Transactions Parsed"),
        ]
        detected, missing = prune_and_track_fields(raw_map, expected)
        local_score = min(100, sum(c.points for c in checks) + sum(i.points for i in ctx.tampering.indicators))
        return DetectorResult(
            document_type=self.document_type,
            fields=detected,
            checks=checks,
            risk_score=local_score,
            verdict=compute_verdict_from_score(local_score),
            missing_fields=missing,
        )


class SalarySlipDetector(BaseDocumentDetector):
    document_type = "Salary Slip / Payslip"

    def score_match(self, full_text: str, doc: LoadedDocument) -> float:
        low = full_text.lower()
        hits = 0.0
        for kw in (
            "salary slip", "payslip", "pay slip", "net pay", "gross pay", "gross earnings",
            "basic pay", "hra", "provident fund", "pf no", "uan", "tds", "total deductions",
            "employee id", "designation", "pay period",
        ):
            if kw in low:
                hits += 1.7
        return hits

    def validate(self, ctx: DetectorContext) -> DetectorResult:
        text = ctx.fields.raw_text or ""
        checks: List[ConsistencyCheckResult] = []

        emp_m = re.search(r"(?:employee\s*name|name)[:\s]*([A-Za-z][A-Za-z\s.]{2,40})", text, re.IGNORECASE)
        period_m = re.search(r"(?:pay\s*period|month|for\s*the\s*month)[:\s]*([A-Za-z0-9\s\-/]{3,28})", text, re.IGNORECASE)
        pan_m = re.search(r"\b([A-Z]{5}\d{4}[A-Z])\b", text.upper())
        uan_m = re.search(r"(?:uan|pf)[:\s#-]*(\d{10,14})", text, re.IGNORECASE)
        gross_m = re.search(r"gross\s*(?:pay|salary|earnings)[:\s₹rs.]*([0-9,]+(?:\.\d{1,2})?)", text, re.IGNORECASE)
        ded_m = re.search(r"(?:total\s*)?deductions?[:\s₹rs.]*([0-9,]+(?:\.\d{1,2})?)", text, re.IGNORECASE)
        net_m = re.search(r"net\s*(?:pay|salary|payable)[:\s₹rs.]*([0-9,]+(?:\.\d{1,2})?)", text, re.IGNORECASE)

        if pan_m:
            ok_pan, pan_msg, _ = validate_pan_format(pan_m.group(1))
            checks.append(
                ConsistencyCheckResult(
                    check_name="Employee PAN Validation",
                    status="pass" if ok_pan else "fail",
                    scope="Payroll Identifier",
                    severity="Low" if ok_pan else "Medium",
                    details=f"Masked PAN {mask_sensitive_id(pan_m.group(1), 3)}: {pan_msg}",
                    points=0 if ok_pan else 14,
                )
            )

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
                        details=f"Computed Net Pay ({gross - ded:,.2f}) mismatches printed Net Pay ({net:,.2f}).",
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
                        details=f"Gross ({gross:,.2f}) - Deductions ({ded:,.2f}) = Net Pay ({net:,.2f}).",
                        points=0,
                    )
                )
        else:
            checks.append(
                ConsistencyCheckResult(
                    check_name="Payroll Earnings & Net Pay Summary",
                    status="warning",
                    scope="Payroll Arithmetic",
                    severity="Low",
                    details="Could not extract all three summary totals (Gross, Deductions, Net Pay).",
                    points=8,
                )
            )

        raw_map = {
            "employer": ctx.fields.company_name,
            "employee": emp_m.group(1).strip() if emp_m else None,
            "pay_period": period_m.group(1).strip() if period_m else ctx.fields.invoice_date,
            "pan_masked": mask_sensitive_id(pan_m.group(1), 3) if pan_m else None,
            "uan_masked": mask_sensitive_id(uan_m.group(1), 4) if uan_m else None,
            "gross": gross_m.group(1) if gross_m else None,
            "deductions": ded_m.group(1) if ded_m else None,
            "net_pay": net_m.group(1) if net_m else None,
        }
        expected = [
            ("employer", "Employer"),
            ("employee", "Employee"),
            ("pay_period", "Pay Period"),
            ("pan_masked", "PAN (Masked)"),
            ("uan_masked", "UAN (Masked)"),
            ("gross", "Gross Earnings"),
            ("deductions", "Total Deductions"),
            ("net_pay", "Net Pay"),
        ]
        detected, missing = prune_and_track_fields(raw_map, expected)
        local_score = min(100, sum(c.points for c in checks) + sum(i.points for i in ctx.tampering.indicators))
        return DetectorResult(
            document_type=self.document_type,
            fields=detected,
            checks=checks,
            risk_score=local_score,
            verdict=compute_verdict_from_score(local_score),
            missing_fields=missing,
        )

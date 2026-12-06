"""Deterministic format, checksum, and PII-masking validators for Indian and financial documents."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple


# Verhoeff tables for official 12-digit Aadhaar checksum verification
_VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)

PAN_HOLDER_TYPES: Dict[str, str] = {
    "P": "Individual",
    "C": "Company",
    "H": "Hindu Undivided Family (HUF)",
    "F": "Firm / Partnership",
    "A": "Association of Persons (AOP)",
    "T": "Trust",
    "B": "Body of Individuals (BOI)",
    "L": "Local Authority",
    "J": "Artificial Juridical Person",
    "G": "Government",
}

KNOWN_PSP_HANDLES = {
    "okicici", "okaxis", "oksbi", "okhdfcbank", "ybl", "ibl", "axl",
    "paytm", "ptyes", "ptaxis", "pthdfc", "ptsbi", "apl", "rapl",
    "upi", "icici", "sbi", "hdfcbank", "axisbank", "kotak", "indus",
    "jupiteraxis", "fampay", "freecharge", "ikwik", "pingpay", "barodampay",
    "cnrb", "mahb", "pnb", "boi", "unionbank", "federal", "idbi", "yesbank",
    "slice", "naviaxis", "postbank", "airtel", "jio", "waicici", "wahdfcbank",
    "wasbi", "waaxis", "bajaj", "cred", "superyes", "kbl",
}

INDIAN_RTO_STATES = {
    "AN", "AP", "AR", "AS", "BR", "CG", "CH", "DD", "DL", "DN", "GA", "GJ",
    "HP", "HR", "JH", "JK", "KA", "KL", "LA", "LD", "MH", "ML", "MN", "MP",
    "MZ", "NL", "OD", "OR", "PB", "PY", "RJ", "SK", "TN", "TR", "TS", "UK",
    "UA", "UP", "WB",
}


def validate_aadhaar_verhoeff(raw_number: str) -> Tuple[bool, str]:
    """Validate 12-digit Aadhaar format and Verhoeff check digit."""
    digits = re.sub(r"[\s\-]+", "", raw_number or "")
    if not re.fullmatch(r"\d{12}", digits):
        return False, "Aadhaar must contain exactly 12 digits."
    if digits[0] in ("0", "1"):
        return False, "Valid Aadhaar numbers cannot start with 0 or 1."
    c = 0
    for idx, ch in enumerate(reversed(digits)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[idx % 8][int(ch)]]
    if c != 0:
        return False, "Aadhaar failed official Verhoeff checksum validation."
    return True, "Valid 12-digit Aadhaar (Verhoeff checksum passed)."


def validate_pan_format(raw_pan: str) -> Tuple[bool, str, Optional[str]]:
    """Validate Indian PAN `[A-Z]{5}[0-9]{4}[A-Z]` and inspect 4th-character holder type."""
    pan = re.sub(r"\s+", "", (raw_pan or "").upper())
    if not re.fullmatch(r"[A-Z]{5}[0-9]{4}[A-Z]", pan):
        return False, "PAN does not match required pattern [A-Z]{5}[0-9]{4}[A-Z].", None
    holder_code = pan[3]
    holder_label = PAN_HOLDER_TYPES.get(holder_code)
    if not holder_label:
        return False, f"Invalid PAN 4th character '{holder_code}' (unknown holder category).", None
    return True, f"Valid PAN format ({holder_label}).", holder_label


def validate_driving_licence(raw_dl: str) -> Tuple[bool, str]:
    """Validate Indian Driving Licence `<STATE2><RTO2><YEAR4><7DIGITS>` format."""
    cleaned = re.sub(r"[\s\-/]+", "", (raw_dl or "").upper())
    match = re.fullmatch(r"([A-Z]{2})(\d{2})(\d{4})(\d{7})", cleaned)
    if not match:
        return False, "Driving Licence does not match standard SS-RR-YYYY-NNNNNNN format."
    state, _rto, year_s, _num = match.groups()
    if state not in INDIAN_RTO_STATES:
        return False, f"Unrecognized Indian state code '{state}' in Driving Licence."
    year = int(year_s)
    if year < 1950 or year > datetime.now(timezone.utc).year + 1:
        return False, f"Implausible issue year '{year}' in Driving Licence."
    return True, f"Valid Driving Licence format ({state}, issued {year})."


def validate_upi_vpa(vpa: str) -> Tuple[bool, str]:
    """Validate UPI Virtual Payment Address and check known NPCI/PSP handles."""
    cand = (vpa or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9.\-_]{2,64}@[a-z0-9]{2,24}", cand):
        return False, "VPA does not conform to handle@psp syntax."
    handle = cand.split("@", 1)[1]
    if handle in KNOWN_PSP_HANDLES:
        return True, f"Verified known NPCI/PSP handle '@{handle}'."
    return False, f"Unrecognized or uncommon UPI PSP handle '@{handle}'."


def validate_upi_utr(utr: str) -> Tuple[bool, str]:
    """Validate 12-digit UPI Transaction Reference / RRN."""
    digits = re.sub(r"\s+", "", utr or "")
    if not re.fullmatch(r"\d{12}", digits):
        return False, "UPI UTR/Ref ID must be exactly 12 digits."
    if len(set(digits)) <= 2:
        return False, "UPI UTR contains suspicious repeated-digit pattern."
    return True, "Valid 12-digit UPI UTR / RRN format."


def validate_ifsc(ifsc: str) -> Tuple[bool, str]:
    """Validate Indian IFSC code `[A-Z]{4}0[A-Z0-9]{6}`."""
    code = re.sub(r"\s+", "", (ifsc or "").upper())
    if not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", code):
        return False, "IFSC must match [A-Z]{4}0[A-Z0-9]{6}."
    return True, f"Valid IFSC structure ({code[:4]})."


def mask_sensitive_id(value: Optional[str], visible_tail: int = 4) -> Optional[str]:
    """Mask Aadhaar, PAN, or account identifiers for strict PII protection."""
    if not value:
        return None
    s = re.sub(r"\s+", "", str(value))
    if len(s) <= visible_tail:
        return "*" * len(s)
    return ("*" * max(4, len(s) - visible_tail)) + s[-visible_tail:]


def parse_date_flexible(raw: Optional[str]) -> Optional[datetime]:
    """Parse common Indian and ISO document date formats."""
    if not raw:
        return None
    cleaned = re.sub(r"\s+", " ", raw.strip()).replace(",", "")
    for fmt in (
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d.%m.%Y",
        "%Y-%m-%d",
        "%d %b %Y",
        "%d %B %Y",
        "%b %d %Y",
        "%d/%m/%y",
        "%d-%m-%y",
    ):
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
    return None


_NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_SCALES = {"hundred": 100, "thousand": 1000, "lakh": 100000, "lakhs": 100000, "crore": 10000000}


def parse_english_amount_words(text: str) -> Optional[float]:
    """Best-effort parser for English/INR amount in words (e.g. 'Rupees One Thousand Five Hundred Only')."""
    if not text:
        return None
    tokens = re.findall(r"[a-z]+", text.lower())
    if not tokens:
        return None
    total = 0
    current = 0
    matched_any = False
    for tok in tokens:
        if tok in _NUM_WORDS:
            current += _NUM_WORDS[tok]
            matched_any = True
        elif tok == "hundred" and current > 0:
            current *= 100
            matched_any = True
        elif tok in ("thousand", "lakh", "lakhs", "crore"):
            total += (current or 1) * _SCALES[tok]
            current = 0
            matched_any = True
    if not matched_any:
        return None
    return float(total + current)

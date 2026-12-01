"""Configuration constants, thresholds, document types, and disclaimers for DocuShield AI."""

APP_TITLE = "DocuShield AI – Defensive Document Forensics"
APP_VERSION = "2.0.0"

DOCUMENT_TYPES = [
    "Auto-detect",
    "Business Invoice",
    "GST Registration Certificate",
    "Payment / UPI Screenshot",
    "Marksheet / Academic Transcript",
    "Government ID (Aadhaar / PAN / DL)",
    "Bank Statement / Salary Slip",
    "Supplier / Vendor Document",
]

ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}
MAX_FILE_SIZE_MB = 15
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
MAX_PDF_PAGES = 10

SHORT_DISCLAIMER = (
    "Disclaimer: DocuShield AI highlights heuristic visual, structural, and rule-based anomalies for human review. "
    "Findings indicate likelihood rather than conclusive legal proof of forgery."
)

FORENSIC_DISCLAIMER = (
    "IMPORTANT FORENSIC & ACADEMIC DISCLAIMER: Error Level Analysis (ELA), local noise variance, ORB copy-move "
    "matching, font/alignment checks, and PDF metadata inspections highlight anomalies that warrant human review. "
    "Benign scanning, compression, or re-saving can trigger visual artifacts. The 0-100 Risk Score is a rule-weighted "
    "heuristic index (0-30 Likely Authentic, 31-65 Needs Review, 66-100 Likely Suspicious). Checksums (GSTIN Mod-36, "
    "Aadhaar Verhoeff, PAN/IFSC/UPI patterns) validate local syntax only and do not query live government or bank servers."
)

# Risk thresholds: 0-30 Authentic, 31-65 Needs Review, 66-100 Suspicious
RISK_LOW_MAX = 30
RISK_MEDIUM_MAX = 65

# GST valid slabs in India (%)
VALID_GST_RATES = {0.0, 0.25, 3.0, 5.0, 12.0, 18.0, 28.0}

# Valid Indian State / UT Codes (01 to 38 + 97 Other Territory + 99 Centre Jurisdiction)
VALID_GST_STATE_CODES = {f"{i:02d}" for i in range(1, 39)} | {"97", "99"}

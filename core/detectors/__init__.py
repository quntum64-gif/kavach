"""Pluggable document verification detectors and registry."""

from core.detectors.base import (
    BaseDocumentDetector,
    DetectorContext,
    DetectorRegistry,
    DetectorResult,
    detector_registry,
)
from core.detectors.government_id import GovernmentIDDetector
from core.detectors.invoice_bank import BankStatementDetector, InvoiceDetector, SalarySlipDetector
from core.detectors.marksheet import MarksheetDetector
from core.detectors.upi_screenshot import UPIScreenshotDetector

# Register all built-in detectors cleanly
detector_registry.register(UPIScreenshotDetector())
detector_registry.register(MarksheetDetector())
detector_registry.register(GovernmentIDDetector())
detector_registry.register(SalarySlipDetector())
detector_registry.register(BankStatementDetector())
detector_registry.register(InvoiceDetector())

__all__ = [
    "BaseDocumentDetector",
    "ClassificationResult",
    "DetectorContext",
    "DetectorRegistry",
    "DetectorResult",
    "detector_registry",
    "UPIScreenshotDetector",
    "MarksheetDetector",
    "GovernmentIDDetector",
    "SalarySlipDetector",
    "BankStatementDetector",
    "InvoiceDetector",
]

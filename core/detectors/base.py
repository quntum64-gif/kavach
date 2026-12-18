"""Base detector interface, automatic document classification, and pluggable registry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from core.consistency_checker import ConsistencyCheckResult
from core.document_loader import LoadedDocument
from core.ocr_extractor import ExtractedFields, OCRToken
from core.tampering_detector import TamperingReport


@dataclass
class DetectorContext:
    """Inputs supplied to each pluggable document detector."""

    doc: LoadedDocument
    fields: ExtractedFields
    tampering: TamperingReport
    requested_type: str
    sha256_hash: str
    perceptual_dhash: str
    duplicate_records: List[Dict[str, Any]] = field(default_factory=list)
    utr_duplicates: List[Dict[str, Any]] = field(default_factory=list)
    similar_hash_records: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class DetectorResult:
    """Standardized output contract returned by every pluggable detector."""

    document_type: str
    fields: Dict[str, Any]
    checks: List[ConsistencyCheckResult]
    risk_score: int
    verdict: str
    missing_fields: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "document_type": self.document_type,
            "fields": self.fields,
            "checks": [c.to_dict() for c in self.checks],
            "risk_score": self.risk_score,
            "verdict": self.verdict,
            "missing_fields": self.missing_fields,
        }


@dataclass
class ClassificationResult:
    """Confidence-scored automatic document type classification."""

    predicted_type: str
    confidence: float  # 0.0 to 1.0
    is_unsure: bool
    runner_up: str
    scores: Dict[str, float]


def compute_verdict_from_score(score: int) -> str:
    """Calibrated likelihood wording aligned with defensive forensic best practices."""
    if score <= 30:
        return "Likely Authentic"
    if score <= 65:
        return "Needs Review"
    return "Likely Suspicious"


def prune_and_track_fields(
    raw_fields: Dict[str, Any], expected_keys: List[Tuple[str, str]]
) -> Tuple[Dict[str, Any], List[str]]:
    """Keep only detected non-empty fields; return missing field labels separately."""
    detected: Dict[str, Any] = {}
    missing: List[str] = []
    for key, label in expected_keys:
        val = raw_fields.get(key)
        if val not in (None, "", [], 0):
            detected[label] = val
        else:
            missing.append(label)
    return detected, missing


def check_bbox_font_uniformity(
    tokens: List[OCRToken],
    value_substrings: List[str],
    label: str,
) -> Optional[ConsistencyCheckResult]:
    """Compare OCR token heights for critical values vs peer numeric/body tokens on the same page."""
    if len(tokens) < 4 or not value_substrings:
        return None
    digit_heights = [
        max(1, t.bbox[3] - t.bbox[1])
        for t in tokens
        if t.text.strip().replace(".", "", 1).isdigit() and 1 <= len(t.text.strip()) <= 5
    ]
    heights = digit_heights if len(digit_heights) >= 4 else [
        max(1, t.bbox[3] - t.bbox[1]) for t in tokens if len(t.text.strip()) >= 2
    ]
    if len(heights) < 4:
        return None
    median_h = float(np.median(heights))
    anomalies: List[str] = []
    for tok in tokens:
        clean = tok.text.strip().lower()
        matched = any(
            (clean == sub.lower()) if sub.isdigit() else (sub.lower() in clean)
            for sub in value_substrings
            if sub
        )
        if matched:
            tok_h = max(1, tok.bbox[3] - tok.bbox[1])
            ratio = tok_h / max(1.0, median_h)
            if ratio < 0.62:
                anomalies.append(f"'{tok.text}' height {tok_h}px vs median {median_h:.0f}px")
    if anomalies:
        return ConsistencyCheckResult(
            check_name=f"{label} Font & Baseline Scale",
            status="warning",
            scope=label,
            severity="Medium",
            details=f"Abnormal glyph height relative to neighboring text: {'; '.join(anomalies[:3])}.",
            points=10,
        )
    return ConsistencyCheckResult(
        check_name=f"{label} Font & Baseline Scale",
        status="pass",
        scope=label,
        severity="Low",
        details="Critical numeric/ID token sizes align consistently with nearby text lines.",
        points=0,
    )


def check_localized_ela_around_tokens(
    doc: LoadedDocument,
    tokens: List[OCRToken],
    substrings: List[str],
    label: str,
) -> Optional[ConsistencyCheckResult]:
    """Compare JPEG Error Level Analysis intensity inside critical token bboxes vs page background."""
    if not doc.pages or not tokens or not substrings:
        return None
    # Native vector PDFs render synthetic crisp glyphs over seals/watermarks; structural font/overlay checks apply instead
    if doc.is_pdf and len(getattr(doc.pages[0], "text_spans", []) or []) >= 15:
        return None
    img = doc.pages[0].image_rgb
    if img is None or img.size == 0:
        return None
    try:
        import io
        from PIL import Image

        pil = Image.fromarray(img)
        h_orig, w_orig = img.shape[:2]
        sc = 1.0
        if max(h_orig, w_orig) > 420:
            sc = 420.0 / float(max(h_orig, w_orig))
            pil_small = pil.resize((max(1, int(w_orig * sc)), max(1, int(h_orig * sc))), Image.Resampling.BILINEAR)
        else:
            pil_small = pil
        buf = io.BytesIO()
        pil_small.save(buf, format="JPEG", quality=90)
        buf.seek(0)
        base_arr = np.asarray(pil_small, dtype=np.float32)
        comp = np.asarray(Image.open(buf).convert("RGB"), dtype=np.float32)
        diff = np.mean(np.abs(base_arr - comp), axis=2)
        global_mean = float(np.mean(diff))
        global_std = float(np.std(diff)) + 1e-5

        h_img, w_img = diff.shape[:2]
        suspicious_regions: List[str] = []
        checked = 0
        for tok in tokens:
            t_clean = tok.text.strip()
            matched = False
            for sub in substrings:
                if not sub:
                    continue
                if sub.isdigit() and t_clean == sub:
                    matched = True
                    break
                if len(sub) >= 3 and sub.lower() in t_clean.lower():
                    matched = True
                    break
            if not matched:
                continue
            x1, y1, x2, y2 = tok.bbox
            x1 = max(0, min(w_img - 1, int(x1 * sc)))
            x2 = max(x1 + 1, min(w_img, int(x2 * sc)))
            y1 = max(0, min(h_img - 1, int(y1 * sc)))
            y2 = max(y1 + 1, min(h_img, int(y2 * sc)))
            patch = diff[y1:y2, x1:x2]
            if patch.size == 0:
                continue
            checked += 1
            z = (float(np.mean(patch)) - global_mean) / global_std
            if z > 3.4:
                suspicious_regions.append(f"'{tok.text}' (ELA z={z:.2f})")

        if checked == 0:
            return None
        if suspicious_regions:
            return ConsistencyCheckResult(
                check_name=f"{label} Localized ELA Integrity",
                status="warning",
                scope=label,
                severity="Low",
                details=(
                    "Localized compression residual variance around key fields (weak pixel signal; verify against content math): "
                    + ", ".join(suspicious_regions[:3])
                ),
                points=8,
            )
        return ConsistencyCheckResult(
            check_name=f"{label} Localized ELA Integrity",
            status="pass",
            scope=label,
            severity="Low",
            details="Compression error levels around critical fields match the surrounding document surface.",
            points=0,
        )
    except Exception:
        return None


class BaseDocumentDetector(ABC):
    """Abstract contract for pluggable document verification detectors."""

    document_type: str = "Generic Document"
    keywords: Tuple[str, ...] = ()

    @abstractmethod
    def score_match(self, full_text: str, doc: LoadedDocument) -> float:
        """Return confidence score >= 0 indicating how strongly text & layout match this document type."""

    @abstractmethod
    def validate(self, ctx: DetectorContext) -> DetectorResult:
        """Run domain-specific field extraction and verification checks."""


class DetectorRegistry:
    """Registry supporting explicit selection and confidence-scored automatic classification."""

    def __init__(self) -> None:
        self._detectors: Dict[str, BaseDocumentDetector] = {}

    def register(self, detector: BaseDocumentDetector) -> None:
        self._detectors[detector.document_type] = detector

    def list_types(self) -> List[str]:
        return list(self._detectors.keys())

    def get(self, document_type: str) -> Optional[BaseDocumentDetector]:
        if document_type in self._detectors:
            return self._detectors[document_type]
        alias_map = {
            "Bank Statement": "Bank Statement",
            "Bank Statement / Salary Slip": "Bank Statement",
            "Salary Slip": "Salary Slip / Payslip",
            "Salary Slip / Payslip": "Salary Slip / Payslip",
            "Business Invoice / Tax Receipt": "Business Invoice",
            "Business Invoice / Receipt": "Business Invoice",
            "Business Invoice": "Business Invoice",
            "Invoice": "Business Invoice",
            "GST Registration Certificate": "Business Invoice",
            "Supplier / Vendor Document": "Business Invoice",
            "Payment Receipt": "Payment / UPI Screenshot",
            "UPI Payment": "Payment / UPI Screenshot",
            "Payment / UPI Screenshot": "Payment / UPI Screenshot",
            "Identity / KYC Document": "Government ID (Aadhaar / PAN / DL)",
            "ID": "Government ID (Aadhaar / PAN / DL)",
            "Academic Certificate / Transcript": "Marksheet / Academic Transcript",
            "Marksheet": "Marksheet / Academic Transcript",
            "Generic Business Document": "Business Invoice",
        }
        mapped = alias_map.get(document_type)
        if mapped:
            return self._detectors.get(mapped)
        return None

    def classify(self, full_text: str, doc: LoadedDocument) -> ClassificationResult:
        """Score every registered detector using keywords, layout, and regex field presence."""
        scores: Dict[str, float] = {}
        for doc_type, detector in self._detectors.items():
            scores[doc_type] = round(max(0.0, float(detector.score_match(full_text or "", doc))), 2)

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        if not ranked:
            return ClassificationResult("Business Invoice", 0.5, True, "Bank Statement", {})

        best_type, best_score = ranked[0]
        runner_up = ranked[1][0] if len(ranked) > 1 else best_type
        second_score = ranked[1][1] if len(ranked) > 1 else 0.0
        if best_score < 1.5:
            return ClassificationResult(
                predicted_type="General / Unknown Document",
                confidence=0.35,
                is_unsure=True,
                runner_up=best_type,
                scores=scores,
            )
        total_score = sum(s for _, s in ranked) + 1e-6
        confidence = min(0.99, round(best_score / total_score, 2)) if best_score > 0 else 0.25
        margin = best_score - second_score
        is_unsure = best_score < 2.2 or margin < 0.85

        return ClassificationResult(
            predicted_type=best_type,
            confidence=confidence,
            is_unsure=is_unsure,
            runner_up=runner_up,
            scores=scores,
        )

    def auto_detect(self, full_text: str, doc: LoadedDocument) -> str:
        """Return highest-scoring registered document type."""
        return self.classify(full_text, doc).predicted_type


detector_registry = DetectorRegistry()

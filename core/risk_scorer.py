"""Transparent, explainable heuristic risk scoring (0-100)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from core.config import RISK_LOW_MAX, RISK_MEDIUM_MAX
from core.consistency_checker import ConsistencyCheckResult
from core.tampering_detector import TamperingIndicator


@dataclass
class RiskFactor:
    factor: str
    source: str  # "Visual/Structural Forensics" or "Consistency Verification"
    severity: str
    points: int
    rationale: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "factor": self.factor,
            "source": self.source,
            "severity": self.severity,
            "points": self.points,
            "rationale": self.rationale,
        }


@dataclass
class RiskAssessment:
    score: int  # 0 to 100
    level: str  # "Low Risk", "Medium Risk", "High Risk"
    color_hex: str
    summary: str
    factors: List[RiskFactor] = field(default_factory=list)
    verdict: str = "Likely Authentic"  # "Likely Authentic", "Needs Review", "Likely Suspicious", "Cannot Determine"
    confidence: int = 85  # 0 to 100


_NOISY_PIXEL_CATEGORIES = frozenset(
    {
        "Compression Anomaly (ELA)",
        "Noise Floor Anomaly",
        "Typography / Alignment",
    }
)

RISK_WEIGHT_TABLE: List[Dict[str, Any]] = [
    {"signal": "Specimen / Invalid Watermark", "base_points": 65, "tier": "High"},
    {"signal": "Near-Duplicate Altered Document Replay", "base_points": 44, "tier": "High"},
    {"signal": "Cross-Page ID / Arithmetic Mismatch", "base_points": "22–45", "tier": "High"},
    {"signal": "PDF Raster / Whiteout Overlay or Font Mismatch", "base_points": "18–24", "tier": "High"},
    {"signal": "Incremental PDF Saves / Editing Software Metadata", "base_points": "16–28", "tier": "Medium/High"},
    {"signal": "Numeric Token Multi-Cue Tamper (Whiteout/Ink/Sharpness)", "base_points": "18–26", "tier": "Medium/High"},
    {"signal": "Localized ELA / Noise Anomaly (Uncorroborated Weak Signal)", "base_points": "4–8", "tier": "Low"},
]


def compute_risk_score(
    indicators: List[TamperingIndicator],
    checks: List[ConsistencyCheckResult],
    source_classification: str = "",
    insufficient_evidence: bool = False,
) -> RiskAssessment:
    """Aggregate heuristic points from tampering indicators and consistency failures with multi-signal calibration."""
    has_rule_fail = any(
        (c.status or "").strip().lower() == "fail" and "ela" not in (c.check_name or "").lower()
        for c in checks
    )
    verified_math_pass = any(
        (c.status or "").strip().lower() == "pass"
        and any(k in c.check_name for k in ("Arithmetic", "Consistency", "Balance", "Line-Item", "Tax"))
        for c in checks
    )
    has_structural_hit = any(
        ind.points > 0 and ind.category not in _NOISY_PIXEL_CATEGORIES for ind in indicators
    )
    is_recompressed_raster = source_classification in (
        "Screenshot / Re-compressed Image",
        "Camera Photo / Raster Scan",
    )
    downgrade_noisy_pixels = bool(
        is_recompressed_raster and not has_rule_fail and not has_structural_hit and verified_math_pass
    )

    factors: List[RiskFactor] = []

    for ind in indicators:
        if ind.points > 0:
            pts = ind.points
            sev = ind.severity
            desc = ind.description
            if downgrade_noisy_pixels and ind.category in _NOISY_PIXEL_CATEGORIES:
                pts = min(pts, 4)
                sev = "Low"
                desc = f"{desc} [Downgraded: {source_classification}; content math & rules verified ✓]"
            factors.append(
                RiskFactor(
                    factor=f"[{ind.id}] {ind.title}",
                    source="Visual/Structural Forensics",
                    severity=sev,
                    points=pts,
                    rationale=desc,
                )
            )

    for chk in checks:
        if chk.points > 0:
            pts = chk.points
            sev = chk.severity
            details = chk.details
            if downgrade_noisy_pixels and "ELA" in chk.check_name:
                pts = min(pts, 4)
                sev = "Low"
                details = f"{details} [Downgraded: {source_classification}; pixel variance alone unreliable]"
            factors.append(
                RiskFactor(
                    factor=chk.check_name,
                    source="Consistency Verification",
                    severity=sev,
                    points=pts,
                    rationale=details,
                )
            )

    raw_total = sum(f.points for f in factors)
    if downgrade_noisy_pixels:
        raw_total = min(raw_total, 16)
    score = max(0, min(100, int(round(raw_total))))

    if insufficient_evidence and score == 0:
        return RiskAssessment(
            score=0,
            level="Low Risk",
            color_hex="#60A5FA",
            summary="Cannot Determine: insufficient readable text or visual tampering evidence extracted; manual verification recommended.",
            factors=factors,
            verdict="Cannot Determine",
            confidence=25,
        )

    if score <= RISK_LOW_MAX:
        level = "Low Risk"
        verdict = "Likely Authentic"
        color_hex = "#22C55E"
        confidence = min(98, max(70, 96 - score))
        summary = (
            "Likely authentic: no significant tampering or structural anomalies detected. Standard verification still applies."
        )
    elif score <= RISK_MEDIUM_MAX:
        level = "Medium Risk"
        verdict = "Needs Review"
        color_hex = "#F59E0B"
        confidence = min(90, max(55, 50 + score // 2))
        summary = (
            "Needs manual review: moderate visual, metadata, or field consistency anomalies were detected."
        )
    else:
        level = "High Risk"
        verdict = "Likely Suspicious"
        color_hex = "#EF4444"
        confidence = min(99, max(78, 30 + int(score * 0.7)))
        summary = (
            "Likely suspicious: multiple high-weight forensic or arithmetic anomalies detected. Escalate before approval."
        )

    return RiskAssessment(
        score=score,
        level=level,
        color_hex=color_hex,
        summary=summary,
        factors=factors,
        verdict=verdict,
        confidence=confidence,
    )

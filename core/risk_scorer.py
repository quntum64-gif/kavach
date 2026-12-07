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
    verdict: str = "Likely Authentic"  # "Likely Authentic", "Needs Review", "Likely Suspicious"


def compute_risk_score(
    indicators: List[TamperingIndicator],
    checks: List[ConsistencyCheckResult],
    low_max: int = RISK_LOW_MAX,
    medium_max: int = RISK_MEDIUM_MAX,
) -> RiskAssessment:
    """Aggregate heuristic points from tampering indicators and consistency failures."""
    factors: List[RiskFactor] = []

    for ind in indicators:
        if ind.points > 0:
            factors.append(
                RiskFactor(
                    factor=f"[{ind.id}] {ind.title}",
                    source="Visual/Structural Forensics",
                    severity=ind.severity,
                    points=ind.points,
                    rationale=ind.description,
                )
            )

    for chk in checks:
        if chk.points > 0:
            factors.append(
                RiskFactor(
                    factor=chk.check_name,
                    source="Consistency Verification",
                    severity=chk.severity,
                    points=chk.points,
                    rationale=chk.details,
                )
            )

    raw_total = sum(f.points for f in factors)
    score = max(0, min(100, int(round(raw_total))))

    if score <= low_max:
        level = "Low Risk"
        verdict = "Likely Authentic"
        color_hex = "#22C55E"
        summary = (
            "Likely authentic: no significant tampering or structural anomalies detected. Standard verification still applies."
        )
    elif score <= medium_max:
        level = "Medium Risk"
        verdict = "Needs Review"
        color_hex = "#F59E0B"
        summary = (
            "Needs manual review: moderate visual, metadata, or field consistency anomalies were detected."
        )
    else:
        level = "High Risk"
        verdict = "Likely Suspicious"
        color_hex = "#EF4444"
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
    )

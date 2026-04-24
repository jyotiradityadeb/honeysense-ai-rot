
from typing import Dict, List


class RiskCoordinator:
    """Fuses agent scores into a single risk score [0,1]."""

    def __init__(self, weights: Dict[str, float] | None = None):
        self.weights = weights or {
            "touch": 0.35,
            "typing": 0.25,
            "appflow": 0.20,
            "honeypot": 0.20,
        }

    def fuse(self, scores: Dict[str, float]) -> float:
        total_w = sum(self.weights.values())
        risk = 0.0
        for k, w in self.weights.items():
            s = scores.get(k, 0.0)
            s = max(0.0, min(1.0, s))
            risk += w * s
        return min(1.0, risk / total_w if total_w else 0.0)

    def level(self, risk: float) -> str:
        if risk < 0.30:
            return "LOW"
        if risk < 0.55:
            return "MEDIUM"
        if risk < 0.80:
            return "HIGH"
        return "CRITICAL"

    def explain(self, scores: Dict[str, float]) -> List[str]:
        parts = []
        for k, v in sorted(scores.items(), key=lambda kv: kv[1], reverse=True):
            parts.append(f"{k}: {v:.2f}")
        return parts[:3]

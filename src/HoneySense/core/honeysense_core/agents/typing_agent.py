
from typing import Dict


class TypingAgent:
    """Deterministic typing anomaly scorer using cadence and jitter."""

    def __init__(self):
        self.iks = []  # inter-key intervals

    def update(self, key_event: Dict):
        if "dt" in key_event:
            self.iks.append(float(key_event["dt"]))
            self.iks = self.iks[-256:]

    def score(self) -> float:
        if not self.iks:
            return 0.14

        sample = self.iks[-64:]
        mean = sum(sample) / len(sample)
        var = sum((x - mean) ** 2 for x in sample) / len(sample)
        std = var ** 0.5

        # Human typing tends to have moderate jitter; bots often have near-constant intervals.
        cv = std / max(mean, 1e-6)  # coefficient of variation
        low_jitter = max(0.0, min(1.0, (0.12 - cv) / 0.12))

        # Extremely fast average cadence is suspicious for scripted key events.
        too_fast = max(0.0, min(1.0, (90.0 - mean) / 90.0))

        score = (0.6 * low_jitter) + (0.4 * too_fast)
        return max(0.05, min(1.0, score))

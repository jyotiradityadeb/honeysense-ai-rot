
from typing import Dict, List, Tuple


class TouchAgent:
    """Deterministic touch anomaly scorer based on repetition and movement profile."""

    def __init__(self):
        self.history: List[Tuple[float, float]] = []

    def update(self, touch_event: Dict):
        x = float(touch_event.get("x", 0.0))
        y = float(touch_event.get("y", 0.0))
        self.history.append((x, y))
        self.history = self.history[-128:]

    def score(self) -> float:
        n = len(self.history)
        if n < 5:
            return 0.12

        recent = self.history[-20:]
        # Quantize points into coarse buckets to measure click-pattern repetition.
        buckets = {(int(x // 24), int(y // 24)) for x, y in recent}
        unique_ratio = len(buckets) / len(recent)
        repeat_component = max(0.0, min(1.0, 1.0 - unique_ratio))

        # Track straight-line monotony: bots often move in rigid jumps.
        dx = []
        dy = []
        for i in range(1, len(recent)):
            dx.append(abs(recent[i][0] - recent[i - 1][0]))
            dy.append(abs(recent[i][1] - recent[i - 1][1]))

        avg_dx = sum(dx) / len(dx)
        avg_dy = sum(dy) / len(dy)
        movement_balance = min(avg_dx, avg_dy) / max(avg_dx, avg_dy, 1e-6)
        monotony_component = max(0.0, min(1.0, 1.0 - movement_balance))

        score = (0.7 * repeat_component) + (0.3 * monotony_component)
        return max(0.05, min(1.0, score))

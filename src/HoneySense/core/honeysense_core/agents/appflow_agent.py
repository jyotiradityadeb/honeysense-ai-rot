
from collections import deque


class AppFlowAgent:
    """App-flow anomaly scorer based on repetition and transition loops."""

    def __init__(self):
        self.flow = deque(maxlen=64)

    def update(self, app: str):
        self.flow.append(app)

    def score(self) -> float:
        if not self.flow:
            return 0.1

        n = len(self.flow)
        unique = len(set(self.flow))
        if n < 5:
            return 0.16

        unique_ratio = unique / n
        repeat_component = max(0.0, min(1.0, (0.28 - unique_ratio) / 0.28))

        # Transition loop detection: repeated A->B->A->B patterns.
        transitions = list(zip(self.flow, list(self.flow)[1:]))
        loop_hits = 0
        for i in range(2, len(transitions)):
            a0, a1 = transitions[i - 2]
            b0, b1 = transitions[i - 1]
            c0, c1 = transitions[i]
            if a0 == c0 and a1 == c1 and (a0, a1) != (b0, b1):
                loop_hits += 1
        loop_component = min(1.0, loop_hits / max(1, len(transitions)))

        score = (0.65 * repeat_component) + (0.35 * loop_component)
        return max(0.05, min(1.0, score))

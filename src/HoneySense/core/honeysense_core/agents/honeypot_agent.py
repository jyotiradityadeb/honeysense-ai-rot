
class HoneypotAgent:
    """Triggers when invisible UI/API traps are 'touched'."""
    def __init__(self):
        self.trigger_count = 0

    def trigger(self):
        self.trigger_count += 1

    def reset(self):
        self.trigger_count = 0

    def score(self) -> float:
        if self.trigger_count == 0:
            return 0.0
        # Escalate sharply with hits
        return min(1.0, 0.6 + 0.2 * (self.trigger_count - 1))

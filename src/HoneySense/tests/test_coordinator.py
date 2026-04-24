
from honeysense_core.coordinator import RiskCoordinator


def test_fuse_bounds():
    coord = RiskCoordinator()
    r = coord.fuse({"touch": 0.4, "typing": 0.5, "appflow": 0.1, "honeypot": 0.0})
    assert 0.0 <= r <= 1.0


def test_risk_level_boundaries():
    coord = RiskCoordinator()
    assert coord.level(0.10) == "LOW"
    assert coord.level(0.40) == "MEDIUM"
    assert coord.level(0.70) == "HIGH"
    assert coord.level(0.91) == "CRITICAL"

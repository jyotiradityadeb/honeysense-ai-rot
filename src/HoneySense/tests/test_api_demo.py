from fastapi.testclient import TestClient

from api.server import app


client = TestClient(app)


def test_health_route():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True


def test_demo_scenario_escalates_risk():
    client.post("/reset")
    normal = client.post("/demo/scenario", json={"name": "normal_human"}).json()["snapshot"]
    bot = client.post("/demo/scenario", json={"name": "suspicious_bot"}).json()["snapshot"]
    assert bot["risk"] >= normal["risk"]


def test_event_stream_updates():
    client.post("/reset")
    client.post("/event/touch", json={"x": 10, "y": 20})
    events = client.get("/events", params={"limit": 5}).json()["events"]
    assert len(events) >= 1

from fastapi.testclient import TestClient

from crosscheck.api import app

client = TestClient(app)


def test_health():
    assert client.get("/api/health").json()["cycles"] == 2205


def test_audit_recorded_cycle():
    r = client.get("/api/cycles/1727/audit").json()
    assert r["reason"] == "flow" and r["verdict"] == "Inspect the pump"


def test_missing_cycle_and_bad_reference():
    assert client.get("/api/cycles/99999/audit").status_code == 404
    assert client.get("/api/cycles/1/audit?reference=magic").status_code == 422


def test_audit_new_readings_without_pressure():
    r = client.post("/api/audit", json={"flow": 7.7, "temperature": 36, "motor_power": 2370})
    assert r.status_code == 200 and r.json()["verdict"] == "Awaiting pressure"


def test_causal_factors():
    assert {f["feature"] for f in client.get("/api/causal-factors").json()} == {"flow", "temperature", "motor_power"}

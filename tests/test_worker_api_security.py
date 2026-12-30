"""Worker API auth / allowlist / injection boundary tests (no Docker required)."""

from __future__ import annotations


import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("WORKER_SHARED_SECRET", "unit-test-worker-secret-value-32b")
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("ENFORCE_STRONG_SECRETS", "false")
    # Reload module bindings that captured env at import time
    import importlib
    import job_platform.app as app_mod
    import job_platform.executor as exe_mod

    importlib.reload(exe_mod)
    importlib.reload(app_mod)
    app_mod.WORKER_SECRET = "unit-test-worker-secret-value-32b"
    return TestClient(app_mod.app)


def test_health_no_auth(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True


def test_agents_requires_token(client):
    r = client.get("/agents")
    assert r.status_code == 401


def test_agents_with_token(client):
    r = client.get(
        "/agents",
        headers={"X-Worker-Token": "unit-test-worker-secret-value-32b"},
    )
    assert r.status_code == 200
    ids = {a["agentId"] for a in r.json()}
    assert "full_pipeline" in ids


def test_unknown_agent_rejected(client):
    r = client.post(
        "/executions",
        headers={"X-Worker-Token": "unit-test-worker-secret-value-32b"},
        json={"agentId": "rm -rf /; cat /etc/passwd"},
    )
    assert r.status_code == 400


def test_wrong_token_rejected(client):
    r = client.post(
        "/executions",
        headers={"X-Worker-Token": "wrong"},
        json={"agentId": "discovery"},
    )
    assert r.status_code == 401


def test_startup_rejects_weak_secret(client, monkeypatch):
    import job_platform.app as worker

    monkeypatch.setattr(worker, "ENFORCE_STRONG_SECRETS", True)
    monkeypatch.setattr(worker, "WORKER_SECRET", "secret")
    with pytest.raises(RuntimeError, match="WORKER_SHARED_SECRET"):
        with client:
            pass

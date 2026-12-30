"""Worker execution state survives process-level restore."""

import job_platform.executor as executor_mod
from job_platform.executor import ExecutionManager


def test_persists_and_restores_completed(tmp_path, monkeypatch):
    log_root = tmp_path / "executions"
    log_root.mkdir()
    monkeypatch.setattr(executor_mod, "LOG_ROOT", log_root)
    monkeypatch.setattr(executor_mod, "STATE_PATH", log_root / "state.json")

    mgr = ExecutionManager()
    # Manually seed a completed execution and persist
    from job_platform.executor import Execution
    from datetime import datetime, timezone

    exe = Execution(
        execution_id="abc-123",
        agent_id="discovery",
        status="COMPLETED",
        started_at=datetime.now(timezone.utc),
        ended_at=datetime.now(timezone.utc),
        log_path=str(log_root / "abc-123.log"),
    )
    mgr._executions["abc-123"] = exe
    mgr._persist()
    assert (log_root / "state.json").exists()

    restored = ExecutionManager()
    got = restored.get("abc-123")
    assert got is not None
    assert got.status == "COMPLETED"
    assert got.agent_id == "discovery"


def test_stale_running_becomes_interrupted(tmp_path, monkeypatch):
    log_root = tmp_path / "executions"
    log_root.mkdir()
    state = log_root / "state.json"
    monkeypatch.setattr(executor_mod, "LOG_ROOT", log_root)
    monkeypatch.setattr(executor_mod, "STATE_PATH", state)

    state.write_text(
        """
        {
          "executions": [{
            "executionId": "dead-1",
            "agentId": "discovery",
            "status": "RUNNING",
            "pid": 99999999,
            "logPath": "",
            "workerId": "t",
            "errorMessage": ""
          }],
          "agent_locks": {"discovery": "dead-1"}
        }
        """,
        encoding="utf-8",
    )
    restored = ExecutionManager()
    got = restored.get("dead-1")
    assert got is not None
    assert got.status == "INTERRUPTED"
    assert "discovery" not in restored._agent_locks

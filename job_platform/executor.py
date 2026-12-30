"""Process supervisor for allowlisted agents.

Execution state is persisted under LOG_DIR/executions/state.json so worker
restarts can recover RUNNING/QUEUED records and release exclusive locks when
the child PID is gone.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from job_platform.allowlist import AGENTS, get_agent

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOG_ROOT = Path(os.environ.get("LOG_DIR", str(PROJECT_ROOT / "logs"))) / "executions"
STATE_PATH = LOG_ROOT / "state.json"
WORKER_ID = os.environ.get("WORKER_ID", "python-worker-1")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_dt(value: str | None) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


@dataclass
class Execution:
    execution_id: str
    agent_id: str
    status: str = "QUEUED"
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    error_message: str = ""
    log_path: str = ""
    worker_id: str = WORKER_ID
    heartbeat_at: Optional[datetime] = None
    pid: Optional[int] = None
    return_code: Optional[int] = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)


class ExecutionManager:
    def __init__(self):
        self._executions: Dict[str, Execution] = {}
        self._agent_locks: Dict[str, str] = {}  # agent_id -> execution_id
        self._guard = threading.Lock()
        LOG_ROOT.mkdir(parents=True, exist_ok=True)
        self._restore_state()

    def _persist(self) -> None:
        """Write durable snapshot (best-effort)."""
        payload = {
            "executions": [self.to_dict(e) for e in self._executions.values()],
            "agent_locks": dict(self._agent_locks),
            "saved_at": _utc_now().isoformat(),
        }
        tmp = STATE_PATH.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            tmp.replace(STATE_PATH)
        except OSError:
            pass

    def _pid_alive(self, pid: int | None) -> bool:
        if not pid:
            return False
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False

    def _restore_state(self) -> None:
        if not STATE_PATH.exists():
            return
        try:
            data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return

        for row in data.get("executions") or []:
            eid = row.get("executionId") or ""
            if not eid:
                continue
            status = row.get("status") or "FAILED"
            pid = row.get("pid")
            if status in ("QUEUED", "RUNNING") and not self._pid_alive(pid):
                status = "INTERRUPTED"
                row["errorMessage"] = row.get("errorMessage") or "Worker restarted; process gone"
                row["endedAt"] = row.get("endedAt") or _utc_now().isoformat()
            exe = Execution(
                execution_id=eid,
                agent_id=row.get("agentId") or "",
                status=status,
                started_at=_parse_dt(row.get("startedAt")),
                ended_at=_parse_dt(row.get("endedAt")),
                error_message=row.get("errorMessage") or "",
                log_path=row.get("logPath") or "",
                worker_id=row.get("workerId") or WORKER_ID,
                heartbeat_at=_parse_dt(row.get("heartbeatAt")),
                pid=pid,
                return_code=row.get("returnCode"),
            )
            self._executions[eid] = exe

        for agent_id, eid in (data.get("agent_locks") or {}).items():
            exe = self._executions.get(eid)
            if exe and exe.status in ("QUEUED", "RUNNING") and self._pid_alive(exe.pid):
                self._agent_locks[agent_id] = eid
        self._persist()

    def list_agents(self) -> List[dict]:
        return [
            {
                "agentId": a.agent_id,
                "description": a.description,
                "exclusive": a.exclusive,
            }
            for a in AGENTS.values()
        ]

    def get(self, execution_id: str) -> Optional[Execution]:
        return self._executions.get(execution_id)

    def list_executions(self) -> List[Execution]:
        return sorted(
            self._executions.values(),
            key=lambda e: e.started_at or _utc_now(),
            reverse=True,
        )

    def start(self, agent_id: str, execution_id: str | None = None) -> Execution:
        spec = get_agent(agent_id)
        with self._guard:
            if spec.exclusive and agent_id in self._agent_locks:
                active_id = self._agent_locks[agent_id]
                active = self._executions.get(active_id)
                if active and active.status in ("QUEUED", "RUNNING"):
                    if self._pid_alive(active.pid) or active.status == "QUEUED":
                        raise RuntimeError(
                            f"Agent {agent_id} already running as {active_id}"
                        )
                    # Stale lock — clear
                    self._agent_locks.pop(agent_id, None)
            eid = execution_id or str(uuid.uuid4())
            log_path = LOG_ROOT / f"{eid}.log"
            exe = Execution(
                execution_id=eid,
                agent_id=agent_id,
                status="QUEUED",
                log_path=str(log_path),
                heartbeat_at=_utc_now(),
            )
            self._executions[eid] = exe
            if spec.exclusive:
                self._agent_locks[agent_id] = eid
            self._persist()

        thread = threading.Thread(target=self._run, args=(exe, spec.argv), daemon=True)
        thread.start()
        return exe

    def _run(self, exe: Execution, argv: List[str]) -> None:
        log_file = Path(exe.log_path)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        python = sys.executable
        cmd = [python, str(PROJECT_ROOT / argv[0]), *argv[1:]]

        with exe._lock:
            exe.status = "RUNNING"
            exe.started_at = _utc_now()
            exe.heartbeat_at = _utc_now()
        self._persist()

        env = os.environ.copy()
        env.setdefault("PYTHONPATH", str(PROJECT_ROOT))
        env["PYTHONUNBUFFERED"] = "1"

        try:
            with open(log_file, "w", encoding="utf-8") as log_fh:
                log_fh.write(f"# execution={exe.execution_id} agent={exe.agent_id}\n")
                log_fh.write(f"# cmd={' '.join(cmd)}\n")
                log_fh.flush()
                proc = subprocess.Popen(
                    cmd,
                    cwd=str(PROJECT_ROOT),
                    stdout=log_fh,
                    stderr=subprocess.STDOUT,
                    env=env,
                    start_new_session=True,
                )
                with exe._lock:
                    exe.pid = proc.pid
                self._persist()

                while True:
                    code = proc.poll()
                    with exe._lock:
                        exe.heartbeat_at = _utc_now()
                    if code is not None:
                        break
                    time.sleep(2)
                    if int(time.time()) % 10 == 0:
                        self._persist()

                with exe._lock:
                    exe.return_code = code
                    exe.ended_at = _utc_now()
                    if code == 0:
                        exe.status = "COMPLETED"
                    elif code is not None and code < 0:
                        exe.status = "CANCELLED"
                        exe.error_message = f"Terminated by signal {-code}"
                    else:
                        exe.status = "FAILED"
                        exe.error_message = f"Exit code {code}"
        except Exception as e:
            with exe._lock:
                exe.status = "FAILED"
                exe.error_message = str(e)
                exe.ended_at = _utc_now()
        finally:
            with self._guard:
                if self._agent_locks.get(exe.agent_id) == exe.execution_id:
                    self._agent_locks.pop(exe.agent_id, None)
            self._persist()

    def cancel(self, execution_id: str) -> Execution:
        exe = self._executions.get(execution_id)
        if not exe:
            raise KeyError(execution_id)
        with exe._lock:
            if exe.status not in ("QUEUED", "RUNNING"):
                return exe
            pid = exe.pid
            exe.status = "CANCELLED"
            exe.error_message = "Cancelled by request"
            exe.ended_at = _utc_now()
        if pid:
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                try:
                    os.kill(pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        with self._guard:
            if self._agent_locks.get(exe.agent_id) == execution_id:
                self._agent_locks.pop(exe.agent_id, None)
        self._persist()
        return exe

    def heartbeat_snapshot(self, execution_id: str) -> Optional[dict]:
        exe = self.get(execution_id)
        if not exe:
            return None
        return self.to_dict(exe)

    def to_dict(self, exe: Execution) -> dict:
        duration_ms = None
        if exe.started_at and exe.ended_at:
            duration_ms = int((exe.ended_at - exe.started_at).total_seconds() * 1000)
        elif exe.started_at:
            duration_ms = int((_utc_now() - exe.started_at).total_seconds() * 1000)
        return {
            "executionId": exe.execution_id,
            "agentId": exe.agent_id,
            "status": exe.status,
            "startedAt": exe.started_at.isoformat() if exe.started_at else None,
            "endedAt": exe.ended_at.isoformat() if exe.ended_at else None,
            "durationMs": duration_ms,
            "errorMessage": exe.error_message,
            "logPath": exe.log_path,
            "workerId": exe.worker_id,
            "heartbeatAt": exe.heartbeat_at.isoformat() if exe.heartbeat_at else None,
            "pid": exe.pid,
            "returnCode": exe.return_code,
        }


MANAGER = ExecutionManager()

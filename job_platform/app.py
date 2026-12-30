"""Internal FastAPI worker for Spring Boot orchestration."""

from __future__ import annotations

import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from job_platform.allowlist import AGENTS
from job_platform.executor import MANAGER
from job_platform import reads

_WEAK_SECRETS = {
    "",
    "change-me-worker-shared-secret-before-deployment",
    "change-me",
    "secret",
}
WORKER_SECRET = os.environ.get("WORKER_SHARED_SECRET", "change-me-worker-shared-secret-before-deployment")
BROWSER_WS = os.environ.get("BROWSER_WS_ENDPOINT", "")
ENFORCE_STRONG_SECRETS = os.environ.get("ENFORCE_STRONG_SECRETS", "").lower() in (
    "1",
    "true",
    "yes",
)


def _check_secrets():
    if ENFORCE_STRONG_SECRETS and (
        WORKER_SECRET in _WEAK_SECRETS
        or "changeme" in WORKER_SECRET.lower().replace("-", "").replace("_", "")
        or len(WORKER_SECRET) < 24
    ):
        raise RuntimeError(
            "WORKER_SHARED_SECRET is weak; set a long random value "
            "(ENFORCE_STRONG_SECRETS=true)"
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    _check_secrets()
    yield


app = FastAPI(title="Job Agent Python Worker", version="1.0.0", lifespan=lifespan)


def require_token(x_worker_token: str = Header(default="")):
    if not secrets.compare_digest(x_worker_token or "", WORKER_SECRET):
        raise HTTPException(status_code=401, detail="Invalid worker token")


class StartRequest(BaseModel):
    executionId: str | None = None
    agentId: str
    args: dict = Field(default_factory=dict)


@app.get("/health")
async def health():
    browser_ok = False
    if BROWSER_WS:
        # Playwright run-server exposes HTTP on same host/port
        http_probe = BROWSER_WS.replace("ws://", "http://").replace("wss://", "https://")
        if http_probe.endswith("/"):
            http_probe = http_probe[:-1]
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                r = await client.get(http_probe + "/")
                browser_ok = r.status_code < 500
        except Exception:
            browser_ok = False
    sqlite_ok = True
    try:
        reads.dashboard_counts()
    except Exception:
        sqlite_ok = False
    return {
        "ok": True,
        "workerId": os.environ.get("WORKER_ID", "python-worker-1"),
        "browserReachable": browser_ok,
        "sqliteOk": sqlite_ok,
        "cloudBrowserEnabled": os.environ.get("CLOUD_BROWSER_ENABLED", "").lower()
        in ("1", "true", "yes"),
    }


@app.get("/agents", dependencies=[Depends(require_token)])
def agents():
    return MANAGER.list_agents()


@app.post("/executions", dependencies=[Depends(require_token)])
def start_execution(body: StartRequest):
    if body.agentId not in AGENTS:
        raise HTTPException(400, f"Unknown agentId: {body.agentId}")
    try:
        exe = MANAGER.start(body.agentId, execution_id=body.executionId)
    except RuntimeError as e:
        raise HTTPException(409, str(e)) from e
    return MANAGER.to_dict(exe)


@app.get("/executions", dependencies=[Depends(require_token)])
def list_executions():
    return [MANAGER.to_dict(e) for e in MANAGER.list_executions()]


@app.get("/executions/{execution_id}", dependencies=[Depends(require_token)])
def get_execution(execution_id: str):
    exe = MANAGER.get(execution_id)
    if not exe:
        raise HTTPException(404, "Execution not found")
    return MANAGER.to_dict(exe)


@app.get("/executions/{execution_id}/logs", dependencies=[Depends(require_token)])
def get_logs(execution_id: str, tail: int = Query(500, ge=1, le=5000)):
    exe = MANAGER.get(execution_id)
    if not exe:
        raise HTTPException(404, "Execution not found")
    path = Path(exe.log_path)
    if not path.exists():
        return PlainTextResponse("")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return PlainTextResponse("\n".join(lines[-tail:]))


@app.post("/executions/{execution_id}/cancel", dependencies=[Depends(require_token)])
def cancel_execution(execution_id: str):
    try:
        exe = MANAGER.cancel(execution_id)
    except KeyError as e:
        raise HTTPException(404, "Execution not found") from e
    return MANAGER.to_dict(exe)


@app.get("/jobs", dependencies=[Depends(require_token)])
def jobs(
    minScore: float | None = None,
    status: str | None = None,
    company: str | None = None,
    limit: int = Query(100, ge=1, le=500),
):
    return reads.list_jobs(
        min_score=minScore, status=status, company=company, limit=limit
    )


@app.get("/jobs/{job_id}", dependencies=[Depends(require_token)])
def job_detail(job_id: str):
    row = reads.get_job(job_id)
    if not row:
        raise HTTPException(404, "Job not found")
    return row


class ApplyBody(BaseModel):
    approve: bool = True


class StatusBody(BaseModel):
    status: str
    notes: str = ""


@app.post("/jobs/{job_id}/apply", dependencies=[Depends(require_token)])
def prepare_apply(job_id: str, body: ApplyBody = ApplyBody()):
    """Manual apply workspace — status only; never submits to employer portals."""
    from job_agent.application.manager import ApplicationManager

    mgr = ApplicationManager()
    try:
        packet = mgr.prepare_manual_apply(job_id, approve=body.approve)
    finally:
        mgr.close()
    if not packet:
        raise HTTPException(400, "Application requires approval or job not found")
    return packet


@app.post("/jobs/{job_id}/status", dependencies=[Depends(require_token)])
def update_job_status(job_id: str, body: StatusBody):
    from job_agent.application.manager import ApplicationManager
    from job_agent.schemas import ApplicationStatus

    try:
        status = ApplicationStatus(body.status)
    except ValueError as e:
        raise HTTPException(400, f"Unsupported status: {body.status}") from e

    mgr = ApplicationManager()
    handlers = {
        ApplicationStatus.APPLIED: mgr.mark_applied,
        ApplicationStatus.REJECTED: mgr.mark_rejected,
        ApplicationStatus.INTERVIEW: mgr.mark_interview,
        ApplicationStatus.OFFER: mgr.mark_offer,
        ApplicationStatus.READY_TO_APPLY: lambda jid, notes="": mgr.approve_application(jid),
    }
    handler = handlers.get(status)
    if not handler:
        mgr.close()
        raise HTTPException(400, f"Unsupported status transition: {status.value}")
    try:
        ok = handler(job_id, body.notes) if status != ApplicationStatus.READY_TO_APPLY else handler(job_id)
    finally:
        mgr.close()
    if not ok:
        raise HTTPException(404, "Job not found or transition failed")
    return {"status": "updated", "job_id": job_id, "new_status": status.value}


@app.get("/dashboard/counts", dependencies=[Depends(require_token)])
def dashboard_counts():
    return reads.dashboard_counts()


@app.get("/profiles", dependencies=[Depends(require_token)])
def profiles():
    return reads.list_profiles()


class ProfileCreate(BaseModel):
    folderName: str
    enabled: bool = True


class ProfileUpdate(BaseModel):
    enabled: bool | None = None
    priority: int | None = None


@app.post("/profiles", dependencies=[Depends(require_token)])
def create_profile(body: ProfileCreate):
    try:
        return reads.create_profile(body.folderName, enabled=body.enabled)
    except FileExistsError as e:
        raise HTTPException(409, str(e)) from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.put("/profiles/{folder_name}", dependencies=[Depends(require_token)])
def update_profile(folder_name: str, body: ProfileUpdate):
    try:
        return reads.update_profile(
            folder_name, enabled=body.enabled, priority=body.priority
        )
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e


@app.delete("/profiles/{folder_name}", dependencies=[Depends(require_token)])
def delete_profile(folder_name: str, confirm: bool = False):
    try:
        reads.delete_profile(folder_name, confirm=confirm)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"deleted": folder_name}


@app.post("/profiles/{folder_name}/files", dependencies=[Depends(require_token)])
async def upload_profile_file(folder_name: str, file: UploadFile = File(...)):
    data = await file.read()
    try:
        path = reads.save_profile_file(folder_name, file.filename or "upload.bin", data)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"path": path}

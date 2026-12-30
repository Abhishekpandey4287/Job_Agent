"""Test application state management."""

import pytest
from sqlalchemy import create_engine

from job_agent.application.manager import ApplicationManager
from job_agent.database import models
from job_agent.database.repository import JobRepository
from job_agent.normalization.filters import normalize_job
from job_agent.schemas import ApplicationStatus, RawJob


@pytest.fixture(autouse=True)
def setup_db(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(models, "_engine", engine)
    monkeypatch.setattr(models, "_SessionLocal", None)
    models.init_db()
    yield
    engine.dispose()


def test_status_transitions():
    raw = RawJob(
        source="test",
        title="Android Dev",
        company="Co",
        location="Mumbai",
        job_url="https://test.com/1",
    )
    job = normalize_job(raw)
    repo = JobRepository()
    repo.upsert_job(job, application_status=ApplicationStatus.RESUME_GENERATED.value)

    mgr = ApplicationManager()
    assert mgr.approve_application(job.job_id)
    assert mgr.start_application(job.job_id)
    assert mgr.mark_applied(job.job_id, "Applied via company portal")
    mgr.close()
    repo.close()

    repo2 = JobRepository()
    record = repo2.get_by_job_id(job.job_id)
    assert record.application_status == ApplicationStatus.APPLIED.value
    repo2.close()


@pytest.fixture
def matched_job():
    job = normalize_job(
        RawJob(
            source="test",
            title="Android Dev",
            company="Co",
            location="Mumbai",
            job_url="https://test.com/1",
        )
    )
    repo = JobRepository()
    repo.upsert_job(job, application_status="MATCHED", match_score=85)
    repo.close()
    return job


@pytest.mark.parametrize(
    "status", ["READY_TO_APPLY", "APPLICATION_STARTED", "APPLIED", "INTERVIEW", "REJECTED", "OFFER"]
)
def test_rerun_preserves_user_status(matched_job, status):
    repo = JobRepository()
    repo.update_status(matched_job.job_id, ApplicationStatus(status), "manual")
    for incoming in ("MATCHED", "RESUME_GENERATED"):
        record = repo.upsert_job(matched_job, application_status=incoming, match_score=90)
        assert record.application_status == status
        assert record.notes == "manual"
        assert record.match_score == 90
    repo.close()


def test_approval_and_manual_apply_api(matched_job, monkeypatch):
    from fastapi.testclient import TestClient

    from job_agent.api.main import app
    from job_agent.config import get_settings

    monkeypatch.setattr(get_settings(), "require_approval_before_apply", True)
    client = TestClient(app)
    path = f"/api/jobs/{matched_job.job_id}"
    repo = JobRepository()
    repo.upsert_job(matched_job, application_status="RESUME_GENERATED", resume_path="missing.pdf")
    repo.upsert_job(matched_job, application_status="MATCHED")
    assert client.get(path).json()["application_status"] == "RESUME_GENERATED"
    assert client.post(path + "/apply", json={"approve": False}).status_code == 400
    response = client.patch(path + "/status", json={"status": "READY_TO_APPLY", "notes": "ok"})
    assert response.status_code == 200
    assert client.get(path).json()["notes"] == "ok"
    assert repo.get_dashboard_stats()["applications_ready"] == 1
    packet = client.post(path + "/apply", json={"approve": False}).json()
    assert packet["status"] == "APPLICATION_STARTED"
    assert packet["auto_submit"] is False
    assert packet["artifacts"]["resume_pdf"] == ""
    assert client.post(path + "/apply", json={}).status_code == 200
    assert client.patch(path + "/status", json={"status": "APPLIED"}).status_code == 200
    assert client.post(path + "/apply", json={}).status_code == 400
    assert repo.get_dashboard_stats() == {
        "jobs_found_today": 1,
        "strong_matches": 1,
        "applications_ready": 0,
        "applications_submitted": 1,
        "interviews": 0,
        "rejections": 0,
        "offers": 0,
    }
    repo.close()


def test_today_filter_and_dashboard_share_local_midnight(matched_job, monkeypatch):
    from datetime import timedelta

    from fastapi.testclient import TestClient

    from job_agent.api.main import app
    from job_agent.config import get_settings
    from job_agent.database.repository import today_start_utc

    monkeypatch.setattr(get_settings(), "timezone", "Asia/Kolkata")
    midnight = today_start_utc()
    assert (midnight.hour, midnight.minute) == (18, 30)
    repo = JobRepository()
    old = matched_job.model_copy(
        update={
            "job_id": "old",
            "date_discovered": midnight - timedelta(seconds=1),
        }
    )
    repo.upsert_job(old)
    repo.close()
    client = TestClient(app)
    assert len(client.get("/api/jobs").json()) == 2
    today = client.get("/api/jobs?today=true").json()
    assert [row["job_id"] for row in today] == [matched_job.job_id]
    assert client.get("/api/dashboard/stats").json()["jobs_found_today"] == 1


def test_master_resume_falls_back_to_active_profile(monkeypatch, android_profile, tmp_path):
    from fastapi.testclient import TestClient

    from job_agent.api.main import app
    from job_agent.config import get_settings

    monkeypatch.setattr(get_settings(), "master_resume_json", str(tmp_path / "missing.json"))
    monkeypatch.setattr(get_settings(), "resume_path", str(tmp_path / "missing.pdf"))
    monkeypatch.setattr("job_agent.profiles.load_profiles", lambda: [android_profile])
    client = TestClient(app)
    assert (
        client.get("/api/resume/master").json()["contact"]["name"]
        == android_profile.resume.contact.name
    )

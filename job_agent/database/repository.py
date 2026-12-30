"""Database access layer for job records."""

import hashlib
import json
from datetime import UTC, datetime
from typing import List, Optional
from zoneinfo import ZoneInfo

from sqlalchemy import case, desc, func

from job_agent.config import get_settings
from job_agent.database.models import AppConfig, JobRecord, PipelineRun, get_db_session
from job_agent.schemas import ApplicationStatus, NormalizedJob


def today_start_utc() -> datetime:
    """The configured local midnight in the database's naive UTC format."""
    local = datetime.now(ZoneInfo(get_settings().timezone))
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.astimezone(UTC).replace(tzinfo=None)


def generate_job_id(company: str, title: str, job_url: str, source_job_id: str = "") -> str:
    if source_job_id:
        key = f"{company}|{title}|{source_job_id}"
    else:
        key = f"{company}|{title}|{job_url}"
    return hashlib.sha256(key.lower().strip().encode()).hexdigest()[:32]


class JobRepository:
    def __init__(self):
        self.session = get_db_session()

    def close(self):
        self.session.close()

    def exists(self, job_id: str) -> bool:
        return self.session.query(JobRecord.id).filter(JobRecord.job_id == job_id).first() is not None

    def get_by_job_id(self, job_id: str) -> Optional[JobRecord]:
        return self.session.query(JobRecord).filter(JobRecord.job_id == job_id).first()

    def upsert_job(self, job: NormalizedJob, **extra_fields) -> JobRecord:
        existing = self.get_by_job_id(job.job_id)
        if existing:
            # Discovery and resume reruns may advance preparation, never undo user actions.
            incoming = extra_fields.get("application_status")
            if incoming in (ApplicationStatus.MATCHED, ApplicationStatus.RESUME_GENERATED):
                allowed = {ApplicationStatus.DISCOVERED, ApplicationStatus.ANALYZING}
                if incoming == ApplicationStatus.RESUME_GENERATED:
                    allowed.add(ApplicationStatus.MATCHED)
                if existing.application_status not in allowed:
                    del extra_fields["application_status"]
            for field, value in extra_fields.items():
                if hasattr(existing, field) and value is not None:
                    setattr(existing, field, value)
            existing.updated_at = datetime.utcnow()
            if job.application_url and not existing.application_url:
                existing.application_url = job.application_url
            for field in (
                "career_portal",
                "career_portal_job_id",
                "career_portal_url",
                "career_job_id_type",
            ):
                value = getattr(job, field, "") or ""
                if value and not getattr(existing, field, ""):
                    setattr(existing, field, value)
            self.session.commit()
            return existing

        record = JobRecord(
            job_id=job.job_id,
            company=job.company,
            title=job.title,
            location=job.location,
            location_tier=job.location_tier,
            source=job.source,
            source_job_id=job.source_job_id,
            job_url=job.job_url,
            application_url=job.application_url or job.job_url,
            date_posted=job.date_posted,
            date_posted_verified=job.date_posted_verified.value if job.date_posted_verified else "unknown",
            date_discovered=job.date_discovered,
            employment_type=job.employment_type.value,
            seniority=job.seniority.value,
            salary=job.salary,
            job_description=job.description,
            is_remote=job.is_remote,
            remote_india_eligible=job.remote_india_eligible,
            is_android_relevant=job.is_android_relevant,
            career_portal=getattr(job, "career_portal", "") or "",
            career_portal_job_id=getattr(job, "career_portal_job_id", "") or "",
            career_portal_url=getattr(job, "career_portal_url", "") or "",
            career_job_id_type=getattr(job, "career_job_id_type", "") or "",
            **extra_fields,
        )
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record

    def update_status(self, job_id: str, status: ApplicationStatus, notes: str = "") -> Optional[JobRecord]:
        record = self.get_by_job_id(job_id)
        if not record:
            return None
        record.application_status = status.value
        if notes:
            record.notes = notes
        if status == ApplicationStatus.APPLIED:
            record.applied_at = datetime.utcnow()
        record.updated_at = datetime.utcnow()
        self.session.commit()
        return record

    def list_jobs(
        self,
        status: Optional[str] = None,
        min_score: Optional[float] = None,
        company: Optional[str] = None,
        location: Optional[str] = None,
        source: Optional[str] = None,
        since: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[JobRecord]:
        q = self.session.query(JobRecord)
        if status:
            q = q.filter(JobRecord.application_status == status)
        if min_score is not None:
            q = q.filter(JobRecord.match_score >= min_score)
        if company:
            q = q.filter(JobRecord.company.ilike(f"%{company}%"))
        if location:
            q = q.filter(JobRecord.location.ilike(f"%{location}%"))
        if source:
            q = q.filter(JobRecord.source == source)
        if since:
            q = q.filter(JobRecord.date_discovered >= since)
        return q.order_by(desc(JobRecord.match_score), desc(JobRecord.date_discovered)).offset(offset).limit(limit).all()

    def get_top_jobs_today(self, limit: int = 30) -> List[JobRecord]:
        today_start = today_start_utc()
        return (
            self.session.query(JobRecord)
            .filter(JobRecord.date_discovered >= today_start)
            .filter(JobRecord.match_score.isnot(None))
            .order_by(desc(JobRecord.match_score))
            .limit(limit)
            .all()
        )

    def get_dashboard_stats(self) -> dict:
        today_start = today_start_utc()
        conditions = {
            "jobs_found_today": JobRecord.date_discovered >= today_start,
            "strong_matches": JobRecord.match_score >= 80,
            "applications_ready": JobRecord.application_status == ApplicationStatus.READY_TO_APPLY,
            "applications_submitted": JobRecord.application_status == ApplicationStatus.APPLIED,
            "interviews": JobRecord.application_status == ApplicationStatus.INTERVIEW,
            "rejections": JobRecord.application_status == ApplicationStatus.REJECTED,
            "offers": JobRecord.application_status == ApplicationStatus.OFFER,
        }
        counts = [func.count(case((condition, 1))) for condition in conditions.values()]
        return dict(zip(conditions, self.session.query(*counts).one()))

    def save_pipeline_run(self, run: PipelineRun) -> PipelineRun:
        self.session.add(run)
        self.session.commit()
        self.session.refresh(run)
        return run


class ConfigRepository:
    def __init__(self):
        self.session = get_db_session()

    def close(self):
        self.session.close()

    def get(self, key: str, default: str = "") -> str:
        row = self.session.query(AppConfig).filter(AppConfig.key == key).first()
        return row.value if row else default

    def set(self, key: str, value: str) -> None:
        row = self.session.query(AppConfig).filter(AppConfig.key == key).first()
        if row:
            row.value = value
            row.updated_at = datetime.utcnow()
        else:
            self.session.add(AppConfig(key=key, value=value))
        self.session.commit()

    def get_json(self, key: str, default=None):
        raw = self.get(key)
        if not raw:
            return default
        return json.loads(raw)

    def set_json(self, key: str, value) -> None:
        self.set(key, json.dumps(value))

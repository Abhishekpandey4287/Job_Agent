"""Application state management — tracker only; never auto-submits to portals."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from job_agent.config import get_settings
from job_agent.database.repository import JobRepository
from job_agent.logging_config import get_logger
from job_agent.schemas import ApplicationStatus

logger = get_logger(__name__)


class ApplicationManager:
    def __init__(self):
        self.settings = get_settings()
        self.repo = JobRepository()

    def approve_application(self, job_id: str, notes: str = "") -> bool:
        record = self.repo.get_by_job_id(job_id)
        if not record or record.application_status in (
            ApplicationStatus.APPLICATION_STARTED, ApplicationStatus.APPLIED,
            ApplicationStatus.INTERVIEW, ApplicationStatus.REJECTED, ApplicationStatus.OFFER,
        ):
            return False
        record = self.repo.update_status(job_id, ApplicationStatus.READY_TO_APPLY, notes)
        return record is not None

    def start_application(self, job_id: str) -> bool:
        record = self.repo.get_by_job_id(job_id)
        if not record:
            return False
        if record.application_status == ApplicationStatus.APPLICATION_STARTED:
            return True
        if record.application_status != ApplicationStatus.READY_TO_APPLY:
            if self.settings.require_approval_before_apply or not self.approve_application(job_id):
                logger.warning("application_not_approved", job_id=job_id)
                return False

        record = self.repo.update_status(job_id, ApplicationStatus.APPLICATION_STARTED)
        return record is not None

    def prepare_manual_apply(self, job_id: str, *, approve: bool = True) -> dict[str, Any] | None:
        """Mark ready/started and return a manual-apply checklist (no portal automation)."""
        record = self.repo.get_by_job_id(job_id)
        if not record:
            return None

        if approve and record.application_status != ApplicationStatus.APPLICATION_STARTED:
            if not self.approve_application(job_id):
                return None
        started = self.start_application(job_id)
        if not started:
            return None

        record = self.repo.get_by_job_id(job_id)
        if not record:
            return None

        apply_url = record.application_url or record.job_url or ""
        resume_pdf = record.resume_path or ""
        resume_tex = record.resume_tex_path or ""
        cover = record.cover_letter_path or ""

        checklist = [
            "Open the application URL in your browser",
            "Attach the tailored resume PDF (if generated)",
            "Paste or upload the cover letter if the portal asks",
            "Submit on the portal yourself",
            "Return here and mark status APPLIED",
        ]
        artifacts = {
            "application_url": apply_url,
            "resume_pdf": resume_pdf if Path(resume_pdf).is_file() else "",
            "resume_tex": resume_tex if Path(resume_tex).is_file() else "",
            "cover_letter": cover if Path(cover).is_file() else "",
        }
        return {
            "job_id": job_id,
            "status": ApplicationStatus.APPLICATION_STARTED.value,
            "message": (
                "Manual submission required. Open the application URL, "
                "upload your tailored resume, then mark APPLIED."
            ),
            "checklist": checklist,
            "artifacts": artifacts,
            "auto_submit": False,
        }

    def mark_applied(self, job_id: str, notes: str = "") -> bool:
        record = self.repo.update_status(job_id, ApplicationStatus.APPLIED, notes)
        return record is not None

    def mark_rejected(self, job_id: str, notes: str = "") -> bool:
        record = self.repo.update_status(job_id, ApplicationStatus.REJECTED, notes)
        return record is not None

    def mark_interview(self, job_id: str, notes: str = "") -> bool:
        record = self.repo.update_status(job_id, ApplicationStatus.INTERVIEW, notes)
        return record is not None

    def mark_offer(self, job_id: str, notes: str = "") -> bool:
        record = self.repo.update_status(job_id, ApplicationStatus.OFFER, notes)
        return record is not None

    def close(self):
        self.repo.close()

"""Deprecated shim — delegates to the agent orchestrator.

Prefer ``scripts/run_full_search.py`` or ``python -m job_agent search``.
This module remains so older imports and docs links do not break.
"""

from __future__ import annotations

from datetime import datetime
from typing import List

from job_agent.agents.contracts import AgentRequest
from job_agent.agents.factory import create_default_orchestrator
from job_agent.logging_config import get_logger
from job_agent.schemas import PipelineSummary

logger = get_logger(__name__)


class DailyPipeline:
    """Compatibility wrapper around DiscoveryAgent (+ optional ResumeAgent)."""

    def __init__(self, *, with_resume: bool = False):
        self.with_resume = with_resume

    async def run(self) -> PipelineSummary:
        started = datetime.utcnow()
        logger.warning(
            "legacy_daily_pipeline_used",
            hint="Use scripts/run_full_search.py or job_agent.agents orchestrator",
        )
        orch = create_default_orchestrator()
        steps = ["discovery"]
        if self.with_resume:
            steps.append("resume")
        results = await orch.run(
            steps,
            AgentRequest(
                day=started.date(),
                with_resume=self.with_resume,
                skip_referral=True,
                verbose=False,
                auto_confirm=True,
            ),
        )
        discovery = next((r for r in results if r.agent_id == "discovery"), None)
        resume = next((r for r in results if r.agent_id == "resume"), None)
        errors: List[str] = []
        for r in results:
            errors.extend(r.errors or [])
            if not r.success:
                errors.append(r.message)

        metrics = (discovery.metrics if discovery else {}) or {}
        excel = ""
        if discovery and discovery.artifacts.get("excel"):
            excel = str(discovery.artifacts["excel"])

        profile_counts = metrics.get("profile_match_counts") or {}
        android_n = int(profile_counts.get("android", 0) or 0)

        return PipelineSummary(
            search_started=started,
            search_completed=datetime.utcnow(),
            sources_searched=int(
                (metrics.get("source_stats") or {}).get("total_sources", 0) or 0
            ),
            jobs_discovered=int(metrics.get("raw_count", 0) or 0),
            jobs_after_deduplication=int(metrics.get("matched_count", 0) or 0),
            relevant_android_jobs=android_n,
            jobs_within_recency=int(metrics.get("top_count", 0) or 0),
            strong_matches=int(metrics.get("strong_matches", 0) or 0),
            resumes_generated=int(
                (resume.metrics if resume else {}).get("resumes_generated", 0) or 0
            ),
            application_ready=int(metrics.get("resume_eligible", 0) or 0),
            errors=errors,
            output_path=excel,
        )

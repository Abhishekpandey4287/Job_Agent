"""APScheduler-based daily job search scheduler (local serve path).

Uses the same agent orchestrator as scripts/run_full_search.py
(discovery + resume, skip referral) at DAILY_SEARCH_TIME (default 07:45 IST).
"""

from __future__ import annotations

from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from job_agent.agents.contracts import AgentRequest
from job_agent.agents.factory import create_default_orchestrator
from job_agent.config import get_settings
from job_agent.logging_config import get_logger
from job_agent.notifications.service import NotificationService

logger = get_logger(__name__)

_scheduler: AsyncIOScheduler | None = None


async def _run_daily_job():
    logger.info("scheduled_run_started")
    settings = get_settings()
    orch = create_default_orchestrator()
    request = AgentRequest(
        day=datetime.utcnow().date(),
        with_resume=True,
        skip_referral=True,
        verbose=False,
        auto_confirm=True,
    )
    results = await orch.run(["discovery", "resume"], request)

    discovery = next((r for r in results if r.agent_id == "discovery"), None)
    notifier = NotificationService()
    await notifier.notify_agent_results(results)

    if discovery and discovery.metrics.get("browser_skipped"):
        logger.warning(
            "morning_browser_skipped",
            reason=discovery.metrics.get("browser_skip_reason", ""),
        )

    logger.info(
        "scheduled_run_complete",
        discovery_ok=bool(discovery and discovery.success),
        steps=len(results),
        time=settings.daily_search_time,
    )


def start_scheduler() -> AsyncIOScheduler:
    global _scheduler
    settings = get_settings()

    _scheduler = AsyncIOScheduler(timezone=settings.timezone)

    time_parts = settings.daily_search_time.split(":")
    hour = int(time_parts[0])
    minute = int(time_parts[1]) if len(time_parts) > 1 else 0

    _scheduler.add_job(
        _run_daily_job,
        CronTrigger(hour=hour, minute=minute, timezone=settings.timezone),
        id="daily_job_search",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("scheduler_started", time=settings.daily_search_time, tz=settings.timezone)
    return _scheduler


def stop_scheduler():
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None

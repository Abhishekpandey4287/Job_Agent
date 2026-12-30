"""Discovery agent — discover, score, filter history, export Excel + snapshot."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Awaitable, Callable

from job_agent.agents.contracts import AgentRequest, AgentResult
from job_agent.agents.profiles import DefaultProfileCatalog, ProfileCatalog
from job_agent.config import Settings, get_settings
from job_agent.database.models import init_db
from job_agent.database.repository import JobRepository
from job_agent.discovery.keywords import within_hours
from job_agent.discovery.orchestrator import DiscoveryResult, run_discovery
from job_agent.export.excel_exporter import ExcelExporter
from job_agent.export.history_filter import exclude_known_jobs
from job_agent.logging_config import get_logger
from job_agent.resume.folder_names import format_role_label
from job_agent.resume.resume_agent import save_matches_snapshot
from job_agent.schemas import ApplicationStatus

logger = get_logger(__name__)

DiscoverFn = Callable[..., Awaitable[DiscoveryResult]]


class DiscoveryAgent:
    """Facade: internet-wide discovery → day artifacts (excel + top_matches.json)."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        profiles: ProfileCatalog | None = None,
        discover: DiscoverFn | None = None,
        repository_factory: Callable[[], JobRepository] | None = None,
        exporter: ExcelExporter | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._profiles = profiles or DefaultProfileCatalog()
        self._discover = discover or run_discovery
        self._repository_factory = repository_factory or JobRepository
        self._exporter = exporter or ExcelExporter()

    @property
    def agent_id(self) -> str:
        return "discovery"

    async def run(self, request: AgentRequest) -> AgentResult:
        try:
            init_db()
            active = self._profiles.load_active()
            if not active:
                return AgentResult(
                    agent_id=self.agent_id,
                    success=False,
                    message=(
                        "No active resume profiles. Enable PROFILE_<ID>=true "
                        "or set PROFILE_BASED_AGENT=false."
                    ),
                    errors=["no_active_profiles"],
                )

            day = request.day or datetime.utcnow().date()
            day_str = day.isoformat()
            out_root = Path(request.output_dir or self._settings.output_dir)
            out_dir = out_root / day_str
            out_dir.mkdir(parents=True, exist_ok=True)
            excel_path = request.excel_path or (out_dir / f"android_backend_jobs_{day_str}.xlsx")

            if request.verbose:
                print("=" * 60)
                print("JOB SEARCH AGENT — INTERNET-WIDE DISCOVERY")
                print("=" * 60)
                if request.cdp_url:
                    print(f"✓ Brave Switch profile accessible via CDP ({request.cdp_url})")
                else:
                    print(
                        "✗ Brave CDP not open — using public APIs + browser fallback if enabled.\n"
                    )

            result = await self._discover(cdp_url=request.cdp_url or "")
            top = result.top_rows
            repo = self._repository_factory()

            history = exclude_known_jobs(
                top,
                out_root,
                skip_file=excel_path,
            )
            top = history.kept
            if request.verbose and history.workbooks:
                print(
                    f"  Earlier Excel files: {len(history.workbooks)} "
                    f"— removed {history.removed_seen} already listed, "
                    f"{history.removed_applied} already applied"
                )
                for sample in history.samples:
                    print(f"    - {sample}")
                print(f"  Fresh jobs kept: {len(top)}")

            strong = 0
            rows_for_excel = []
            resume_paths: dict[str, tuple[str, str, str]] = {}

            for match, role_track, resume_used in top:
                m = match
                track_label = (
                    role_track
                    if isinstance(role_track, str)
                    else getattr(role_track, "value", str(role_track))
                )
                repo.upsert_job(
                    m.job,
                    match_score=m.match_score,
                    match_category=m.match_category.value,
                    match_reason=m.match_explanation,
                    matching_skills=", ".join(m.matching_skills),
                    missing_requirements=", ".join(m.missing_requirements),
                    application_status=ApplicationStatus.MATCHED.value,
                )
                if m.match_score >= 80:
                    strong += 1
                resume_paths[m.job.job_id] = ("", "", "")
                rows_for_excel.append((m, format_role_label(track_label), resume_used))

            snapshot_file = save_matches_snapshot(out_dir, top)
            self._exporter.export_dual_track(
                rows_for_excel, excel_path, resume_paths, outreach_map={}
            )

            resume_eligible = sum(
                1
                for m, _, _ in top
                if m.match_score >= self._settings.resume_generation_threshold
            )
            within_24h = sum(
                1
                for m, _, _ in top
                if m.job.date_posted
                and within_hours(m.job.date_posted, self._settings.job_recency_hours)
            )

            if request.verbose:
                summary = result.stats.format_summary(
                    total_raw=result.raw_count,
                    after_dedup=result.deduped_count,
                    profile_counts=result.profile_match_counts,
                    within_24h=within_24h,
                    top_count=len(top),
                )
                print("\n" + summary)
                print("\n" + result.stats.format_health())
                print("\n" + "=" * 60)
                print("JOB DISCOVERY COMPLETE")
                print("=" * 60)
                print(
                    f"Profiles searched:         {len(result.profiles)} "
                    f"{[p.id for p in result.profiles]}"
                )
                print(f"Query variants used:       {len(result.queries_used)}")
                print(f"Locations used:            {len(result.locations_used)}")
                print(f"Sources attempted:         {result.sources_attempted}")
                print(f"Sources with jobs:         {result.sources_successful}")
                print(f"Brave CDP:                 {'USED' if result.brave_used else 'NOT USED'}")
                if result.public_browser_used:
                    print("Public browser fallback:   YES")
                print(f"Raw jobs discovered:       {result.raw_count}")
                print(f"After normalization:       {result.normalized_count}")
                print(f"After deduplication:       {result.deduped_count}")
                print(f"Matched jobs:              {result.matched_count}")
                print(
                    f"Top jobs exported:         {len(top)} "
                    f"(score>={self._settings.top_jobs_priority_score}, "
                    f"cap={'unlimited' if self._settings.top_jobs_count <= 0 else self._settings.top_jobs_count})"
                )
                print(f"Strong matches (>=80):     {strong}")
                print(f"Resume-eligible (>=75):    {resume_eligible} (not generated yet)")
                print("Profiles:")
                for pid, cnt in sorted(result.profile_match_counts.items()):
                    print(f"  {pid}: {cnt} matches")
                print(f"\n  Excel:     {excel_path.resolve()}")
                print(f"  Snapshot:  {snapshot_file.resolve()}")
                if result.errors:
                    print(f"\n  Errors/skips: {len(result.errors)} (non-fatal)")
                    for err in result.errors[:8]:
                        print(f"    - {err[:120]}")

            repo.close()

            source_stats: dict = {}
            coverage_lines: list = []
            if result.stats is not None:
                to_dict = getattr(result.stats, "to_dict", None)
                coverage_fn = getattr(result.stats, "coverage_lines", None)
                if callable(to_dict):
                    source_stats = to_dict() or {}
                if callable(coverage_fn):
                    coverage_lines = coverage_fn() or []
            browser_skipped = not result.brave_used and not result.public_browser_used
            browser_skip_reason = ""
            if browser_skipped:
                if not request.cdp_url and not getattr(
                    self._settings, "cloud_browser_enabled", False
                ):
                    browser_skip_reason = "no Brave CDP and cloud browser disabled"
                else:
                    browser_skip_reason = "browser collectors returned no sessions"

            coverage_path = out_dir / "source_coverage.json"
            try:
                coverage_path.write_text(
                    json.dumps(
                        {
                            "day": day_str,
                            "brave_used": result.brave_used,
                            "public_browser_used": result.public_browser_used,
                            "browser_skipped": browser_skipped,
                            "browser_skip_reason": browser_skip_reason,
                            "source_stats": source_stats,
                            "coverage_lines": coverage_lines,
                            "raw_count": result.raw_count,
                            "matched_count": result.matched_count,
                            "top_count": len(top),
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
            except OSError as e:
                logger.warning("coverage_write_failed", error=str(e)[:120])

            if request.verbose and browser_skipped:
                print(f"\n⚠ Browser sources skipped: {browser_skip_reason}")
            if request.verbose and coverage_lines:
                print("\nSource coverage:")
                for line in coverage_lines:
                    print(f"  {line}")

            return AgentResult(
                agent_id=self.agent_id,
                success=True,
                message=f"Exported {len(top)} jobs",
                artifacts={
                    "excel": Path(excel_path),
                    "snapshot": Path(snapshot_file),
                    "output_dir": out_dir,
                    "coverage": coverage_path,
                },
                metrics={
                    "top_count": len(top),
                    "strong_matches": strong,
                    "resume_eligible": resume_eligible,
                    "raw_count": result.raw_count,
                    "matched_count": result.matched_count,
                    "profile_match_counts": dict(result.profile_match_counts),
                    "day": day_str,
                    "source_stats": source_stats,
                    "coverage_lines": coverage_lines,
                    "brave_used": result.brave_used,
                    "public_browser_used": result.public_browser_used,
                    "browser_skipped": browser_skipped,
                    "browser_skip_reason": browser_skip_reason,
                },
                errors=list(result.errors),
            )
        except Exception as e:
            logger.error("discovery_agent_failed", error=str(e)[:200])
            return AgentResult(
                agent_id=self.agent_id,
                success=False,
                message=str(e),
                errors=[str(e)],
            )

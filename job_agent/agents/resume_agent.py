"""Resume agent — tailor resumes and cover letters from a matches snapshot."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Awaitable, Callable

from job_agent.agents.contracts import AgentRequest, AgentResult
from job_agent.agents.profiles import DefaultProfileCatalog, ProfileCatalog
from job_agent.logging_config import get_logger
from job_agent.resume.resume_agent import (
    generate_resumes_from_snapshot,
    resolve_matches_snapshot,
)

logger = get_logger(__name__)

GenerateFn = Callable[..., Awaitable[dict[str, Any]]]


class ResumeAgent:
    """Facade around ``generate_resumes_from_snapshot``."""

    def __init__(
        self,
        *,
        profiles: ProfileCatalog | None = None,
        generate: GenerateFn | None = None,
        resolve_snapshot: Callable[..., Path] | None = None,
    ) -> None:
        self._profiles = profiles or DefaultProfileCatalog()
        self._generate = generate or generate_resumes_from_snapshot
        self._resolve_snapshot = resolve_snapshot or resolve_matches_snapshot

    @property
    def agent_id(self) -> str:
        return "resume"

    async def run(self, request: AgentRequest) -> AgentResult:
        try:
            active = self._profiles.load_active()
            if not active:
                return AgentResult(
                    agent_id=self.agent_id,
                    success=False,
                    message="No active resume profiles for resume generation.",
                    errors=["no_active_profiles"],
                )

            snapshot = request.snapshot_path
            if snapshot is None:
                snapshot = self._resolve_snapshot(
                    None,
                    excel=str(request.excel_path) if request.excel_path else None,
                )
            snapshot = Path(snapshot)
            if not snapshot.exists():
                return AgentResult(
                    agent_id=self.agent_id,
                    success=False,
                    message=f"Snapshot not found: {snapshot}",
                    errors=[f"missing_snapshot:{snapshot}"],
                )

            if request.verbose:
                print("=" * 60)
                print("RESUME AGENT")
                print("=" * 60)
                print(f"Matches snapshot: {snapshot}")

            summary = await self._generate(
                snapshot,
                excel_path=request.excel_path,
            )
            artifacts: dict[str, Path] = {"snapshot": snapshot}
            if request.excel_path:
                artifacts["excel"] = Path(request.excel_path)
            out = snapshot.parent
            artifacts["output_dir"] = out

            return AgentResult(
                agent_id=self.agent_id,
                success=True,
                message="Resume generation complete",
                artifacts=artifacts,
                metrics=dict(summary) if isinstance(summary, dict) else {"result": summary},
            )
        except Exception as e:
            logger.error("resume_agent_failed", error=str(e)[:200])
            return AgentResult(
                agent_id=self.agent_id,
                success=False,
                message=str(e),
                errors=[str(e)],
            )

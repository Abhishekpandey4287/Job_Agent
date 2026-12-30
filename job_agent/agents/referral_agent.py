"""Referral agent — contacts + notes from job Excel (Hunter / curated)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Awaitable, Callable

from job_agent.agents.contracts import AgentRequest, AgentResult
from job_agent.agents.profiles import DefaultProfileCatalog, ProfileCatalog
from job_agent.logging_config import get_logger
from job_agent.outreach.referral_service import run_referral_for_excel

logger = get_logger(__name__)

ReferralFn = Callable[..., Awaitable[dict[str, Any]]]


class ReferralAgent:
    """Facade around ``run_referral_for_excel``."""

    def __init__(
        self,
        *,
        profiles: ProfileCatalog | None = None,
        run_referral: ReferralFn | None = None,
    ) -> None:
        self._profiles = profiles or DefaultProfileCatalog()
        self._run_referral = run_referral or run_referral_for_excel

    @property
    def agent_id(self) -> str:
        return "referral"

    async def run(self, request: AgentRequest) -> AgentResult:
        try:
            active = self._profiles.load_active()
            if not active:
                return AgentResult(
                    agent_id=self.agent_id,
                    success=False,
                    message="No active resume profiles for referral research.",
                    errors=["no_active_profiles"],
                )

            excel = request.excel_path
            if excel is None:
                return AgentResult(
                    agent_id=self.agent_id,
                    success=False,
                    message="excel_path is required for the referral agent.",
                    errors=["missing_excel"],
                )
            excel = Path(excel)
            if not excel.exists():
                return AgentResult(
                    agent_id=self.agent_id,
                    success=False,
                    message=f"Excel not found: {excel}",
                    errors=[f"missing_excel:{excel}"],
                )

            if request.verbose:
                print("=" * 60)
                print("REFERRAL AGENT")
                print("=" * 60)
                print(f"Input Excel: {excel}")

            summary = await self._run_referral(
                excel,
                verbose=request.verbose,
                active_profiles=active,
            )
            artifacts: dict[str, Path] = {"excel": excel}
            if summary.get("xlsx"):
                artifacts["referral_xlsx"] = Path(summary["xlsx"])
            if summary.get("md"):
                artifacts["referral_md"] = Path(summary["md"])

            hunter_metrics: dict[str, object] = {}
            try:
                from job_agent.outreach.hunter_client import HunterClient

                hunter = HunterClient()
                hunter_metrics = {
                    "hunter_remaining": hunter.remaining(),
                    "hunter_remaining_month": hunter.remaining_month(),
                    "hunter_remaining_run": hunter.remaining_run(),
                    "hunter_budget": hunter.budget_summary(),
                }
                if request.verbose:
                    print(f"\nHunter budget: {hunter.budget_summary()}")
            except Exception as e:
                hunter_metrics = {"hunter_error": str(e)[:120]}

            return AgentResult(
                agent_id=self.agent_id,
                success=True,
                message=(
                    f"Researched {summary.get('companies', 0)} companies, "
                    f"{summary.get('profiles', 0)} contacts"
                ),
                artifacts=artifacts,
                metrics={
                    "companies": summary.get("companies", 0),
                    "profiles": summary.get("profiles", 0),
                    **hunter_metrics,
                },
            )
        except Exception as e:
            logger.error("referral_agent_failed", error=str(e)[:200])
            return AgentResult(
                agent_id=self.agent_id,
                success=False,
                message=str(e),
                errors=[str(e)],
            )

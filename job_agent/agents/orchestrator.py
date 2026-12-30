"""Sequential multi-agent coordinator (Template Method–style pipeline)."""

from __future__ import annotations

from dataclasses import replace
from typing import Mapping, Sequence

from job_agent.agents.contracts import AgentRequest, AgentResult
from job_agent.agents.protocol import Agent
from job_agent.logging_config import get_logger

logger = get_logger(__name__)


class PipelineOrchestrator:
    """Run agents in order, propagating artifacts between steps.

    - Discovery failure stops the pipeline.
    - Resume / referral failures are recorded; earlier artifacts are kept.
    """

    def __init__(self, agents: Mapping[str, Agent]) -> None:
        self._agents = dict(agents)

    async def run(
        self,
        steps: Sequence[str],
        request: AgentRequest,
    ) -> list[AgentResult]:
        results: list[AgentResult] = []
        current = request

        for step in steps:
            agent = self._agents.get(step)
            if agent is None:
                err = AgentResult(
                    agent_id=step,
                    success=False,
                    message=f"Unknown agent: {step}",
                    errors=[f"unknown_agent:{step}"],
                )
                results.append(err)
                logger.error("orchestrator_unknown_agent", agent=step)
                break

            logger.info("orchestrator_step_start", agent=step)
            result = await agent.run(current)
            results.append(result)
            logger.info(
                "orchestrator_step_done",
                agent=step,
                success=result.success,
                message=result.message[:120],
            )

            if step == "discovery" and not result.success:
                break

            current = _merge_artifacts(current, result)

        return results


def _merge_artifacts(request: AgentRequest, result: AgentResult) -> AgentRequest:
    """Enrich the next request with paths produced by the last agent."""
    excel = result.artifacts.get("excel") or request.excel_path
    snapshot = result.artifacts.get("snapshot") or request.snapshot_path
    output_dir = result.artifacts.get("output_dir") or request.output_dir
    return replace(
        request,
        excel_path=excel,
        snapshot_path=snapshot,
        output_dir=output_dir,
    )

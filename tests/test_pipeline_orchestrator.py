"""PipelineOrchestrator sequencing and artifact handoff."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pytest

from job_agent.agents.contracts import AgentRequest, AgentResult
from job_agent.agents.orchestrator import PipelineOrchestrator


@dataclass
class FakeAgent:
    agent_id: str
    succeed: bool = True
    calls: list[AgentRequest] = field(default_factory=list)

    async def run(self, request: AgentRequest) -> AgentResult:
        self.calls.append(request)
        if not self.succeed:
            return AgentResult(
                agent_id=self.agent_id,
                success=False,
                message="forced failure",
                errors=["forced"],
            )
        artifacts: dict[str, Path] = {}
        if self.agent_id == "discovery":
            artifacts = {
                "excel": Path("/tmp/day/jobs.xlsx"),
                "snapshot": Path("/tmp/day/top_matches.json"),
                "output_dir": Path("/tmp/day"),
            }
        elif self.agent_id == "resume":
            artifacts = {
                "excel": request.excel_path or Path("/tmp/day/jobs.xlsx"),
                "snapshot": request.snapshot_path or Path("/tmp/day/top_matches.json"),
            }
        return AgentResult(
            agent_id=self.agent_id,
            success=True,
            message="ok",
            artifacts=artifacts,
        )


@pytest.mark.asyncio
async def test_orchestrator_runs_in_order_and_passes_artifacts():
    discovery = FakeAgent("discovery")
    resume = FakeAgent("resume")
    referral = FakeAgent("referral")
    orch = PipelineOrchestrator(
        {"discovery": discovery, "resume": resume, "referral": referral}
    )

    results = await orch.run(
        ["discovery", "resume", "referral"],
        AgentRequest(verbose=False),
    )

    assert [r.agent_id for r in results] == ["discovery", "resume", "referral"]
    assert all(r.success for r in results)
    assert resume.calls[0].excel_path == Path("/tmp/day/jobs.xlsx")
    assert resume.calls[0].snapshot_path == Path("/tmp/day/top_matches.json")
    assert referral.calls[0].excel_path == Path("/tmp/day/jobs.xlsx")


@pytest.mark.asyncio
async def test_orchestrator_stops_on_discovery_failure():
    discovery = FakeAgent("discovery", succeed=False)
    resume = FakeAgent("resume")
    orch = PipelineOrchestrator({"discovery": discovery, "resume": resume})

    results = await orch.run(["discovery", "resume"], AgentRequest(verbose=False))

    assert len(results) == 1
    assert results[0].success is False
    assert resume.calls == []


@pytest.mark.asyncio
async def test_orchestrator_continues_after_resume_failure():
    discovery = FakeAgent("discovery")
    resume = FakeAgent("resume", succeed=False)
    referral = FakeAgent("referral")
    orch = PipelineOrchestrator(
        {"discovery": discovery, "resume": resume, "referral": referral}
    )

    results = await orch.run(
        ["discovery", "resume", "referral"],
        AgentRequest(verbose=False),
    )

    assert [r.agent_id for r in results] == ["discovery", "resume", "referral"]
    assert results[0].success is True
    assert results[1].success is False
    assert results[2].success is True
    # Referral still receives discovery artifacts via merge from failed resume
    # (resume failure keeps prior request paths when resume produced none)
    assert referral.calls[0].excel_path == Path("/tmp/day/jobs.xlsx")

"""Agent factory — Open/Closed registration of the three core agents."""

from __future__ import annotations

from typing import Mapping

from job_agent.agents.discovery_agent import DiscoveryAgent
from job_agent.agents.orchestrator import PipelineOrchestrator
from job_agent.agents.protocol import Agent
from job_agent.agents.referral_agent import ReferralAgent
from job_agent.agents.resume_agent import ResumeAgent

# Preset step lists aligned with job_platform allowlist semantics.
PRESET_STEPS: dict[str, list[str]] = {
    "discovery": ["discovery"],
    "resume": ["resume"],
    "referral": ["referral"],
    "full_pipeline": ["discovery", "resume"],  # morning: skip referral
}


def create_agent(agent_id: str) -> Agent:
    """Construct a production agent by id."""
    key = (agent_id or "").strip().lower()
    if key == "discovery":
        return DiscoveryAgent()
    if key == "resume":
        return ResumeAgent()
    if key == "referral":
        return ReferralAgent()
    raise KeyError(f"Unknown agentId: {agent_id}")


def create_agents(ids: list[str] | None = None) -> dict[str, Agent]:
    keys = ids or ["discovery", "resume", "referral"]
    return {k: create_agent(k) for k in keys}


def create_default_orchestrator(
    agents: Mapping[str, Agent] | None = None,
) -> PipelineOrchestrator:
    return PipelineOrchestrator(agents or create_agents())


def steps_for_preset(preset: str) -> list[str]:
    key = (preset or "").strip().lower()
    if key not in PRESET_STEPS:
        raise KeyError(f"Unknown pipeline preset: {preset}")
    return list(PRESET_STEPS[key])

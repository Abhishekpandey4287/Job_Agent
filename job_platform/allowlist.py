"""Allowlisted agent → argv mapping. Never execute arbitrary shell."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class AgentSpec:
    agent_id: str
    description: str
    argv: List[str]
    exclusive: bool = True


# Relative to project root (/app in container).
AGENTS: Dict[str, AgentSpec] = {
    "full_pipeline": AgentSpec(
        agent_id="full_pipeline",
        description="Morning workflow: discovery + resume; skip referral",
        argv=["scripts/run_full_search.py", "--with-resume", "--skip-referral"],
        exclusive=True,
    ),
    "discovery": AgentSpec(
        agent_id="discovery",
        description="Discovery + Excel only (no resume prompt answers no via EOF)",
        argv=["scripts/run_full_search.py", "--skip-referral"],
        exclusive=True,
    ),
    "resume": AgentSpec(
        agent_id="resume",
        description="Resume agent for today's top matches",
        argv=["scripts/run_resume_agent.py", "--yes"],
        exclusive=True,
    ),
    "referral": AgentSpec(
        agent_id="referral",
        description="Referral agent (Hunter/web); independent of morning",
        argv=["scripts/run_referral_agent.py", "--yes"],
        exclusive=True,
    ),
}


def get_agent(agent_id: str) -> AgentSpec:
    if agent_id not in AGENTS:
        raise KeyError(f"Unknown agentId: {agent_id}")
    return AGENTS[agent_id]

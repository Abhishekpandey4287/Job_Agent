"""Three-agent composition layer (discovery, resume, referral).

Canonical execution path for morning and standalone runs. Agents share
``AgentRequest`` / ``AgentResult`` contracts and are coordinated by
``PipelineOrchestrator``. ``DailyPipeline`` is a thin shim over this layer.
"""

from __future__ import annotations

from job_agent.agents.contracts import AgentRequest, AgentResult
from job_agent.agents.factory import PRESET_STEPS, create_agent, create_default_orchestrator
from job_agent.agents.orchestrator import PipelineOrchestrator
from job_agent.agents.protocol import Agent

__all__ = [
    "Agent",
    "AgentRequest",
    "AgentResult",
    "PRESET_STEPS",
    "PipelineOrchestrator",
    "create_agent",
    "create_default_orchestrator",
]

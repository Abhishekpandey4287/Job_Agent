"""Agent Protocol — Interface Segregation for independently executable agents."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_agent.agents.contracts import AgentRequest, AgentResult


@runtime_checkable
class Agent(Protocol):
    """Small focused interface: identity + one async run method."""

    @property
    def agent_id(self) -> str: ...

    async def run(self, request: AgentRequest) -> AgentResult: ...

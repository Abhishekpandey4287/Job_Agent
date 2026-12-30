"""Agent Protocol contracts and structural compliance."""

from __future__ import annotations

from pathlib import Path

import pytest

from job_agent.agents.contracts import AgentRequest, AgentResult
from job_agent.agents.discovery_agent import DiscoveryAgent
from job_agent.agents.factory import PRESET_STEPS, create_agent, steps_for_preset
from job_agent.agents.protocol import Agent
from job_agent.agents.referral_agent import ReferralAgent
from job_agent.agents.resume_agent import ResumeAgent


def test_agent_request_is_frozen():
    from dataclasses import FrozenInstanceError

    req = AgentRequest(verbose=False)
    with pytest.raises(FrozenInstanceError):
        req.verbose = True  # type: ignore[misc]


def test_agent_result_artifact_helper(tmp_path: Path):
    excel = tmp_path / "jobs.xlsx"
    excel.write_text("x", encoding="utf-8")
    result = AgentResult(
        agent_id="discovery",
        success=True,
        artifacts={"excel": excel},
    )
    assert result.artifact("excel") == excel
    assert result.artifact("missing") is None


def test_concrete_agents_satisfy_protocol():
    for cls in (DiscoveryAgent, ResumeAgent, ReferralAgent):
        agent = cls()
        assert isinstance(agent, Agent)
        assert isinstance(agent.agent_id, str)


def test_create_agent_factory():
    assert create_agent("discovery").agent_id == "discovery"
    assert create_agent("resume").agent_id == "resume"
    assert create_agent("referral").agent_id == "referral"
    with pytest.raises(KeyError):
        create_agent("not-real")


def test_preset_steps_match_allowlist_semantics():
    assert steps_for_preset("full_pipeline") == ["discovery", "resume"]
    assert steps_for_preset("discovery") == ["discovery"]
    assert "referral" not in PRESET_STEPS["full_pipeline"]

"""Isolated agent runs with mocked heavy dependencies."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from job_agent.agents.contracts import AgentRequest
from job_agent.agents.discovery_agent import DiscoveryAgent
from job_agent.agents.referral_agent import ReferralAgent
from job_agent.agents.resume_agent import ResumeAgent


class _FakeCatalog:
    def __init__(self, profiles: list | None = None):
        self._profiles = profiles if profiles is not None else [
            SimpleNamespace(id="android", label="Android", priority=1)
        ]

    def load_active(self):
        return self._profiles

    def profile_based_agent_enabled(self) -> bool:
        return True

    def role_allowed(self, role, profiles) -> bool:
        return True


class _FakeStats:
    def format_summary(self, **kwargs) -> str:
        return "summary"

    def format_health(self) -> str:
        return "health"


class _FakeRepo:
    def upsert_job(self, *args, **kwargs):
        return None

    def close(self):
        return None


@pytest.mark.asyncio
async def test_discovery_agent_with_mocked_discover(tmp_path: Path, monkeypatch):
    from job_agent.discovery.orchestrator import DiscoveryResult
    from job_agent.schemas import (
        JobMatch,
        MatchCategory,
        NormalizedJob,
    )

    out = tmp_path / "output"
    out.mkdir()

    job = NormalizedJob(
        job_id="j1",
        source="test",
        title="Android Engineer",
        company="Acme",
        location="Mumbai",
        location_tier=1,
        job_url="https://example.com/1",
    )
    match = JobMatch(
        job=job,
        match_score=85.0,
        match_category=MatchCategory.STRONG,
        match_explanation="fit",
        matching_skills=["Kotlin"],
        missing_requirements=[],
    )

    async def fake_discover(*, cdp_url: str = ""):
        return DiscoveryResult(
            top_rows=[(match, "ANDROID", "Android")],
            raw_count=1,
            normalized_count=1,
            deduped_count=1,
            matched_count=1,
            profile_match_counts={"android": 1},
            stats=_FakeStats(),
            errors=[],
            queries_used=["android"],
            locations_used=["Mumbai"],
            profiles=[],
            sources_attempted=1,
            sources_successful=1,
        )

    monkeypatch.setattr(
        "job_agent.agents.discovery_agent.exclude_known_jobs",
        lambda top, *_a, **_k: SimpleNamespace(
            kept=top, workbooks=[], removed_seen=0, removed_applied=0, samples=[]
        ),
    )
    monkeypatch.setattr(
        "job_agent.agents.discovery_agent.init_db",
        lambda: None,
    )
    monkeypatch.setattr(
        "job_agent.agents.discovery_agent.save_matches_snapshot",
        lambda out_dir, rows: out_dir / "top_matches.json",
    )

    class _FakeExporter:
        def export_dual_track(self, *args, **kwargs):
            path = args[1]
            Path(path).write_text("xlsx", encoding="utf-8")

    settings = SimpleNamespace(
        output_dir=str(out),
        resume_generation_threshold=75,
        top_jobs_priority_score=70,
        top_jobs_count=0,
        job_recency_hours=24,
    )

    agent = DiscoveryAgent(
        settings=settings,  # type: ignore[arg-type]
        profiles=_FakeCatalog(),
        discover=fake_discover,
        repository_factory=_FakeRepo,
        exporter=_FakeExporter(),  # type: ignore[arg-type]
    )
    result = await agent.run(AgentRequest(verbose=False, day=None))
    # day defaults inside agent via date.today when None — still ok
    assert result.agent_id == "discovery"
    assert result.success is True
    assert "excel" in result.artifacts
    assert "snapshot" in result.artifacts
    assert result.metrics["top_count"] == 1


@pytest.mark.asyncio
async def test_resume_agent_with_mocked_generate(tmp_path: Path):
    snap = tmp_path / "top_matches.json"
    snap.write_text("[]", encoding="utf-8")

    async def fake_generate(snapshot, *, excel_path=None):
        return {"generated": 2, "strong": 1}

    agent = ResumeAgent(profiles=_FakeCatalog(), generate=fake_generate)
    result = await agent.run(
        AgentRequest(snapshot_path=snap, verbose=False),
    )
    assert result.success is True
    assert result.metrics["generated"] == 2


@pytest.mark.asyncio
async def test_referral_agent_with_mocked_service(tmp_path: Path):
    excel = tmp_path / "jobs.xlsx"
    excel.write_text("x", encoding="utf-8")
    xlsx = tmp_path / "referral_profiles.xlsx"
    md = tmp_path / "referral_profiles.md"

    async def fake_referral(excel_path, *, verbose=True, active_profiles=None):
        xlsx.write_text("x", encoding="utf-8")
        md.write_text("m", encoding="utf-8")
        return {
            "companies": 3,
            "profiles": 5,
            "xlsx": xlsx,
            "md": md,
        }

    agent = ReferralAgent(profiles=_FakeCatalog(), run_referral=fake_referral)
    result = await agent.run(AgentRequest(excel_path=excel, verbose=False))
    assert result.success is True
    assert result.metrics["companies"] == 3
    assert result.artifact("referral_xlsx") == xlsx


@pytest.mark.asyncio
async def test_resume_agent_fails_without_snapshot():
    agent = ResumeAgent(
        profiles=_FakeCatalog(),
        resolve_snapshot=lambda *a, **k: (_ for _ in ()).throw(
            FileNotFoundError("no snapshot")
        ),
    )
    result = await agent.run(AgentRequest(verbose=False))
    assert result.success is False

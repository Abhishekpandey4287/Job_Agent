"""Preference filters and company cool-down knobs."""

from job_agent.config import Settings
from job_agent.matching.preferences import filter_by_preferences, passes_preferences
from job_agent.schemas import EmploymentType, NormalizedJob, SeniorityLevel


def _job(**kwargs) -> NormalizedJob:
    base = dict(
        job_id="j1",
        source="test",
        title="Android Engineer",
        company="Acme Corp",
        location="Mumbai",
        job_url="https://example.com/1",
        location_tier=1,
        employment_type=EmploymentType.FULL_TIME,
        seniority=SeniorityLevel.MID,
        salary="18 LPA",
    )
    base.update(kwargs)
    return NormalizedJob(**base)


def test_excluded_company():
    settings = Settings(excluded_companies="Acme,BadCo")
    ok, reason = passes_preferences(_job(), settings)
    assert ok is False
    assert "excluded_company" in reason


def test_min_salary_filter():
    settings = Settings(min_salary_lpa=20)
    ok, reason = passes_preferences(_job(salary="12-15 LPA"), settings)
    assert ok is False
    assert "salary_below_min" in reason


def test_blocked_seniority():
    settings = Settings(blocked_seniority="INTERN,JUNIOR")
    ok, reason = passes_preferences(_job(seniority=SeniorityLevel.INTERN), settings)
    assert ok is False
    assert "blocked_seniority" in reason


def test_filter_keeps_valid():
    settings = Settings(excluded_companies="NoMatch", min_salary_lpa=10)
    kept = filter_by_preferences([_job()], settings)
    assert len(kept) == 1

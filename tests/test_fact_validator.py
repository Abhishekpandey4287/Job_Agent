"""Hard resume fact validation."""

from job_agent.resume.fact_validator import validate_and_sanitize
from job_agent.schemas import (
    ContactInfo,
    MasterResume,
    TailoredResume,
    WorkExperience,
)


def _master() -> MasterResume:
    return MasterResume(
        contact=ContactInfo(name="Abhishek", email="a@example.com", phone="+91"),
        profile_summary="Android engineer with Kotlin experience.",
        total_experience_years=3.0,
        experience=[
            WorkExperience(
                company="Percipere",
                title="Software Engineer",
                start_date="2022",
                end_date="Present",
                bullets=["Built Android apps with Kotlin"],
            )
        ],
        projects=[],
        technical_skills={"Android": ["Kotlin", "Jetpack Compose"], "Backend": ["Java"]},
        education=[],
        certifications=[],
    )


def test_strips_unknown_skills():
    master = _master()
    draft = TailoredResume(
        job_id="1",
        company="Acme",
        job_title="Android Engineer",
        profile_summary=master.profile_summary,
        experience=master.experience,
        projects=[],
        technical_skills={"Android": ["Kotlin", "SwiftUI", "Flutter"]},
        education=[],
        certifications=[],
    )
    result = validate_and_sanitize(master, draft)
    flat = [s for items in result.tailored.technical_skills.values() for s in items]
    assert "Kotlin" in flat
    assert "SwiftUI" not in flat
    assert "Flutter" not in flat
    assert "SwiftUI" in result.stripped_skills


def test_allows_implied_skills():
    master = _master()
    draft = TailoredResume(
        job_id="1",
        company="Acme",
        job_title="Android Engineer",
        profile_summary=master.profile_summary,
        experience=master.experience,
        projects=[],
        technical_skills={"Android": ["View Binding"]},
        education=[],
        certifications=[],
    )
    result = validate_and_sanitize(master, draft, allow_implied=["View Binding"])
    flat = [s for items in result.tailored.technical_skills.values() for s in items]
    assert "View Binding" in flat


def test_resets_profile_summary_to_master():
    master = _master()
    draft = TailoredResume(
        job_id="1",
        company="Acme",
        job_title="Android Engineer",
        profile_summary="As a Software Engineer III at Acme I invented metrics.",
        experience=master.experience,
        projects=[],
        technical_skills={"Android": ["Kotlin"]},
        education=[],
        certifications=[],
    )
    result = validate_and_sanitize(master, draft)
    assert result.tailored.profile_summary == master.profile_summary
    assert "profile_summary_reset_to_master" in result.warnings

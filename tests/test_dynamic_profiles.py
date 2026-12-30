"""Exercise profile-driven discovery with local fixtures and no external calls."""

import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from job_agent.discovery import orchestrator
from job_agent.matching.company_quality import screen_jobs
from job_agent.matching.multi_profile import score_job_multi
from job_agent.normalization.filters import normalize_job
from job_agent.profiles import load_profiles
from job_agent.profiles.query_generator import generate_all_queries, generate_web_search_queries
from job_agent.resume.resume_agent import load_matches_snapshot, save_matches_snapshot
from job_agent.schemas import RawJob


@pytest.fixture
def folders(tmp_path, monkeypatch):
    root = tmp_path / "profiles"
    for name in ("1-AI", "2-Android", "3-Data-Analyst"):
        folder = root / name
        folder.mkdir(parents=True)
        (folder / "master.tex").write_text(
            r"""\author{Sam Example}
\section{Profile}
Engineer with 3 years of experience.
\section{Technical Skills}
\sk{Tools}{Python, PyTorch, TensorFlow, SQL}
\section{Experience}
\role{Example}{}{Backend Developer}{2020 -- 2023}
""",
            encoding="utf-8",
        )
    monkeypatch.setattr("job_agent.profiles.PROJECT_ROOT", tmp_path)
    monkeypatch.setenv("PROFILE_BASED_AGENT", "true")
    monkeypatch.setenv("PROFILE_AI", "true")
    monkeypatch.setenv("PROFILE_ANDROID", "false")
    monkeypatch.delenv("PROFILE_DATA_ANALYST", raising=False)
    return root


def _raw(title="AI Engineer", **kwargs):
    values = dict(
        title=title,
        source="fixture",
        location="Mumbai",
        company="Acme",
        job_url="https://jobs.example.com/1",
        description="Build models using Python and PyTorch.",
    )
    return RawJob(**{**values, **kwargs})


def test_only_selected_profiles_and_non_destructive_generation(folders, monkeypatch):
    (ai,) = load_profiles(folders)
    assert ai.id == "ai" and ai.priority == 1
    assert ai.resume.technical_skills["Tools"][1] == "PyTorch"
    meta = ai.path / "profile.json"
    assert json.loads(meta.read_text())["title_hints"][0] == "AI Engineer"
    assert (ai.path / "master_resume.json").exists()
    custom = '{"id":"ai","priority":9,"title_hints":["Research Scientist"]}'
    meta.write_text(custom)
    assert load_profiles(folders)[0].priority == 1
    assert meta.read_text() == custom
    monkeypatch.setenv("PROFILE_AI", "false")
    assert load_profiles(folders) == []
    monkeypatch.setenv("PROFILE_BASED_AGENT", "false")
    profiles = load_profiles(folders)
    assert [p.id for p in profiles] == ["ai", "android", "data-analyst"]
    assert generate_all_queries(profiles)[:3] == [
        "Research Scientist",
        "Android Developer",
        "Data Analyst",
    ]
    assert "Data Analyst" in generate_web_search_queries(profiles)[2]
    analyst = score_job_multi(normalize_job(_raw("Data Analyst")), profiles)
    assert analyst[0].job.matched_profiles == ["data-analyst"]


async def test_ai_discovery_through_snapshot(folders, monkeypatch, tmp_path):
    profiles = load_profiles(folders)
    monkeypatch.setattr(orchestrator, "load_profiles", lambda: profiles)
    settings = orchestrator.get_settings()
    for key, value in dict(
        enable_company_career_discovery=False,
        enable_career_portal_resolution=False,
        min_salary_lpa=0,
        excluded_companies="",
        trusted_companies="",
        top_jobs_priority_score=70,
        min_match_score=0,
    ).items():
        monkeypatch.setattr(settings, key, value)

    async def jobs(ctx):
        assert ctx.queries[0] == "AI Engineer"
        assert not any("Backend" in q or "Android" in q for q in ctx.queries)
        return [
            _raw(description="Pay a registration fee to apply. Python and PyTorch required."),
            _raw(date_posted=datetime.utcnow() - timedelta(hours=60)),
            _raw(company="Undated", job_url="https://jobs.example.com/4"),
            _raw(company="Old", job_url="https://jobs.example.com/5",
                 date_posted=datetime.utcnow() - timedelta(days=4)),
            _raw("Android Developer", job_url="https://jobs.example.com/2"),
            _raw("Retail Manager", job_url="https://jobs.example.com/3"),
        ]

    monkeypatch.setattr(orchestrator, "parallel_collectors", lambda ctx: [jobs(ctx)])
    result = await orchestrator.run_discovery()
    assert result.profile_match_counts == {"ai": 1}
    snapshot = save_matches_snapshot(tmp_path, result.top_rows)
    ((match, track, label),) = load_matches_snapshot(snapshot)
    assert (track, label) == ("AI", "AI")
    assert match.job.matched_profiles == ["ai"]
    assert match.score_breakdown.role_alignment == 20
    assert "PyTorch" in match.matching_skills
    assert match.job.description.startswith("Build models")


@pytest.mark.parametrize(
    "fields",
    [
        {"company": "Unknown"},
        {"company": "Confidential"},
        {"application_url": "https://wa.me/123"},
        {"description": "Pay a refundable security deposit before joining."},
        {"description": "Registration fee: ₹500"},
        {"description": "Guaranteed placement!"},
        {"application_url": "javascript:void(0)"},
    ],
)
def test_recruitment_spam(fields):
    assert screen_jobs([_raw(**fields)], SimpleNamespace()) == []


def test_employer_list_and_genuine_warning():
    job = _raw(description="We never ask you to pay a registration fee. Beware of fraud.")
    settings = SimpleNamespace(trusted_companies="ACME, Other")
    assert screen_jobs([job, _raw(company="Acme Fake")], settings) == [job]
    settings.excluded_companies = "acme"
    assert screen_jobs([job], settings) == []


def test_custom_profile_through_excel_and_referral(folders, tmp_path):
    from job_agent.ai.llm_service import LLMService
    from job_agent.export.excel_exporter import ExcelExporter
    from job_agent.outreach.referral_research import build_referral_message, load_jobs_from_excel

    (ai,) = load_profiles(folders)
    assert ai.resume.contact.name == "Sam Example"
    assert not ai.resume.education
    assert score_job_multi(normalize_job(_raw("Retail Engineer")), [ai]) is None
    row = score_job_multi(normalize_job(_raw("Machine Learning Engineer")), [ai])
    path = ExcelExporter().export_dual_track([row], tmp_path / "report.xlsx")
    (target,) = load_jobs_from_excel(path)
    assert target.role_category == "AI"
    note = build_referral_message(
        "Jo", "Engineer", target.company, target.job_title, target.role_category, "Potential"
    )
    letter = LLMService()._template_cover_letter(ai.resume, row[0])
    assert "Machine Learning Engineer" in note
    assert "Sam Example" in letter
    assert "Android" not in note + letter
    assert "Kotlin" not in note + letter


def test_priority_before_diversification(folders):
    profiles = load_profiles(folders, respect_agent_flags=False)
    rows = [score_job_multi(normalize_job(_raw()), profiles) for _ in range(5)]
    for match, _, _ in rows:
        match.match_score = 75
    android = score_job_multi(normalize_job(_raw("Android Developer", company="Other")), profiles)
    android[0].match_score = 95
    selected = orchestrator._select_top_jobs(
        [android, *rows],
        5,
        profile_priority={"ai": 1, "android": 2},
    )
    assert [label for _, _, label in selected] == ["AI"] * 5


def test_plain_latex_skills_and_missing_identity():
    from job_agent.resume.tex_to_json import tex_to_master_resume

    resume = tex_to_master_resume(r"\section*{Skills} \textbf{ML:} PyTorch, Python")
    assert resume.technical_skills == {"ML": ["PyTorch", "Python"]}
    assert resume.contact.name == resume.contact.email == ""
    assert not resume.education


def test_plain_template_does_not_require_custom_macros():
    from job_agent.resume.latex_generator import _emphasize_keywords, _inject_skills

    template = r"\section{Technical Skills}Python\section{Experience}Built APIs in Python."
    assert _inject_skills(template, {"Languages": ["Python"]}) == template
    assert _emphasize_keywords(template, ["Python"]).endswith(r"Built APIs in \textbf{Python}.")

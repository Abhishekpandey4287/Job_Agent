"""Env toggles that control which resume profiles agents execute against."""

from job_agent.profiles import (
    _profile_allowed,
    load_profiles,
    profile_agent_flags,
    role_allowed_by_profiles,
)


def test_flag_file_parses_profile_based_agent(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        "PROFILE_BASED_AGENT=false\n"
        "PROFILE_ANDROID=true\n"
        "PROFILE_BACKEND=false\n"
        "PROFILE_JAVA=true\n",
        encoding="utf-8",
    )
    master, flags = profile_agent_flags(env)
    assert master is False
    assert flags["android"] is True
    assert flags["backend"] is False
    assert flags["java"] is True


def test_legacy_profile_based_search_alias(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        "PROFILE_BASED_SEARCH=true\n"
        "PROFILE_ANDROID=false\n",
        encoding="utf-8",
    )
    master, flags = profile_agent_flags(env)
    assert master is True
    assert flags["android"] is False


def test_profile_based_agent_takes_precedence_over_legacy(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        "PROFILE_BASED_SEARCH=false\n"
        "PROFILE_BASED_AGENT=true\n"
        "PROFILE_ANDROID=true\n",
        encoding="utf-8",
    )
    master, flags = profile_agent_flags(env)
    assert master is True
    assert flags["android"] is True


def test_profile_allowed_respects_master_and_per_profile_flag():
    flags = {"android": True, "backend": False}
    # Master on → honor per-profile flags
    assert _profile_allowed({"android", "1-android"}, True, flags) is True
    assert _profile_allowed({"backend", "2-backend"}, True, flags) is False
    # Master off → every profile allowed (flags ignored)
    assert _profile_allowed({"android"}, False, flags) is True
    assert _profile_allowed({"backend", "2-backend"}, False, flags) is True
    # A profile with no line stays off when master is on
    assert _profile_allowed({"flutter", "3-flutter"}, True, flags) is False


def test_load_profiles_skips_flagged_off(monkeypatch):
    monkeypatch.setattr(
        "job_agent.profiles.profile_agent_flags",
        lambda env_path=None: (True, {"backend": False, "android": True}),
    )
    ids = [p.id for p in load_profiles()]
    assert "android" in ids
    assert "backend" not in ids


def test_load_profiles_master_off_loads_all(monkeypatch):
    """PROFILE_BASED_AGENT=false → all profiles, ignoring PROFILE_* flags."""
    monkeypatch.setattr(
        "job_agent.profiles.profile_agent_flags",
        lambda env_path=None: (False, {"android": False, "backend": False}),
    )
    ids = [p.id for p in load_profiles()]
    assert "android" in ids
    assert "backend" in ids


def test_load_profiles_respect_agent_flags_false_loads_all(monkeypatch):
    """Admin/tests can force every template regardless of .env."""
    monkeypatch.setattr(
        "job_agent.profiles.profile_agent_flags",
        lambda env_path=None: (True, {"android": False, "backend": True}),
    )
    search_ids = [p.id for p in load_profiles()]
    assert "android" not in search_ids
    assert "backend" in search_ids

    template_ids = [p.id for p in load_profiles(respect_agent_flags=False)]
    assert "android" in template_ids
    assert "backend" in template_ids


def test_profiles_sorted_by_priority():
    profiles = load_profiles(respect_agent_flags=False)
    assert profiles
    priorities = [p.priority for p in profiles]
    assert priorities == sorted(priorities)


def test_parse_folder_name_prefix_and_suffix():
    from job_agent.profiles import parse_profile_folder_name

    assert parse_profile_folder_name("1-Android") == (1, "android", "Android")
    assert parse_profile_folder_name("Android-1")[:2] == (1, "android")
    assert parse_profile_folder_name("Java-2")[:2] == (2, "java")
    assert parse_profile_folder_name("2-Backend")[:2] == (2, "backend")


def test_role_allowed_by_profiles():
    profiles = load_profiles(respect_agent_flags=False)
    android = next((p for p in profiles if p.id == "android"), None)
    backend = next((p for p in profiles if p.id == "backend"), None)
    assert android is not None
    assert role_allowed_by_profiles("Android", [android]) is True
    assert role_allowed_by_profiles("Backend", [android]) is False
    if backend:
        assert role_allowed_by_profiles("Backend", [backend]) is True
        assert role_allowed_by_profiles("HYBRID", [android, backend]) is True


def test_backend_tex_builds_resume_json():
    from pathlib import Path

    from job_agent.resume.tex_to_json import tex_to_master_resume

    tex = Path("data/resume/profiles/2-Backend/master.tex").read_text(encoding="utf-8")
    resume = tex_to_master_resume(tex)
    assert "Java" in resume.profile_summary
    assert resume.total_experience_years == 2
    assert len(resume.experience) >= 1
    assert any("Spring" in " ".join(resume.technical_skills.get(k, [])) for k in resume.technical_skills)
    assert resume.contact.name

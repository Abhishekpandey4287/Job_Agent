from job_platform.allowlist import AGENTS, get_agent


def test_allowlist_contains_canonical_agents():
    assert set(AGENTS) >= {
        "full_pipeline",
        "discovery",
        "resume",
        "referral",
    }
    assert "product_java" not in AGENTS


def test_full_pipeline_argv():
    spec = get_agent("full_pipeline")
    assert spec.argv == [
        "scripts/run_full_search.py",
        "--with-resume",
        "--skip-referral",
    ]


def test_unknown_agent_raises():
    try:
        get_agent("not-a-real-agent")
        assert False, "expected KeyError"
    except KeyError:
        pass

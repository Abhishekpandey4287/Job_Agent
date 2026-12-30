"""Source coverage serialization for operator visibility."""

from job_agent.discovery.source_stats import DiscoveryStatsCollector


def test_to_dict_and_coverage_lines():
    stats = DiscoveryStatsCollector()
    stats.record_success("adzuna", 12)
    stats.record_blocked("naukri", "captcha")
    stats.record_disabled("linkedin", "not configured")

    data = stats.to_dict()
    assert data["total_sources"] == 3
    assert data["successful"] == 1
    assert data["blocked"] == 1
    assert data["disabled"] == 1
    assert any(s["name"] == "adzuna" for s in data["sources"])

    lines = stats.coverage_lines()
    assert lines
    assert any("naukri" in line for line in lines)

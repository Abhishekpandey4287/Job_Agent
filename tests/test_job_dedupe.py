from job_agent.normalization.dedupe import deduplicate_jobs_aggressive
from job_agent.schemas import NormalizedJob


def _job(key, url, **fields):
    return NormalizedJob(
        job_id=key,
        source=key,
        title="Developer",
        company="Acme",
        job_url=url,
        location=fields.pop("location", "Mumbai"),
        **fields,
    )


def test_distinct_requisitions_and_tracking_duplicates():
    base = "https://example.com/jobs?jobId="
    jobs = [_job("a", base + "1"), _job("b", base + "2"), _job("c", base + "1&utm=x")]
    assert [j.job_id for j in deduplicate_jobs_aggressive(jobs)] == ["a", "b"]


def test_preferred_ats_keeps_longer_description_and_separate_cities():
    jobs = [
        _job("a", "https://example.com/jobs/1", description="full description"),
        _job("b", "https://boards.greenhouse.io/acme/jobs/2", description="short"),
        _job("c", "https://example.com/jobs/3", location="Navi Mumbai"),
    ]
    winner, other = deduplicate_jobs_aggressive(jobs)
    assert winner.job_id == "b"
    assert winner.description == "full description"
    assert other.job_id == "c"


def test_merged_job_id_still_matches_after_url_change():
    jobs = [
        _job("a", "https://example.com/jobs/1"),
        _job("b", "https://example.com/jobs/1"),
        _job("b", "https://example.com/jobs/2", location="Pune"),
    ]
    assert len(deduplicate_jobs_aggressive(jobs)) == 1

"""India geo / remote eligibility for discovery sources."""

from job_agent.discovery.india_eligibility import (
    greenhouse_is_remote,
    greenhouse_office_requirement,
    is_german_domestic_remote,
    is_india_location,
    location_restrictions_include_india,
    remote_open_to_india,
    should_keep_for_india_candidate,
)


def test_india_city_locations():
    assert is_india_location("Noida, Uttar Pradesh, India")
    assert is_india_location("Bengaluru, Karnataka, India")
    assert not is_india_location("Remote US")
    assert not is_india_location("Berlin")


def test_himalayas_location_restrictions():
    assert location_restrictions_include_india([])
    assert location_restrictions_include_india(["India"])
    assert location_restrictions_include_india(["United States", "India", "Canada"])
    assert not location_restrictions_include_india(["United States"])
    assert not location_restrictions_include_india(["Germany", "United Kingdom"])
    # Avoid matching \"British Indian Ocean Territory\" as India.
    assert not location_restrictions_include_india(["British Indian Ocean Territory"])


def test_himalayas_keep_uses_restrictions():
    assert should_keep_for_india_candidate(
        title="Backend Engineer",
        is_remote=True,
        location_restrictions=["India"],
    )
    assert not should_keep_for_india_candidate(
        title="Inside Sales",
        is_remote=True,
        location_restrictions=["United States"],
    )
    assert should_keep_for_india_candidate(
        title="Remote Worldwide Eng",
        description="No location restrictions",
        is_remote=True,
        location_restrictions=[],
    )


def test_arbeitnow_rejects_german_domestic_remote():
    assert is_german_domestic_remote(
        "Berlin",
        "100% Remotearbeit, arbeiten von überall aus Deutschland möglich. Gehalt 3500€",
        "Marketing Manager (m/w/d)",
    )
    assert not should_keep_for_india_candidate(
        location="Berlin",
        description="arbeiten von überall aus Deutschland möglich",
        title="Marketing Manager (m/w/d)",
        is_remote=True,
    )


def test_remote_worldwide_allowed():
    assert remote_open_to_india(
        location="Remote",
        description="This role is fully remote worldwide. We are hiring worldwide.",
        require_explicit_remote_signal=True,
    )
    assert remote_open_to_india(
        location="Remote Worldwide",
        description="",
        require_explicit_remote_signal=True,
    )
    assert remote_open_to_india(
        location="Remote - India",
        description="",
        require_explicit_remote_signal=True,
    )
    # Marketing \"outcomes worldwide\" must not count as geo eligibility.
    assert not remote_open_to_india(
        location="Remote",
        description="Improving patient outcomes worldwide. Remote-first team.",
        require_explicit_remote_signal=True,
    )


def test_title_market_overrides_bad_location_field():
    assert not should_keep_for_india_candidate(
        location="India",
        title="Senior Solutions Engineer | Germany | Remote",
        tags="Solutions Engineering (EMEA)",
        is_remote=True,
    )
    assert not should_keep_for_india_candidate(
        location="India",
        title="Head of Communications - EMEA",
        is_remote=True,
    )


def test_remote_us_and_europe_excluded():
    assert not remote_open_to_india(
        location="Remote US",
        description="Must be located in the United States.",
        require_explicit_remote_signal=True,
    )
    assert not remote_open_to_india(
        location="Remote - EMEA",
        description="Remote across Europe only.",
        require_explicit_remote_signal=True,
    )
    assert not should_keep_for_india_candidate(
        location="Remote USA",
        description="",
        title="Principal Product Manager",
        is_remote=True,
    )


def test_ambiguous_remote_not_assumed_eligible():
    assert not should_keep_for_india_candidate(
        location="Remote",
        description="Join our engineering team.",
        title="Software Engineer",
        is_remote=True,
    )


def test_sumologic_style_greenhouse_metadata():
    metadata = [
        {"name": "Budgeted Comp Split", "value": None},
        {"name": "Office Requirement", "value": "Remote"},
    ]
    assert greenhouse_office_requirement(metadata) == "Remote"
    assert greenhouse_is_remote("Noida, Uttar Pradesh, India", metadata)
    assert should_keep_for_india_candidate(
        location="Noida, Uttar Pradesh, India",
        description="Sr Data Engineer-Noida(Hybrid)",
        title="Senior Data Engineer",
        is_remote=True,
    )
    assert not should_keep_for_india_candidate(
        location="Remote US - Southern California",
        description="",
        title="Account Executive III",
        is_remote=True,
    )
    assert should_keep_for_india_candidate(
        location="Bangalore, Karnataka, India",
        description="",
        title="Technical Account Manager",
        is_remote=False,
    )

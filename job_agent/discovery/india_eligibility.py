"""India location and remote-eligibility checks for discovery adapters.

Prefer structured metadata (country lists, ATS location fields) over loose
keywords like \"Remote\" or \"Worldwide\". Used by Arbeitnow, Himalayas,
Greenhouse, and shared normalization helpers.
"""

from __future__ import annotations

import re
from typing import Iterable, Optional, Sequence

# Cities / regions that mean the role is based in India.
INDIA_LOCATION_TOKENS: tuple[str, ...] = (
    "india",
    "bharat",
    "bengaluru",
    "bangalore",
    "hyderabad",
    "pune",
    "mumbai",
    "navi mumbai",
    "thane",
    "delhi",
    "new delhi",
    "ncr",
    "noida",
    "gurgaon",
    "gurugram",
    "chennai",
    "kolkata",
    "ahmedabad",
    "jaipur",
    "kochi",
    "coimbatore",
    "chandigarh",
    "indore",
    "remote india",
    "india remote",
    "india-based",
    "based in india",
    "work from india",
    "working from india",
)

# Explicit allow signals for remote roles open to Indian residents.
# Prefer precise phrases — bare \"worldwide\" matches marketing copy too often.
WORLDWIDE_ALLOW_TOKENS: tuple[str, ...] = (
    "work from anywhere",
    "working from anywhere",
    "from anywhere in the world",
    "anywhere in the world",
    "remote - worldwide",
    "remote worldwide",
    "remote (worldwide)",
    "remote, worldwide",
    "worldwide remote",
    "globally remote",
    "global remote",
    "hire worldwide",
    "hiring worldwide",
    "open worldwide",
    "candidates worldwide",
    "employees worldwide",
    "team worldwide",
    "location: worldwide",
    "location - worldwide",
    "no location restriction",
    "no location restrictions",
    "location independent",
    "hired anywhere",
    "open to all countries",
    "any country",
    "all countries",
    "remote - india",
    "remote india",
    "india eligible",
    "eligible in india",
    "candidates in india",
    "residing in india",
    "based in india",
    "work from india",
)

# Title / tag markers that mean the req is for another country/region.
NON_INDIA_TITLE_MARKERS: tuple[str, ...] = (
    "| germany",
    "germany |",
    "| uk",
    "uk |",
    "- uk",
    "| united kingdom",
    "| usa",
    "| us ",
    " us |",
    "| united states",
    "| emea",
    "emea |",
    "- emea",
    "| europe",
    "europe |",
    "| dach",
    "| nordics",
    "| australia",
    "| canada",
)

# Phrases that restrict hiring away from India (unless India is also named).
GEO_EXCLUDE_PHRASES: tuple[str, ...] = (
    "us only",
    "usa only",
    "u.s. only",
    "u.s.a. only",
    "united states only",
    "canada only",
    "uk only",
    "u.k. only",
    "united kingdom only",
    "eu only",
    "europe only",
    "emea only",
    "dach only",
    "germany only",
    "deutschland only",
    "australia only",
    "singapore only",
    "remote us",
    "remote-usa",
    "remote usa",
    "remote - us",
    "remote - usa",
    "remote united states",
    "must be located in the us",
    "must be located in the united states",
    "must reside in the us",
    "must live in the us",
    "must be based in the us",
    "authorized to work in the us",
    "us work authorization",
    "right to work in the uk",
    "right to work in the eu",
    "must be in germany",
    "aus deutschland",
    "innerhalb deutschlands",
    "nur in deutschland",
    "von überall aus deutschland",
    "arbeiten von überall aus deutschland",
    "deutschland möglich",
    "remote – europe",
    "remote - europe",
    "remote europe",
    "remote - emea",
    "remote emea",
    "across europe",
    "within europe",
    "within the eu",
    "within germany",
    "within the united states",
    "within the us",
)

# Country / region tokens that, alone in a location field, mean not India.
NON_INDIA_LOCATION_MARKERS: tuple[str, ...] = (
    "united states",
    "usa",
    "u.s.",
    "u.s.a.",
    "america",
    "canada",
    "united kingdom",
    "england",
    "scotland",
    "wales",
    "ireland",
    "germany",
    "deutschland",
    "berlin",
    "munich",
    "münchen",
    "hamburg",
    "frankfurt",
    "france",
    "paris",
    "netherlands",
    "amsterdam",
    "switzerland",
    "zürich",
    "zurich",
    "austria",
    "belgium",
    "spain",
    "italy",
    "sweden",
    "norway",
    "denmark",
    "finland",
    "poland",
    "portugal",
    "australia",
    "melbourne",
    "sydney",
    "singapore",
    "japan",
    "tokyo",
    "korea",
    "brazil",
    "mexico",
    "costa rica",
    "san josé",
    "san jose",
    "israel",
    "uae",
    "dubai",
    "emea",
    "dach",
    "nordics",
    "latam",
    "apac",  # APAC alone is ambiguous; only exclude when India not present
)

_INDIA_COUNTRY_RE = re.compile(r"(?<![a-z])india(?![a-z])", re.I)
_M_W_D_RE = re.compile(r"\bm/?w/?d\b", re.I)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def _contains_any(text: str, needles: Sequence[str]) -> bool:
    return any(n in text for n in needles)


def is_india_location(location: str, description: str = "") -> bool:
    """True when location (or early description) clearly places the role in India."""
    loc = _norm(location)
    if not loc and not description:
        return False
    if _contains_any(loc, INDIA_LOCATION_TOKENS) or _INDIA_COUNTRY_RE.search(loc):
        return True
    # Avoid scanning huge HTML bodies for city names — first 1.5k chars is enough.
    head = _norm(description)[:1500]
    return _contains_any(head, ("based in india", "location: india", "location - india", "remote - india", "remote india"))


def has_geo_exclusion(text: str) -> bool:
    """True when copy restricts work to non-India geographies."""
    t = _norm(text)
    if not t:
        return False
    # \"US only\" / \"EU only\" always win unless the same clause also allows India/worldwide.
    if re.search(
        r"\b(?:us|usa|u\.s\.|united states|uk|u\.k\.|united kingdom|eu|europe|emea|"
        r"germany|canada|australia)\s+only\b",
        t,
    ):
        return not re.search(
            r"\b(?:open to india|including india|or india|worldwide|work from anywhere)\b",
            t,
        )
    if not _contains_any(t, GEO_EXCLUDE_PHRASES):
        return False
    # Soft exclusions (e.g. \"Remote US\", German domestic) — override with clear allow language.
    return not (
        bool(_INDIA_COUNTRY_RE.search(t))
        or "worldwide" in t
        or "work from anywhere" in t
        or "from anywhere" in t
    )


def has_worldwide_allow(text: str) -> bool:
    t = _norm(text)
    if _contains_any(t, WORLDWIDE_ALLOW_TOKENS):
        return True
    # India must appear as a hiring geography, not only as a company office list.
    if re.search(
        r"\b(remote\s*[-–:]?\s*india|india\s*eligible|open to india|hire in india|"
        r"candidates? in india|based in india|work from india|location\s*[-–:]?\s*india)\b",
        t,
    ):
        return True
    return False


def title_implies_non_india_market(title: str, tags: str = "") -> bool:
    """True when the title/tags encode a non-India country market (e.g. '| Germany')."""
    blob = _norm(f"{title} {tags}")
    if not blob:
        return False
    if _INDIA_COUNTRY_RE.search(blob) and not _contains_any(blob, NON_INDIA_TITLE_MARKERS):
        return False
    return _contains_any(blob, NON_INDIA_TITLE_MARKERS) or bool(
        re.search(r"\b(?:emea|dach|nordics)\b", blob)
    )


def location_looks_non_india(location: str) -> bool:
    """True when the location field points at a specific non-India place."""
    loc = _norm(location)
    if not loc:
        return False
    if is_india_location(loc):
        return False
    # \"Remote\" / \"Homeoffice\" alone is not a country restriction.
    if loc in {"remote", "remote job", "homeoffice", "home office", "work from home", "wfh"}:
        return False
    return _contains_any(loc, NON_INDIA_LOCATION_MARKERS)


def location_restrictions_include_india(restrictions: Optional[Iterable[str]]) -> bool:
    """Himalayas-style country allow-lists: India must appear as its own country."""
    if restrictions is None:
        return False
    items = [str(x).strip() for x in restrictions if str(x).strip()]
    if not items:
        # Empty list = no country restriction (worldwide).
        return True
    for item in items:
        if item.lower() == "india":
            return True
    return False


def location_restrictions_are_unrestricted(restrictions: Optional[Iterable[str]]) -> bool:
    if restrictions is None:
        return True
    items = [str(x).strip() for x in restrictions if str(x).strip()]
    return len(items) == 0


def is_german_domestic_remote(location: str, description: str, title: str = "") -> bool:
    """Arbeitnow-heavy pattern: German-language remote roles limited to Germany."""
    blob = _norm(f"{title} {location} {description[:2000]}")
    if is_india_location(location, description):
        return False
    german_signals = (
        "deutschland",
        "aus deutschland",
        "innerhalb deutschlands",
        "deutschsprachig",
        "gehalt",
        "vollzeit",
        "homeoffice",
        "remotearbeit",
    )
    if _M_W_D_RE.search(blob) and (
        location_looks_non_india(location) or _contains_any(blob, german_signals)
    ):
        return True
    if _contains_any(blob, ("aus deutschland", "von überall aus deutschland", "nur in deutschland")):
        return True
    return False


def remote_open_to_india(
    *,
    location: str = "",
    description: str = "",
    title: str = "",
    tags: str = "",
    location_restrictions: Optional[Sequence[str]] = None,
    require_explicit_remote_signal: bool = False,
    is_remote: bool = True,
) -> bool:
    """Whether a remote role is eligible for someone living in India.

    Priority:
    1. Structured ``location_restrictions`` (Himalayas) when provided.
    2. India-based location (unless title encodes another country market).
    3. Hard geographic exclusions.
    4. Explicit worldwide / India-allow language.
    """
    if location_restrictions is not None:
        if location_restrictions_are_unrestricted(location_restrictions):
            # Unrestricted remote feed — still drop copy that says US/EU only.
            blob = f"{location} {description} {title} {tags}"
            return not has_geo_exclusion(blob) and not title_implies_non_india_market(title, tags)
        return location_restrictions_include_india(location_restrictions)

    if title_implies_non_india_market(title, tags):
        return False

    if is_india_location(location, description):
        return True

    blob = f"{location} {description} {title} {tags}"
    if is_german_domestic_remote(location, description, title):
        return False
    if has_geo_exclusion(blob):
        return False
    if location_looks_non_india(location) and not has_worldwide_allow(blob):
        # \"Remote US\", \"Berlin\", \"London\" without worldwide/India → ineligible.
        return False
    if has_worldwide_allow(blob):
        return True
    if require_explicit_remote_signal:
        return False
    # Ambiguous \"Remote\" with no country — do not assume India eligibility.
    return False


def should_keep_for_india_candidate(
    *,
    location: str = "",
    description: str = "",
    title: str = "",
    tags: str = "",
    is_remote: bool = False,
    location_restrictions: Optional[Sequence[str]] = None,
) -> bool:
    """Keep India-based roles, or remote roles explicitly open to India."""
    if title_implies_non_india_market(title, tags):
        return False
    if is_india_location(location, description):
        return True
    if not is_remote and location_restrictions is None:
        return False
    return remote_open_to_india(
        location=location,
        description=description,
        title=title,
        tags=tags,
        location_restrictions=location_restrictions,
        require_explicit_remote_signal=True,
        is_remote=is_remote or location_restrictions is not None,
    )


def greenhouse_office_requirement(metadata: Optional[Sequence[dict]]) -> str:
    """Read Sumo Logic-style Greenhouse custom field ``Office Requirement``."""
    if not metadata:
        return ""
    for item in metadata:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip().lower()
        if name in {"office requirement", "workplace type", "work type", "remote status"}:
            return str(item.get("value") or "").strip()
    return ""


def greenhouse_is_remote(location: str, metadata: Optional[Sequence[dict]] = None) -> bool:
    loc = _norm(location)
    office = _norm(greenhouse_office_requirement(metadata))
    if "remote" in office and "hybrid" not in office and "office" != office:
        return True
    if office == "remote":
        return True
    if "remote" in loc and "hybrid" not in loc:
        return True
    return False

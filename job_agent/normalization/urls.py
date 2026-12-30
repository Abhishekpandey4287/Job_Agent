"""Job URL identity shared by discovery and Excel history."""

from urllib.parse import parse_qsl, urlencode, urlsplit

_ID_KEYS = {
    "id",
    "jk",
    "vjk",
    "job",
    "jobid",
    "ghjid",
    "currentjobid",
    "jl",
    "reqid",
    "requisition",
    "requisitionid",
    "jobreqid",
    "jobrequisitionid",
    "postingid",
    "vacancyid",
    "positionid",
}


def canonical_job_url(url: str) -> str:
    """Ignore tracking parameters while retaining listing-specific identifiers."""
    try:
        parsed = urlsplit((url or "").strip())
    except ValueError:
        return ""
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    base = parsed.netloc.lower().removeprefix("www.") + parsed.path.lower().rstrip("/")
    identity = []
    for key, value in parse_qsl(parsed.query):
        key = key.lower().replace("_", "").replace("-", "")
        if key in _ID_KEYS:
            identity.append((key, value))
    return f"{base}?{urlencode(sorted(identity))}" if identity else base

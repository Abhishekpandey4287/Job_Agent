"""Conservative screening for employer identity and recruitment spam."""

import re
from urllib.parse import urlsplit

from job_agent.schemas import RawJob

_PLACEHOLDERS = {
    "",
    "unknown",
    "unknown company",
    "company",
    "company name",
    "confidential",
    "confidential company",
    "company confidential",
    "not disclosed",
    "undisclosed",
    "not specified",
    "n/a",
    "na",
    "none",
    "null",
    "false",
    "spam",
    "fake",
}
_MESSAGING = ("wa.me", "whatsapp.com", "t.me", "telegram.me", "telegram.org")
_PAYMENT = re.compile(
    r"\b(?:pay|send|transfer|submit|deposit)\s+(?:(?:a|an|the|refundable|non-refundable)\s+)*"
    r"(?:(?:registration|application|interview|recruitment|processing|training|placement)\s+fees?"
    r"|security deposit|(?:₹|rs\.?|inr|\$)\s*\d+\s+(?:to apply|to register|for (?:an? )?interview))"
    r"|\b(?:registration|application|interview|recruitment|processing|placement) fees?"
    r"\s*(?:is |are )?(?:required|mandatory|payable|[:=-]?\s*(?:₹|rs\.?|inr|\$)\s*[1-9])",
    re.I,
)
_WARNING = re.compile(r"\b(?:never|not|no|don't|do not|avoid|beware|scam|fraud)\b", re.I)
_SPAM = re.compile(
    r"\b(?:guaranteed (?:job|placement|selection)|100%\s*(?:job guarantee|guaranteed placement)"
    r"|(?:apply|contact|interview) (?:via |on |through )?(?:whatsapp|telegram) only)\b",
    re.I,
)


def rejection_reason(job: RawJob, *, blocked: list[str], trusted: set[str]) -> str:
    company = " ".join(job.company.casefold().split())
    if company in _PLACEHOLDERS or not any(c.isalnum() for c in company):
        return "unidentified_employer"
    if any(name in company for name in blocked):
        return "excluded_company"
    if trusted and company not in trusted:
        return "outside_company_list"
    try:
        link = urlsplit((job.application_url or job.job_url).strip())
        host = (link.hostname or "").rstrip(".")
    except ValueError:
        return "invalid_link"
    if link.scheme not in {"http", "https"} or not host or link.username is not None:
        return "invalid_link"
    if any(host == domain or host.endswith("." + domain) for domain in _MESSAGING):
        return "messaging_link"
    text = " ".join(f"{job.company}. {job.title}. {job.description}".split())
    for pattern in (_PAYMENT, _SPAM):
        for match in pattern.finditer(text):
            prefix = text[max(0, match.start() - 72) : match.start()].rsplit(".", 1)[-1]
            if not _WARNING.search(prefix):
                return "recruitment_spam"
    return ""


def screen_jobs(jobs: list[RawJob], settings) -> list[RawJob]:
    def names(value: str) -> list[str]:
        return [" ".join(n.casefold().split()) for n in value.split(",") if n.strip()]

    blocked = names(getattr(settings, "excluded_companies", ""))
    trusted = set(names(getattr(settings, "trusted_companies", "")))
    return [job for job in jobs if not rejection_reason(job, blocked=blocked, trusted=trusted)]

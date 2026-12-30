"""Drop jobs that already appear in earlier Excel files under output/.

Edit ``RULES`` in this file to change what counts as a duplicate or as
already applied. The job search calls ``exclude_known_jobs`` and does not
contain the matching rules itself.

A job is removed when any previous workbook has the same application link
(Direct Application Link / application_url). Job id, company name, and title
are ignored for duplicate detection. A row whose Status is applied,
interviewing, offered, or rejected is still removed when that same
application link reappears (company cool-down).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable, Sequence

from openpyxl import load_workbook

from job_agent.logging_config import get_logger
from job_agent.normalization.urls import canonical_job_url

logger = get_logger(__name__)


@dataclass
class HistoryRules:
    """Knobs for the history comparison. Change these, not the search pipeline."""

    # Remove a job when any older workbook already lists the same application URL.
    drop_previously_seen: bool = True
    # Optional extras — off by default; duplicates are application-URL only.
    match_company_and_title: bool = False
    match_job_id: bool = False
    # Also treat these Status / Application Status values as already applied.
    # Matching is case-insensitive. The word "applied" is always included.
    applied_statuses: tuple[str, ...] = (
        "applied",
        "application_started",
        "interview",
        "offer",
        "rejected",
    )
    # After an applied-status hit, keep suppressing for this many days (0 = forever).
    company_cooldown_days: int = 90
    # For previously-seen (not applied) jobs: re-allow after N days (0 = never re-allow).
    seen_job_cooldown_days: int = 0


def rules_from_settings() -> HistoryRules:
    """Build HistoryRules from live Settings (cool-down knobs)."""
    try:
        from job_agent.config import get_settings

        settings = get_settings()
        return HistoryRules(
            company_cooldown_days=int(getattr(settings, "company_cooldown_days", 90)),
            seen_job_cooldown_days=int(getattr(settings, "seen_job_cooldown_days", 0) or 0),
        )
    except Exception:
        return HistoryRules()


RULES = HistoryRules()


@dataclass
class HistoryReport:
    kept: list
    removed_seen: int = 0
    removed_applied: int = 0
    workbooks: list[Path] = field(default_factory=list)
    samples: list[str] = field(default_factory=list)

    @property
    def removed(self) -> int:
        return self.removed_seen + self.removed_applied


@dataclass
class _PastJob:
    keys: set[str]
    applied: bool
    label: str
    seen_at: datetime | None = None


def exclude_known_jobs(
    rows: Sequence,
    output_dir: Path,
    *,
    skip_file: Path | None = None,
    rules: HistoryRules | None = None,
) -> HistoryReport:
    """Return ``rows`` with jobs from earlier workbooks taken out.

    ``rows`` items are ``(match, role_track, resume_used)`` tuples from the
    job search. ``skip_file`` is the workbook about to be written, so a
    re-run the same day does not erase that file's own fresh jobs.
    """
    active = rules or rules_from_settings()
    paths = _workbook_paths(output_dir, skip_file)
    if not rows or not paths:
        return HistoryReport(kept=list(rows), workbooks=paths)

    seen, applied = _history_index(paths, active, datetime.utcnow())
    kept = []
    removed_seen = 0
    removed_applied = 0
    samples: list[str] = []
    for row in rows:
        match = row[0]
        keys = keys_for_job(match.job, rules=active)
        already_applied = not keys.isdisjoint(applied)
        if not already_applied and keys.isdisjoint(seen):
            kept.append(row)
            continue
        if already_applied:
            removed_applied += 1
            reason = "company cool-down / already applied"
        else:
            removed_seen += 1
            reason = "already in an earlier Excel"
        if len(samples) < 8:
            job = match.job
            samples.append(f"{job.company} — {job.title} ({reason})")
        logger.info(
            "history_job_skipped",
            company=getattr(match.job, "company", ""),
            title=getattr(match.job, "title", ""),
            reason=reason,
        )

    report = HistoryReport(
        kept=kept,
        removed_seen=removed_seen,
        removed_applied=removed_applied,
        workbooks=paths,
        samples=samples,
    )
    logger.info(
        "history_filter_complete",
        kept=len(kept),
        removed_seen=removed_seen,
        removed_applied=removed_applied,
        workbooks=len(report.workbooks),
    )
    return report


def keys_for_job(job, *, rules: HistoryRules | None = None) -> set[str]:
    """Identity keys for a newly discovered job.

    Default: application URL only. Job id / company / title are unused unless
    the matching knobs on ``HistoryRules`` are turned on.
    """
    active = rules or RULES
    application_url = getattr(job, "application_url", "") or getattr(job, "job_url", "")
    urls = [application_url]
    ids = [
        getattr(job, "source_job_id", "") or "",
        getattr(job, "career_portal_job_id", "") or "",
    ]
    return _keys(
        title=getattr(job, "title", "") or "",
        company=getattr(job, "company", "") or "",
        urls=urls,
        job_ids=ids,
        rules=active,
    )


def _workbook_paths(output_dir: Path, skip_file: Path | None) -> list[Path]:
    root = Path(output_dir)
    if not root.exists():
        return []
    skip = skip_file.resolve() if skip_file else None
    found: list[Path] = []
    for path in sorted(root.rglob("*.xlsx")):
        if path.name.startswith("~$"):
            continue
        if skip and path.resolve() == skip:
            continue
        found.append(path)
    return found


def _history_index(
    paths: Sequence[Path], rules: HistoryRules, now: datetime
) -> tuple[set[str], set[str]]:
    """Index active keys once. Applied matches take precedence over seen matches."""
    seen: set[str] = set()
    applied: set[str] = set()
    for path in paths:
        try:
            items = _read_workbook(path, rules)
        except Exception as e:
            logger.warning("history_workbook_skipped", path=str(path), error=str(e)[:160])
            continue
        for item in items:
            if item.applied:
                if _within_cooldown(item, days=rules.company_cooldown_days, now=now):
                    applied.update(item.keys)
            elif rules.drop_previously_seen and _within_cooldown(
                item, days=rules.seen_job_cooldown_days, now=now
            ):
                seen.update(item.keys)
    return seen, applied


def _workbook_mtime(path: Path) -> datetime | None:
    try:
        return datetime.utcfromtimestamp(path.stat().st_mtime)
    except OSError:
        return None


def _read_workbook(path: Path, rules: HistoryRules) -> list[_PastJob]:
    wb = load_workbook(str(path), read_only=False, data_only=False)
    seen_at = _workbook_mtime(path)
    jobs: list[_PastJob] = []
    try:
        for ws in wb.worksheets:
            jobs.extend(_read_sheet(ws, rules, seen_at=seen_at))
    finally:
        wb.close()
    return jobs


def _read_sheet(
    ws,
    rules: HistoryRules,
    *,
    seen_at: datetime | None = None,
) -> list[_PastJob]:
    rows = ws.iter_rows(min_row=1, max_row=1)
    header_row = next(rows, None)
    if not header_row:
        return []
    headers: dict[str, int] = {}
    for index, cell in enumerate(header_row):
        name = str(cell.value or "").strip().lower()
        if name:
            headers[name] = index
    if "job title" not in headers or "company" not in headers:
        return []

    jobs: list[_PastJob] = []
    for row in ws.iter_rows(min_row=2):
        title = _text(row, headers, "job title")
        company = _text(row, headers, "company")
        if not title or not company:
            continue
        # Default duplicate key is Direct Application Link only.
        urls = [_link(row, headers, "direct application link")]
        job_ids = [
            _text(row, headers, "job id"),
            _text(row, headers, "career portal job id"),
        ]
        status = _text(row, headers, "status") or _text(row, headers, "application status")
        keys = _keys(title=title, company=company, urls=urls, job_ids=job_ids, rules=rules)
        if not keys:
            continue
        jobs.append(
            _PastJob(
                keys=keys,
                applied=_is_applied(status, rules),
                label=f"{company} — {title}",
                seen_at=seen_at,
            )
        )
    return jobs


def _text(row, headers: dict[str, int], name: str) -> str:
    index = headers.get(name)
    if index is None or index >= len(row):
        return ""
    return str(row[index].value or "").strip()


def _link(row, headers: dict[str, int], name: str) -> str:
    index = headers.get(name)
    if index is None or index >= len(row):
        return ""
    cell = row[index]
    target = ""
    if cell.hyperlink is not None and cell.hyperlink.target:
        target = str(cell.hyperlink.target).strip()
    if target.startswith("http"):
        return target
    value = str(cell.value or "").strip()
    if value.lower() in ("", "apply here", "not generated", "—", "-"):
        return ""
    return value


def _keys(
    *,
    title: str,
    company: str,
    urls: Iterable[str],
    job_ids: Iterable[str],
    rules: HistoryRules,
) -> set[str]:
    keys: set[str] = set()
    for url in urls:
        canon = canonical_job_url(url)
        if canon:
            keys.add(f"url:{canon}")
    if rules.match_job_id:
        for job_id in job_ids:
            token = _norm_id(job_id)
            if token:
                keys.add(f"id:{token}")
    if rules.match_company_and_title:
        company_key = _norm_text(company)
        title_key = _norm_text(title)
        if company_key and title_key:
            keys.add(f"role:{company_key}|{title_key}")
    return keys


def _within_cooldown(item: _PastJob, *, days: int, now: datetime) -> bool:
    """True if the past hit is still inside the cool-down window."""
    if days <= 0:
        return True  # forever
    if item.seen_at is None:
        return True
    return item.seen_at >= (now - timedelta(days=days))


def _is_applied(status: str, rules: HistoryRules) -> bool:
    raw = (status or "").strip().lower()
    if not raw or "not applied" in raw:
        return False
    if re.search(r"\bapplied\b", raw):
        return True
    token = re.sub(r"[^a-z0-9]+", "_", raw).strip("_")
    return token in {item.strip().lower() for item in rules.applied_statuses}


def _norm_text(value: str) -> str:
    text = re.sub(r"[^a-z0-9+#]+", " ", (value or "").lower())
    return re.sub(r"\s+", " ", text).strip()


def _norm_id(value: str) -> str:
    text = (value or "").strip().lower()
    if not text or text.startswith("http") or text in ("n/a", "na", "—", "-"):
        return ""
    return re.sub(r"\s+", "", text)

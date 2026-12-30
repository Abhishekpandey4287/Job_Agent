"""Load ATS board slugs from data file + environment overrides."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

from job_agent.config import get_settings

BOARDS_FILE = (
    Path(__file__).resolve().parent.parent.parent / "data" / "discovery" / "company_boards.json"
)


def _dedupe(slugs: List[str]) -> List[str]:
    """Preserve order, drop blanks/duplicates (case-insensitive)."""
    seen: set[str] = set()
    out: List[str] = []
    for raw in slugs:
        slug = (raw or "").strip()
        if not slug:
            continue
        key = slug.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(slug)
    return out


def _load_json_boards() -> dict:
    if not BOARDS_FILE.exists():
        return {"greenhouse": [], "lever": [], "ashby": [], "smartrecruiters": []}
    data = json.loads(BOARDS_FILE.read_text(encoding="utf-8"))
    return {
        key: _dedupe(list(data.get(key) or []))
        for key in ("greenhouse", "lever", "ashby", "smartrecruiters")
    }


def _env_or_json(env_list: List[str], json_key: str) -> List[str]:
    """Prefer non-empty env override; otherwise use company_boards.json."""
    cleaned = _dedupe(env_list)
    if cleaned:
        return cleaned
    return _load_json_boards().get(json_key, [])


def greenhouse_boards() -> List[str]:
    settings = get_settings()
    return _env_or_json(settings.greenhouse_board_list, "greenhouse")


def lever_companies() -> List[str]:
    settings = get_settings()
    return _env_or_json(settings.lever_company_list, "lever")


def ashby_orgs() -> List[str]:
    settings = get_settings()
    return _env_or_json(settings.ashby_orgs_list, "ashby")


def smartrecruiters_companies() -> List[str]:
    settings = get_settings()
    return _env_or_json(settings.smartrecruiters_companies_list, "smartrecruiters")

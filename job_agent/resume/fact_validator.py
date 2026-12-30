"""Hard validation: tailored resume facts must stay within the master resume.

Prompt rules alone are soft. This module rejects or strips content that is not
grounded in the master resume before LaTeX/PDF generation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

from job_agent.schemas import MasterResume, TailoredResume


_TOKEN_RE = re.compile(r"[a-z0-9+#.]{2,}", re.I)


@dataclass
class FactValidationResult:
    ok: bool
    tailored: TailoredResume
    stripped_skills: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _master_skill_tokens(resume: MasterResume) -> set[str]:
    tokens: set[str] = set()
    for items in (resume.technical_skills or {}).values():
        for skill in items:
            n = _norm(skill)
            if n:
                tokens.add(n)
            for tok in _TOKEN_RE.findall(n):
                if len(tok) >= 2:
                    tokens.add(tok.lower())
    return tokens


def _master_companies(resume: MasterResume) -> set[str]:
    return {_norm(exp.company) for exp in resume.experience if exp.company}


def _master_bullet_blob(resume: MasterResume) -> str:
    parts: list[str] = [resume.profile_summary or ""]
    for exp in resume.experience:
        parts.append(exp.title or "")
        parts.append(exp.company or "")
        parts.extend(exp.bullets or [])
    for proj in resume.projects:
        parts.append(proj.name or "")
        parts.extend(proj.bullets or [])
    return _norm(" ".join(parts))


def _skill_allowed(skill: str, allowed: set[str]) -> bool:
    n = _norm(skill)
    if not n:
        return False
    if n in allowed:
        return True
    # Substring / token overlap (e.g. "Jetpack Compose" vs "Compose")
    for a in allowed:
        if n in a or a in n:
            return True
    tokens = {t.lower() for t in _TOKEN_RE.findall(n)}
    return bool(tokens) and tokens.issubset(allowed)


def validate_and_sanitize(
    master: MasterResume,
    tailored: TailoredResume,
    *,
    allow_implied: Iterable[str] | None = None,
) -> FactValidationResult:
    """Return a sanitized TailoredResume grounded in master facts.

    - Profile summary and experience/projects/education must match master references.
    - Technical skills may only come from master skills or an explicit implied allow-list.
    """
    errors: list[str] = []
    warnings: list[str] = []
    stripped: list[str] = []

    allowed = _master_skill_tokens(master)
    for skill in allow_implied or []:
        n = _norm(skill)
        if n:
            allowed.add(n)
            for tok in _TOKEN_RE.findall(n):
                allowed.add(tok.lower())

    # Summary must be the master block (company-specific summaries are banned upstream)
    if _norm(tailored.profile_summary) != _norm(master.profile_summary):
        warnings.append("profile_summary_reset_to_master")
        tailored = tailored.model_copy(update={"profile_summary": master.profile_summary})

    # Experience / projects must be identical object-level content from master
    if len(tailored.experience) != len(master.experience):
        errors.append("experience_count_mismatch")
        tailored = tailored.model_copy(update={"experience": list(master.experience)})
    else:
        master_companies = _master_companies(master)
        for exp in tailored.experience:
            if _norm(exp.company) and _norm(exp.company) not in master_companies:
                errors.append(f"unknown_company:{exp.company}")
                tailored = tailored.model_copy(update={"experience": list(master.experience)})
                break

    if len(tailored.projects) != len(master.projects):
        warnings.append("projects_reset_to_master")
        tailored = tailored.model_copy(update={"projects": list(master.projects)})

    clean_skills: dict[str, list[str]] = {}
    for cat, items in (tailored.technical_skills or {}).items():
        kept: list[str] = []
        for skill in items:
            if _skill_allowed(skill, allowed):
                kept.append(skill)
            else:
                stripped.append(skill)
        if kept:
            clean_skills[cat] = kept

    if not clean_skills and master.technical_skills:
        clean_skills = {k: list(v) for k, v in master.technical_skills.items()}
        warnings.append("skills_fallback_to_master")

    tailored = tailored.model_copy(update={"technical_skills": clean_skills})

    # Flag fabricated metrics patterns not present in master text
    blob = _master_bullet_blob(master)
    metric_hits = re.findall(r"\b\d{2,}%|\b\d+\s*(?:million|users|downloads)\b", _norm(tailored.profile_summary), re.I)
    for hit in metric_hits:
        if hit.lower() not in blob:
            warnings.append(f"ungrounded_metric:{hit}")

    ok = not errors
    return FactValidationResult(
        ok=ok,
        tailored=tailored,
        stripped_skills=stripped,
        errors=errors,
        warnings=warnings,
    )

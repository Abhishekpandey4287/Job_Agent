"""Score jobs against all active resume profiles; pick the best match."""

from __future__ import annotations

import re
from typing import Sequence, Tuple

from job_agent.matching.dual_track import RoleTrack, classify_role_track
from job_agent.matching.scorer import MatchScorer
from job_agent.profiles import ResumeProfile
from job_agent.profiles.query_generator import ROLE_SYNONYMS
from job_agent.schemas import JobMatch, NormalizedJob

# Obvious non-engineering titles — never export as Android/Backend matches
NON_ENG_TITLE = re.compile(
    r"\b("
    r"marketing|sales|account\s*manager|finance|accountant|hr\b|human resources|"
    r"recruiter|talent\s*acquisition|customer\s*success|content\s*writer|"
    r"copywriter|graphic\s*design|product\s*marketing|product\s*designer|"
    r"business\s*development|bdm\b|operations\s*manager|legal\b|counsel|"
    r"communications\s*officer|student\s*assistant|internship\s*coordinator|"
    r"channel\s*&\s*partnership|board\s*director|data\s*analyst|product\s*manager"
    r")\b",
    re.I,
)


def _profile_title_hit(job: NormalizedJob, profile: ResumeProfile) -> bool:
    """True if title/description mentions this profile's role signals."""
    text = job.description[:2000].lower()
    title = (job.title or "").lower()

    # Strong signals preferred in the title
    family = {
        "android": (
            "android", "kotlin", "jetpack", "compose",
            "mobile engineer", "mobile developer", "mobile software",
        ),
        "backend": (
            "backend", "back-end", "back end", "java engineer", "java developer",
            "spring boot", "springboot", "microservices", "api engineer", "server-side",
            "full stack", "full-stack", "fullstack", "software engineer", "software developer",
        ),
        "java": ("java developer", "java engineer", "spring boot", "jvm"),
        "devops": ("devops", "sre", "kubernetes", "ci/cd", "infrastructure engineer"),
        "flutter": ("flutter", "dart"),
        "ios": ("ios", "swift", "objective-c"),
        "fullstack": ("full stack", "full-stack", "fullstack"),
        "cloud": ("aws", "gcp", "azure", "cloud engineer"),
    }
    phrases = list(family.get(profile.id, ()))
    phrases.extend(q.lower() for q in ROLE_SYNONYMS.get(profile.id, ()))
    phrases.append(profile.id.lower())
    if profile.label:
        phrases.append(profile.label.lower())
    for hint in profile.title_hints:
        if hint and len(hint) > 2:
            phrases.append(hint.lower())
    # Aliases: skip ultra-broad single words like "Mobile"
    for a in profile.aliases:
        al = (a or "").strip().lower()
        if not al or al in ("mobile", "software", "engineer", "developer"):
            continue
        phrases.append(al)

    # Title match is enough
    if any(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", title) for p in phrases if p):
        return True
    # Mobile profiles: require a clear title signal (descriptions are too noisy on remote boards)
    if profile.id in ("android", "flutter", "ios", "mobile") or NON_ENG_TITLE.search(title):
        return False
    # Description: require a stronger engineering phrase (not bare "mobile")
    strong = [p for p in phrases if " " in p or p in (
        "android", "kotlin", "java", "flutter", "devops", "backend", "ios", "swift", "compose",
    )]
    return any(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", text) for p in strong)


def score_job_multi(
    job: NormalizedJob,
    profiles: Sequence[ResumeProfile],
    *,
    min_score: float = 0.0,
) -> Tuple[JobMatch, str, str] | None:
    """Return (best_match, role_track_label, resume_label) or None if irrelevant.

    The winning canonical id travels with the job for downstream agents.
    """
    if not profiles:
        return None
    if job.location_tier == 0:
        return None

    track = classify_role_track(job.title, job.description)
    best: JobMatch | None = None
    best_profile: ResumeProfile | None = None

    for profile in profiles:
        if track == RoleTrack.ANDROID and profile.id in {"backend", "java"}:
            continue
        if not _profile_title_hit(job, profile):
            continue
        if profile.id in ("android", "backend", "java") and NON_ENG_TITLE.search(job.title):
            continue
        role_hint = profile.id.upper()
        if track == RoleTrack.HYBRID and profile.id in ("android", "backend"):
            role_hint = "HYBRID"

        keywords = (
            profile.id.replace("-", " "), profile.label, *profile.title_hints,
            *ROLE_SYNONYMS.get(profile.id, ()), *profile.aliases,
        )
        scorer = MatchScorer(profile.resume, role_track=role_hint, role_keywords=keywords)
        match = scorer.score(job)
        if best is None or match.match_score > best.match_score:
            best = match
            best_profile = profile
        elif (
            best is not None
            and match.match_score == best.match_score
            and best_profile is not None
            and profile.priority < best_profile.priority
        ):
            best = match
            best_profile = profile

    if best is None or best_profile is None:
        return None
    if best.match_score < min_score:
        return None
    track_label = best_profile.role_track_label
    if track == RoleTrack.HYBRID and best_profile.id in ("android", "backend"):
        track_label = track.value
    best.job.matched_profiles = [best_profile.id]

    # Prefer human label (Android / Backend / Flutter) for Excel + resume folders
    resume_used = best_profile.label or best_profile.id.title()

    return best, track_label, resume_used

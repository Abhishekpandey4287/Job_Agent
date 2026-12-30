"""Dynamic resume profile registry — auto-discovers folders under data/resume/profiles/.

Folder naming (priority prefix optional but recommended):
  profiles/1-Android/   → priority 1 (highest; Excel rank prefers these when scores tie)
  profiles/2-Backend/   → priority 2
  profiles/flutter/     → priority 999 (unnumbered loads last)

Agent execution toggles live in .env:
  PROFILE_BASED_AGENT=true     only enabled PROFILE_<ID> tracks run (all agents)
  PROFILE_BASED_AGENT=false    every discovered profile runs; PROFILE_* flags ignored
  PROFILE_ANDROID=true/false   per-profile switch (used only when master is true)
  PROFILE_JAVA=true/false      …same for any folder id (Android, Java, Backend, …)

With PROFILE_BASED_AGENT=true, missing or invalid profile flags stay off.

PROFILE_BASED_SEARCH is accepted as a deprecated alias for PROFILE_BASED_AGENT.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from dotenv import dotenv_values

from job_agent.config import get_settings
from job_agent.logging_config import get_logger
from job_agent.resume.parser import ResumeParser
from job_agent.schemas import MasterResume

logger = get_logger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_PROFILES_DIR = PROJECT_ROOT / "data" / "resume" / "profiles"

# "1-Android", "2_Backend", "3 Backend"  OR  "Android-1", "Java_2"
_PRIORITY_PREFIX_RE = re.compile(r"^(\d+)[-_\s]+(.+)$")
_PRIORITY_SUFFIX_RE = re.compile(r"^(.+?)[-_\s]+(\d+)$")
_FALSE_VALUES = {"0", "false", "no", "off"}
_MASTER_FLAG_KEYS = ("PROFILE_BASED_AGENT", "PROFILE_BASED_SEARCH")


def _as_bool(raw: str, default: bool = True) -> bool:
    text = (raw or "").strip().lower()
    if not text:
        return default
    return text not in _FALSE_VALUES


def _flag_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (name or "").strip().lower()).strip("-")


def _env_file_values(path: Path) -> Dict[str, str]:
    if not path.exists():
        return {}
    return {k: v for k, v in dotenv_values(path).items() if v is not None}


def profile_agent_flags(env_path: Path | None = None) -> tuple[bool, Dict[str, bool]]:
    """Return (PROFILE_BASED_AGENT, {profile key: enabled}) from env and .env.

    Process environment wins over the .env file.
    PROFILE_BASED_AGENT (preferred) or PROFILE_BASED_SEARCH (legacy) is the master
    switch. PROFILE_ANDROID / PROFILE_JAVA / PROFILE_BACKEND (and any PROFILE_<ID>)
    are per-profile switches. Keys are normalized the same way as folder ids.
    """
    file_vals = _env_file_values(env_path or (PROJECT_ROOT / ".env"))
    merged = dict(file_vals)
    for key, val in os.environ.items():
        if key in _MASTER_FLAG_KEYS or key.startswith("PROFILE_"):
            merged[key] = val

    master_raw = merged.get("PROFILE_BASED_AGENT")
    if master_raw is None or str(master_raw).strip() == "":
        master_raw = merged.get("PROFILE_BASED_SEARCH", "")
    master = _as_bool(str(master_raw or ""), default=True)

    flags: Dict[str, bool] = {}
    for key, val in merged.items():
        if key in _MASTER_FLAG_KEYS or not key.startswith("PROFILE_"):
            continue
        normalized = _flag_key(key[len("PROFILE_") :])
        if normalized:
            flags[normalized] = val.strip().lower() in {"true", "1", "yes", "on"}
    return master, flags


def _profile_allowed(names: set[str], master: bool, flags: Dict[str, bool]) -> bool:
    """Decide whether a profile participates in agent execution.

    PROFILE_BASED_AGENT=false → every profile is allowed (individual flags ignored).
    PROFILE_BASED_AGENT=true  → honor PROFILE_<ID>; missing flag defaults to off.
    """
    if not master:
        return True
    normalized = {_flag_key(name) for name in names if name}
    selected = normalized.intersection(flags)
    return bool(selected) and all(flags[key] for key in selected)


def parse_profile_folder_name(folder_name: str) -> Tuple[int, str, str]:
    """Return (priority, canonical_id, display_label_guess) from a folder name.

    Accepts both ``1-Android`` / ``2-Backend`` and ``Android-1`` / ``Java-2``.
    Lower priority number = higher execution preference.
    """
    name = (folder_name or "").strip()
    m = _PRIORITY_PREFIX_RE.match(name)
    if m:
        priority = int(m.group(1))
        rest = m.group(2).strip()
    else:
        m = _PRIORITY_SUFFIX_RE.match(name)
        if m:
            rest = m.group(1).strip()
            priority = int(m.group(2))
        else:
            priority = 999
            rest = name
    label_guess = rest.replace("_", " ").replace("-", " ").strip() or name
    # Title-case multi-word; keep simple ids lower for canonical form
    canonical = re.sub(r"[^a-z0-9]+", "-", label_guess.lower()).strip("-") or name.lower()
    display = " ".join(w.capitalize() if w.islower() else w for w in label_guess.split())
    if display.lower() == "android":
        display = "Android"
    elif display.lower() == "backend":
        display = "Backend"
    elif display.lower() == "java":
        display = "Java"
    return priority, canonical, display or name


@dataclass
class ResumeProfile:
    """One searchable resume track (android, backend, flutter, …)."""

    id: str
    label: str
    path: Path
    resume: MasterResume
    tex_path: Path
    aliases: List[str] = field(default_factory=list)
    title_hints: List[str] = field(default_factory=list)
    priority: int = 999  # lower = higher priority in Excel / job list

    @property
    def role_track_label(self) -> str:
        """Legacy RoleTrack-compatible label for Excel / snapshot."""
        upper = self.id.upper()
        if upper in ("ANDROID", "BACKEND", "HYBRID", "JAVA"):
            return upper
        return upper

    @property
    def output_folder_name(self) -> str:
        """Folder used under output/.../resumes/ — e.g. 1-Android."""
        return f"{self.priority}-{self.label}"

    def name_keys(self) -> set[str]:
        """All normalized identifiers this profile answers to."""
        keys = {
            _flag_key(self.id),
            _flag_key(self.label),
            _flag_key(self.role_track_label),
            _flag_key(self.path.name),
            _flag_key(self.output_folder_name),
        }
        for alias in self.aliases:
            keys.add(_flag_key(alias))
        return {k for k in keys if k}


def _legacy_fallback_profiles() -> List[ResumeProfile]:
    """If profiles/ is empty, fall back to classic master JSON paths."""
    settings = get_settings()
    profiles: List[ResumeProfile] = []
    android_json = PROJECT_ROOT / "data/resume/master_resume.json"
    backend_json = PROJECT_ROOT / "data/resume/master_backend.json"
    android_tex = PROJECT_ROOT / "data/resume/master_android.tex"
    backend_tex = PROJECT_ROOT / "data/resume/master_backend.tex"
    if android_json.exists():
        profiles.append(
            ResumeProfile(
                id="android",
                label="Android",
                path=android_json.parent,
                resume=ResumeParser(json_path=str(android_json)).load(),
                tex_path=android_tex if android_tex.exists() else Path(settings.master_resume_tex),
                aliases=["ANDROID", "Mobile"],
                priority=1,
            )
        )
    if backend_json.exists():
        profiles.append(
            ResumeProfile(
                id="backend",
                label="Backend",
                path=backend_json.parent,
                resume=ResumeParser(json_path=str(backend_json)).load(),
                tex_path=backend_tex if backend_tex.exists() else android_tex,
                aliases=["BACKEND", "Java"],
                priority=2,
            )
        )
    return profiles


def _ensure_profile_json(child: Path, settings) -> Path | None:
    """Return path to master_resume.json, generating it from master.tex if needed.

    Valid profile folder needs either:
      - master_resume.json, or
      - master.tex (JSON is auto-created next to it)
    """
    json_path = child / "master_resume.json"
    tex = child / "master.tex"
    if not tex.exists():
        legacy = PROJECT_ROOT / f"data/resume/master_{child.name}.tex"
        if legacy.exists():
            tex = legacy

    if json_path.exists():
        return json_path

    if not tex.exists():
        logger.warning(
            "profile_missing_json_and_tex",
            profile=child.name,
            hint="Add master.tex or master_resume.json",
        )
        return None

    try:
        from job_agent.resume.tex_to_json import convert_tex_file

        convert_tex_file(tex, json_path)
        logger.info(
            "profile_json_generated_from_tex",
            profile=child.name,
            tex=str(tex),
            json=str(json_path),
        )
        print(f"  ✓ Generated {child.name}/master_resume.json from {tex.name}")
        return json_path
    except Exception as e:
        logger.error(
            "profile_json_generate_failed",
            profile=child.name,
            error=str(e)[:200],
        )
        return None


def load_profiles(
    profiles_dir: Path | None = None,
    active: Optional[List[str]] = None,
    *,
    respect_agent_flags: bool = True,
) -> List[ResumeProfile]:
    """Discover every profile folder under data/resume/profiles/.

    A folder is active if it has master_resume.json, OR master.tex (JSON is
    auto-generated from the .tex when missing). No code changes needed to add
    flutter/, devops/, etc.

    When respect_agent_flags is True (default):
      PROFILE_BASED_AGENT=true  → only profiles with PROFILE_<ID> enabled
      PROFILE_BASED_AGENT=false → every discovered profile (individual flags ignored)

    Pass respect_agent_flags=False to load every folder regardless of .env
    (tests / admin tooling).

    Profiles are always returned sorted by priority ascending (1 before 2).
    """
    settings = get_settings()
    root = profiles_dir or Path(getattr(settings, "resume_profiles_dir", "") or DEFAULT_PROFILES_DIR)
    if not root.is_absolute():
        root = PROJECT_ROOT / root

    master_on, profile_flags = profile_agent_flags()
    if respect_agent_flags and not master_on:
        logger.info(
            "profile_based_agent_disabled",
            hint="Loading all profiles; PROFILE_* flags ignored",
        )

    active_set = {a.strip().lower() for a in (active or []) if a.strip()}

    found: List[ResumeProfile] = []
    skipped_by_env = False
    if root.exists():
        for child in sorted(root.iterdir()):
            if not child.is_dir() or child.name.startswith("."):
                continue

            folder_priority, folder_id, folder_label = parse_profile_folder_name(child.name)

            # Explicit callers may list "android", "1-android", or "1-Android"
            names = {
                child.name.lower(),
                folder_id,
                f"{folder_priority}-{folder_id}",
                f"{folder_priority}-{folder_label}".lower(),
            }
            if active_set and not (names & active_set):
                continue
            json_path = _ensure_profile_json(child, settings)
            if not json_path:
                continue

            meta: Dict = {}
            meta_path = child / "profile.json"
            if meta_path.exists():
                try:
                    parsed = json.loads(meta_path.read_text(encoding="utf-8"))
                    if isinstance(parsed, dict):
                        meta = parsed
                except Exception as e:
                    logger.warning("profile_meta_invalid", profile=child.name, error=str(e))

            else:
                from job_agent.profiles.query_generator import default_title_hints

                meta = {
                    "id": folder_id,
                    "label": folder_label,
                    "priority": folder_priority,
                    "aliases": [],
                    "title_hints": default_title_hints(folder_id, folder_label),
                }
                try:
                    with meta_path.open("x", encoding="utf-8") as f:
                        json.dump(meta, f, indent=2, ensure_ascii=False)
                        f.write("\n")
                except FileExistsError:
                    pass
                except OSError as e:
                    logger.warning("profile_meta_write_failed", profile=child.name, error=str(e))

            names.add(str(meta.get("id") or folder_id))
            if (
                respect_agent_flags
                and not _profile_allowed(names, master_on, profile_flags)
            ):
                skipped_by_env = True
                logger.info("profile_agent_disabled", profile=child.name, id=folder_id)
                continue

            tex = child / "master.tex"
            if not tex.exists():
                # Prefer canonical id for legacy master_android.tex etc.
                legacy = PROJECT_ROOT / f"data/resume/master_{folder_id}.tex"
                if not legacy.exists():
                    legacy = PROJECT_ROOT / f"data/resume/master_{child.name}.tex"
                if legacy.exists():
                    tex = legacy
                elif folder_id == "android":
                    tex = Path(settings.master_resume_tex)

            try:
                resume = ResumeParser(json_path=str(json_path)).load()
            except Exception as e:
                logger.error("profile_load_failed", profile=child.name, error=str(e))
                continue

            pid = str(meta.get("id") or folder_id).strip().lower() or folder_id
            try:
                numbered = _PRIORITY_PREFIX_RE.match(child.name) or _PRIORITY_SUFFIX_RE.match(child.name)
                priority = folder_priority if numbered else int(meta.get("priority", folder_priority))
            except (TypeError, ValueError):
                priority = folder_priority

            found.append(
                ResumeProfile(
                    id=pid,
                    label=str(meta.get("label") or folder_label or child.name.title()),
                    path=child,
                    resume=resume,
                    tex_path=tex,
                    aliases=[str(a) for a in meta.get("aliases", [])],
                    title_hints=[str(t) for t in meta.get("title_hints", [])],
                    priority=priority,
                )
            )

    if not found and not skipped_by_env and profiles_dir is None and active is None:
        logger.warning("profiles_dir_empty_using_legacy", path=str(root))
        found = _legacy_fallback_profiles()
        if respect_agent_flags and found:
            filtered: List[ResumeProfile] = []
            for p in found:
                if _profile_allowed(p.name_keys() | {p.id, p.label.lower()}, master_on, profile_flags):
                    filtered.append(p)
                else:
                    skipped_by_env = True
            found = filtered
    elif not found and skipped_by_env:
        logger.info("no_profiles_enabled_for_agents")

    # Lower number = higher priority (1 before 2); stable by id
    found.sort(key=lambda p: (p.priority, p.id))

    logger.info(
        "profiles_loaded",
        count=len(found),
        ids=[p.id for p in found],
        priorities={p.id: p.priority for p in found},
        profile_based_agent=master_on if respect_agent_flags else None,
    )
    return found


def profiles_by_id(profiles: List[ResumeProfile]) -> Dict[str, ResumeProfile]:
    return {p.id: p for p in profiles}


def resolve_profile(
    profiles: List[ResumeProfile],
    profile_id: str | None = None,
    resume_used: str | None = None,
) -> ResumeProfile | None:
    """Resolve snapshot resume_used / profile id to a ResumeProfile."""
    by_id = profiles_by_id(profiles)
    key = (profile_id or resume_used or "").strip()
    if not key:
        return profiles[0] if profiles else None
    lower = key.lower()
    # "Hybrid" is a role track, not a profile — caller should re-score; don't force Android
    if lower == "hybrid":
        return None
    if lower in by_id:
        return by_id[lower]
    # Legacy "Android" / "Backend" / "Flutter" / "Java" labels
    for p in profiles:
        if p.label.lower() == lower or lower in {a.lower() for a in p.aliases}:
            return p
        if p.id == lower:
            return p
        if _flag_key(key) in p.name_keys():
            return p
    return None


def role_allowed_by_profiles(
    role: str | None,
    profiles: Sequence[ResumeProfile],
) -> bool:
    """True when a job's role/category belongs to one of the active profiles.

    Hybrid / empty roles stay allowed whenever any profile is loaded so
    re-scoring can pick the best enabled track.
    """
    if not profiles:
        return False
    text = (role or "").strip()
    if not text or text.upper() in {"HYBRID", "UNKNOWN", "DEFAULT"}:
        return True
    return resolve_profile(list(profiles), resume_used=text) is not None


def filter_by_active_profiles(
    items: Sequence,
    profiles: Sequence[ResumeProfile],
    *,
    role_getter,
) -> list:
    """Keep only items whose role maps to an active (priority-sorted) profile set."""
    if not profiles:
        return []
    return [item for item in items if role_allowed_by_profiles(role_getter(item), profiles)]

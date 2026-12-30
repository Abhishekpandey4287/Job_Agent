"""Read-only access to SQLite jobs and filesystem profiles. Never write SQLite here
except through existing agent scripts (sole writers).
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from job_agent.config import get_settings

_PRIORITY_PREFIX_RE = re.compile(r"^(\d+)[-_\s]+(.+)$")
_PRIORITY_SUFFIX_RE = re.compile(r"^(.+?)[-_\s]+(\d+)$")


def _parse_folder_priority(folder_name: str) -> tuple[int, str]:
    """Return (priority, raw_id) for 1-Android or Android-1 style names."""
    m = _PRIORITY_PREFIX_RE.match(folder_name)
    if m:
        return int(m.group(1)), m.group(2).strip()
    m = _PRIORITY_SUFFIX_RE.match(folder_name)
    if m:
        return int(m.group(2)), m.group(1).strip()
    return 999, folder_name


def _engine() -> Engine:
    settings = get_settings()
    url = settings.database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args)


def list_jobs(
    *,
    min_score: float | None = None,
    status: str | None = None,
    company: str | None = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    clauses = ["1=1"]
    params: Dict[str, Any] = {"limit": limit}
    if min_score is not None:
        clauses.append("match_score >= :min_score")
        params["min_score"] = min_score
    if status:
        clauses.append("application_status = :status")
        params["status"] = status
    if company:
        clauses.append("company LIKE :company")
        params["company"] = f"%{company}%"
    sql = text(
        f"""
        SELECT job_id, company, title, location, source, job_url, application_url,
               match_score, match_category, match_reason, matching_skills,
               missing_requirements, application_status, date_posted, date_discovered,
               resume_path, resume_tex_path, cover_letter_path
        FROM jobs
        WHERE {' AND '.join(clauses)}
        ORDER BY match_score DESC NULLS LAST, date_discovered DESC
        LIMIT :limit
        """
    )
    # SQLite ignores NULLS LAST — still fine
    with _engine().connect() as conn:
        try:
            rows = conn.execute(sql, params).mappings().all()
        except Exception:
            sql2 = text(
                f"""
                SELECT job_id, company, title, location, source, job_url, application_url,
                       match_score, match_category, match_reason, matching_skills,
                       missing_requirements, application_status, date_posted, date_discovered,
                       resume_path, resume_tex_path, cover_letter_path
                FROM jobs
                WHERE {' AND '.join(clauses)}
                ORDER BY match_score DESC, date_discovered DESC
                LIMIT :limit
                """
            )
            rows = conn.execute(sql2, params).mappings().all()
    return [dict(r) for r in rows]


def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    sql = text("SELECT * FROM jobs WHERE job_id = :job_id LIMIT 1")
    with _engine().connect() as conn:
        row = conn.execute(sql, {"job_id": job_id}).mappings().first()
    return dict(row) if row else None


def dashboard_counts() -> Dict[str, Any]:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    with _engine().connect() as conn:
        total = conn.execute(text("SELECT COUNT(*) FROM jobs")).scalar() or 0
        today_n = conn.execute(
            text(
                "SELECT COUNT(*) FROM jobs WHERE date(date_discovered) = :d"
            ),
            {"d": today},
        ).scalar() or 0
        high = conn.execute(
            text("SELECT COUNT(*) FROM jobs WHERE match_score >= 80")
        ).scalar() or 0
        applied = conn.execute(
            text("SELECT COUNT(*) FROM jobs WHERE application_status = 'APPLIED'")
        ).scalar() or 0
        interview = conn.execute(
            text("SELECT COUNT(*) FROM jobs WHERE application_status = 'INTERVIEW'")
        ).scalar() or 0
        offer = conn.execute(
            text("SELECT COUNT(*) FROM jobs WHERE application_status = 'OFFER'")
        ).scalar() or 0
    return {
        "jobsTotal": total,
        "jobsToday": today_n,
        "highScoring": high,
        "applications": applied,
        "interviews": interview,
        "offers": offer,
    }


def profiles_dir() -> Path:
    settings = get_settings()
    raw = getattr(settings, "resume_profiles_dir", "") or ""
    if raw:
        return Path(raw).expanduser().resolve()
    return settings.project_root / "data" / "resume" / "profiles"


def list_profiles() -> List[Dict[str, Any]]:
    from job_agent.profiles import _flag_key, _profile_allowed, profile_agent_flags

    root = profiles_dir()
    if not root.exists():
        return []
    master_on, profile_flags = profile_agent_flags()
    items = []
    for path in sorted(root.iterdir()):
        if not path.is_dir() or path.name.startswith("."):
            continue
        priority, folder_id = _parse_folder_priority(path.name)
        profile_id = folder_id.lower().replace(" ", "-")
        meta_path = path / "profile.json"
        meta = {}
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except Exception:
                meta = {}
        names = {
            path.name.lower(),
            profile_id,
            _flag_key(folder_id),
            f"{priority}-{profile_id}",
        }
        if meta.get("id"):
            names.add(_flag_key(str(meta["id"])))
        agent_enabled = _profile_allowed(names, master_on, profile_flags)
        # Filesystem meta toggle OR env agent selection — both must allow execution
        enabled = bool(meta.get("enabled", True)) and agent_enabled
        files = [p.name for p in path.iterdir() if p.is_file()]
        items.append(
            {
                "id": str(meta.get("id") or profile_id).strip().lower(),
                "folderName": path.name,
                "priority": meta.get("priority", priority),
                "enabled": enabled,
                "agentEnabled": agent_enabled,
                "profileBasedAgent": master_on,
                "files": files,
                "hasMasterJson": (path / "master_resume.json").exists(),
            }
        )
    # Priority ascending (1 = highest)
    items.sort(key=lambda p: (int(p.get("priority") or 999), p.get("id") or ""))
    return items


def create_profile(folder_name: str, *, enabled: bool = True) -> Dict[str, Any]:
    from job_platform.security_files import assert_safe_folder_name, resolve_under

    folder_name = assert_safe_folder_name(folder_name)
    root = profiles_dir()
    root.mkdir(parents=True, exist_ok=True)
    dest = resolve_under(root, folder_name)
    if dest.exists():
        raise FileExistsError(folder_name)
    dest.mkdir(parents=True)
    priority, _ = _parse_folder_priority(folder_name)
    meta = {"enabled": enabled, "priority": priority}
    (dest / "profile.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return next(p for p in list_profiles() if p["folderName"] == folder_name)


def update_profile(folder_name: str, *, enabled: bool | None = None, priority: int | None = None) -> Dict[str, Any]:
    from job_platform.security_files import assert_safe_folder_name, resolve_under

    folder_name = assert_safe_folder_name(folder_name)
    dest = resolve_under(profiles_dir(), folder_name)
    if not dest.is_dir():
        raise FileNotFoundError(folder_name)
    meta_path = dest / "profile.json"
    meta = {}
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if enabled is not None:
        meta["enabled"] = enabled
    if priority is not None:
        meta["priority"] = priority
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return next(p for p in list_profiles() if p["folderName"] == folder_name)


def delete_profile(folder_name: str, *, confirm: bool) -> None:
    from job_platform.security_files import assert_safe_folder_name, resolve_under

    if not confirm:
        raise ValueError("confirm=true required")
    folder_name = assert_safe_folder_name(folder_name)
    dest = resolve_under(profiles_dir(), folder_name)
    if not dest.is_dir():
        raise FileNotFoundError(folder_name)
    backup_name = f".backup-{folder_name}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
    backup = resolve_under(profiles_dir(), backup_name)
    shutil.move(str(dest), str(backup))


def save_profile_file(folder_name: str, filename: str, data: bytes) -> str:
    from job_platform.security_files import (
        assert_safe_filename,
        assert_safe_folder_name,
        assert_safe_tex_content,
        resolve_under,
    )

    folder_name = assert_safe_folder_name(folder_name)
    filename = assert_safe_filename(filename)
    allowed = {".json", ".tex", ".pdf"}
    suffix = Path(filename).suffix.lower()
    if suffix not in allowed:
        raise ValueError(f"Unsupported file type: {suffix}")
    if len(data) > 10 * 1024 * 1024:
        raise ValueError("File too large (max 10MB)")
    if len(data) == 0:
        raise ValueError("Empty file rejected")
    dest_dir = resolve_under(profiles_dir(), folder_name)
    if not dest_dir.is_dir():
        raise FileNotFoundError(folder_name)
    if suffix == ".json":
        json.loads(data.decode("utf-8"))
    if suffix == ".tex":
        assert_safe_tex_content(data)
    target = resolve_under(dest_dir, filename)
    if target.exists():
        bak = dest_dir / f"{target.name}.bak-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        shutil.copy2(target, bak)
    target.write_bytes(data)
    return str(target)

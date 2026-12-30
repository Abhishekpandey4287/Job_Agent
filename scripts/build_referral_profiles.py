#!/usr/bin/env python3
"""Thin CLI wrapper — referral core lives in job_agent.outreach.referral_service."""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
os.chdir(PROJECT_ROOT)
sys.path.insert(0, str(PROJECT_ROOT))

VENV_PYTHON = PROJECT_ROOT / ".venv" / "bin" / "python3"
if VENV_PYTHON.exists() and Path(sys.executable).resolve() != VENV_PYTHON.resolve():
    os.execv(str(VENV_PYTHON), [str(VENV_PYTHON), *sys.argv])

from job_agent.outreach.referral_service import (  # noqa: E402
    CURATED,
    company_key,
    merge_candidates,
    profile_from_dict,
    run_referral_for_excel,
)

# Re-export for any external imports of this module.
__all__ = [
    "CURATED",
    "company_key",
    "merge_candidates",
    "profile_from_dict",
    "run_referral_for_excel",
    "main",
]


async def main() -> None:
    out = PROJECT_ROOT / "output"
    today = datetime.utcnow().strftime("%Y-%m-%d")
    day = out / today
    excel = day / f"android_backend_jobs_{today}.xlsx"
    if not excel.exists():
        matches = sorted(out.glob("*/android_backend_jobs_*.xlsx"), reverse=True)
        if not matches:
            raise SystemExit("No Excel found")
        excel = matches[0]
    await run_referral_for_excel(excel)


if __name__ == "__main__":
    asyncio.run(main())

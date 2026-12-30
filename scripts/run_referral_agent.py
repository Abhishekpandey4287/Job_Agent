#!/usr/bin/env python3
"""Referral Agent CLI — thin adapter over job_agent.agents.ReferralAgent.

Usage:
  .venv/bin/python3 scripts/run_referral_agent.py
  .venv/bin/python3 scripts/run_referral_agent.py --excel output/.../android_backend_jobs_....xlsx
  .venv/bin/python3 scripts/run_referral_agent.py --yes
"""

from __future__ import annotations

import argparse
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

from job_agent.agents.contracts import AgentRequest  # noqa: E402
from job_agent.agents.factory import create_agent  # noqa: E402
from job_agent.config import get_settings  # noqa: E402
from job_agent.logging_config import setup_logging  # noqa: E402


def resolve_excel(explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit).expanduser().resolve()
        if not path.exists():
            raise SystemExit(f"Excel not found: {path}")
        return path

    out = PROJECT_ROOT / "output"
    today = datetime.utcnow().strftime("%Y-%m-%d")
    candidate = out / today / f"android_backend_jobs_{today}.xlsx"
    if candidate.exists():
        return candidate
    matches = sorted(out.glob("*/android_backend_jobs_*.xlsx"), reverse=True)
    if not matches:
        raise SystemExit("No job-tracking Excel found under output/. Run job search first.")
    return matches[0]


def confirm(excel: Path, auto_yes: bool) -> bool:
    print("=" * 60)
    print("REFERRAL AGENT")
    print("=" * 60)
    print("This is separate from job fetching.")
    print("It will research referral contacts and write ≤250-char messages.")
    print("No LinkedIn browser scraping.")
    print(f"\nInput Excel: {excel}")
    if auto_yes:
        return True
    try:
        answer = input("\nProceed? [yes/no]: ").strip().lower()
    except EOFError:
        answer = "no"
    return answer in ("y", "yes")


def main() -> None:
    parser = argparse.ArgumentParser(description="Standalone Referral Agent")
    parser.add_argument("--excel", help="Path to job-tracking Excel from job search")
    parser.add_argument("--yes", "-y", action="store_true", help="Skip yes/no confirmation")
    args = parser.parse_args()

    settings = get_settings()
    setup_logging(settings.log_level, Path(settings.log_dir))

    excel = resolve_excel(args.excel)
    if not confirm(excel, args.yes):
        print("Cancelled.")
        return

    agent = create_agent("referral")
    result = asyncio.run(
        agent.run(AgentRequest(excel_path=excel, verbose=True, auto_confirm=True))
    )
    if not result.success:
        raise SystemExit(result.message or "Referral agent failed")

    print("\n" + "=" * 60)
    print("REFERRAL AGENT COMPLETE")
    print("=" * 60)
    print(f"  Companies: {result.metrics.get('companies', 0)}")
    print(f"  Profiles:  {result.metrics.get('profiles', 0)}")
    if result.artifact("referral_xlsx"):
        print(f"  Excel:     {result.artifact('referral_xlsx').resolve()}")
    if result.artifact("referral_md"):
        print(f"  Markdown:  {result.artifact('referral_md').resolve()}")
    print("\n  Open each LinkedIn URL and confirm before sending messages.")


if __name__ == "__main__":
    main()

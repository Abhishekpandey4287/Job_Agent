#!/usr/bin/env python3
"""Execute discovery (+ optional resume / referral) via the agent orchestrator.

CLI argv is stable for job_platform allowlist:
  scripts/run_full_search.py [--with-resume] [--skip-referral]
"""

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

from job_agent.agents.contracts import AgentRequest  # noqa: E402
from job_agent.agents.factory import create_default_orchestrator  # noqa: E402
from job_agent.config import get_settings  # noqa: E402
from job_agent.discovery.browser.cdp import detect_cdp  # noqa: E402
from job_agent.logging_config import setup_logging  # noqa: E402


def _prompt_yes(question: str, *, auto_yes: bool = False, default_no: bool = False) -> bool:
    if auto_yes:
        print(f"\n{question} yes")
        return True
    if default_no:
        print(f"\n{question} no")
        return False
    try:
        answer = input(f"\n{question} ").strip().lower()
    except EOFError:
        answer = "no"
    return answer in ("y", "yes")


async def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_level, Path(settings.log_dir))

    auto_resume = "--with-resume" in sys.argv
    skip_referral = "--skip-referral" in sys.argv

    cdp = await detect_cdp()
    request = AgentRequest(
        day=datetime.utcnow().date(),
        cdp_url=cdp,
        with_resume=auto_resume,
        skip_referral=skip_referral,
        verbose=True,
    )

    orch = create_default_orchestrator()
    results = await orch.run(["discovery"], request)

    discovery = results[0] if results else None
    if not discovery or not discovery.success:
        print("Discovery failed; stopping.")
        return

    # Propagate discovery artifacts into follow-up agents
    follow = AgentRequest(
        day=request.day,
        excel_path=discovery.artifact("excel"),
        snapshot_path=discovery.artifact("snapshot"),
        output_dir=discovery.artifact("output_dir"),
        cdp_url=request.cdp_url,
        verbose=True,
        auto_confirm=True,
    )

    print("\n" + "=" * 60)
    print("RESUME AGENT (separate from job search)")
    print("=" * 60)
    print("Enrich JDs, tailor resumes, write cover letters for top matches.")
    print(f"Input snapshot: {follow.snapshot_path}")
    if _prompt_yes("Run Resume Agent now? [yes/no]:", auto_yes=auto_resume):
        print("\nStarting Resume Agent...\n")
        resume_results = await orch.run(["resume"], follow)
        if resume_results and resume_results[0].success:
            follow = AgentRequest(
                day=follow.day,
                excel_path=resume_results[0].artifact("excel") or follow.excel_path,
                snapshot_path=resume_results[0].artifact("snapshot") or follow.snapshot_path,
                output_dir=resume_results[0].artifact("output_dir") or follow.output_dir,
                verbose=True,
            )
    else:
        print("Skipped. Run later with:")
        print("  .venv/bin/python3 scripts/run_resume_agent.py")

    print("\n" + "=" * 60)
    print("REFERRAL AGENT (separate from job search)")
    print("=" * 60)
    print("Find referral contacts + personalized messages (≤250 chars).")
    print("Uses Hunter.io / public web only — does NOT scrape LinkedIn.")
    print(f"Input Excel: {follow.excel_path}")
    if _prompt_yes(
        "Run Referral Agent now? [yes/no]:",
        auto_yes=False,
        default_no=skip_referral,
    ):
        print("\nStarting Referral Agent...\n")
        await orch.run(["referral"], follow)
    else:
        print("Skipped. Run later with:")
        print("  .venv/bin/python3 scripts/run_referral_agent.py")


if __name__ == "__main__":
    asyncio.run(main())

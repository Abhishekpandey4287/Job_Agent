#!/usr/bin/env python3
"""Run discovery via the agent orchestrator, probing Brave CDP first.

Usage:
    python scripts/run_browser_discovery.py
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
from job_agent.database.models import init_db  # noqa: E402
from job_agent.discovery.browser.cdp import detect_cdp  # noqa: E402
from job_agent.logging_config import setup_logging  # noqa: E402


async def main() -> None:
    print(f"Working directory: {os.getcwd()}")
    settings = get_settings()
    setup_logging(settings.log_level, Path(settings.log_dir))
    init_db()

    cdp = await detect_cdp()
    if cdp:
        print(f"Connected to Brave CDP at {cdp}")
    else:
        print("WARNING: Brave CDP not available — using public APIs + cloud browser if enabled.")
        print("For logged-in portal jobs, launch Brave first:")
        print(f"  {PROJECT_ROOT}/scripts/start_brave_debug.sh")
        print()

    print("Starting discovery via agent orchestrator...")
    orch = create_default_orchestrator()
    results = await orch.run(
        ["discovery"],
        AgentRequest(
            day=datetime.utcnow().date(),
            cdp_url=cdp,
            verbose=True,
            skip_referral=True,
        ),
    )
    result = results[0] if results else None
    if not result:
        print("Discovery produced no result.")
        return

    print(f"\nDiscovery {'complete' if result.success else 'FAILED'}!")
    print(f"  {result.message}")
    for key, path in result.artifacts.items():
        print(f"  {key}: {path}")
    metrics = result.metrics or {}
    if metrics.get("browser_skipped"):
        print(f"  Browser skipped: {metrics.get('browser_skip_reason', 'yes')}")
    coverage = metrics.get("coverage_lines") or []
    for line in coverage[:12]:
        print(f"  {line}")
    if result.errors:
        print(f"  Errors ({len(result.errors)}):")
        for e in result.errors[:5]:
            print(f"    - {e[:120]}")


if __name__ == "__main__":
    asyncio.run(main())

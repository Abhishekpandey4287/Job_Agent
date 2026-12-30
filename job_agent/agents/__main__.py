"""Optional local CLI: ``python -m job_agent.agents <preset>``.

Platform allowlist continues to use ``scripts/run_*.py`` (argv unchanged).
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime
from pathlib import Path

from job_agent.agents.contracts import AgentRequest
from job_agent.agents.factory import PRESET_STEPS, create_default_orchestrator, steps_for_preset
from job_agent.config import get_settings
from job_agent.discovery.browser.cdp import detect_cdp
from job_agent.logging_config import setup_logging


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Job agent pipeline CLI")
    parser.add_argument(
        "preset",
        nargs="?",
        default="discovery",
        choices=sorted(PRESET_STEPS),
        help="Pipeline preset (default: discovery)",
    )
    parser.add_argument("--excel", type=Path, help="Excel path (resume/referral)")
    parser.add_argument("--snapshot", type=Path, help="top_matches.json path")
    parser.add_argument("--with-resume", action="store_true")
    parser.add_argument("--skip-referral", action="store_true", default=True)
    parser.add_argument("--include-referral", action="store_true")
    args = parser.parse_args(argv)

    settings = get_settings()
    setup_logging(settings.log_level, Path(settings.log_dir))

    async def _run() -> int:
        cdp = await detect_cdp() if args.preset in ("discovery", "full_pipeline") else ""
        steps = steps_for_preset(args.preset)
        if args.preset == "discovery" and args.with_resume:
            steps = ["discovery", "resume"]
        if args.include_referral and "referral" not in steps:
            steps = list(steps) + ["referral"]

        request = AgentRequest(
            day=datetime.utcnow().date(),
            excel_path=args.excel,
            snapshot_path=args.snapshot,
            cdp_url=cdp,
            with_resume=args.with_resume or "resume" in steps,
            skip_referral=not args.include_referral,
            verbose=True,
        )
        orch = create_default_orchestrator()
        results = await orch.run(steps, request)
        for r in results:
            status = "OK" if r.success else "FAIL"
            print(f"[{status}] {r.agent_id}: {r.message}")
        return 0 if all(r.success for r in results) else 1

    return asyncio.run(_run())


if __name__ == "__main__":
    sys.exit(main())

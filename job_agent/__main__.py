"""CLI entry point for the Job Search Agent."""

import asyncio
import sys

import uvicorn

from job_agent.agents.contracts import AgentRequest
from job_agent.agents.factory import create_default_orchestrator
from job_agent.config import get_settings
from job_agent.logging_config import setup_logging


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "search":
        settings = get_settings()
        setup_logging(settings.log_level)
        # Canonical path: same orchestrator as scripts/run_full_search.py
        with_resume = "--with-resume" in sys.argv
        skip_referral = "--skip-referral" in sys.argv or "--with-resume" not in sys.argv

        async def _run():
            from datetime import datetime

            orch = create_default_orchestrator()
            request = AgentRequest(
                day=datetime.utcnow().date(),
                with_resume=with_resume,
                skip_referral=skip_referral,
                verbose=True,
                auto_confirm=True,
            )
            steps = ["discovery"]
            if with_resume:
                steps.append("resume")
            if not skip_referral:
                steps.append("referral")
            return await orch.run(steps, request)

        results = asyncio.run(_run())
        print("\nPipeline complete!")
        for r in results:
            status = "ok" if r.success else "FAIL"
            print(f"  [{status}] {r.agent_id}: {r.message}")
            if r.metrics:
                for k, v in r.metrics.items():
                    if k in ("source_stats", "profile_match_counts"):
                        continue
                    print(f"    {k}: {v}")
            if r.errors:
                for e in r.errors[:5]:
                    print(f"    error: {e[:120]}")
        return

    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        settings = get_settings()
        uvicorn.run(
            "job_agent.api.main:app",
            host=settings.api_host,
            port=settings.api_port,
            reload=False,
        )
        return

    print("Job Search Agent")
    print("  python -m job_agent search [--with-resume] [--skip-referral]")
    print("  python -m job_agent serve")
    print("  Prefer: python scripts/run_full_search.py --with-resume --skip-referral")


if __name__ == "__main__":
    main()

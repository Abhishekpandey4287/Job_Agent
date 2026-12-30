"""Shared input/output contracts for all agents."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AgentRequest:
    """Immutable run parameters shared across agents.

    Artifact paths may be empty on entry; the orchestrator fills them from
    earlier agents' results (discovery → resume → referral).
    """

    day: date | None = None
    snapshot_path: Path | None = None
    excel_path: Path | None = None
    output_dir: Path | None = None
    cdp_url: str = ""
    with_resume: bool = False
    skip_referral: bool = True
    verbose: bool = True
    auto_confirm: bool = True


@dataclass
class AgentResult:
    """Structured outcome of a single agent run."""

    agent_id: str
    success: bool
    message: str = ""
    artifacts: dict[str, Path] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    def artifact(self, key: str) -> Path | None:
        return self.artifacts.get(key)

"""Structured per-source discovery statistics."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List


@dataclass
class SourceStats:
    name: str
    status: str = "PENDING"  # SUCCESS | FAILED | BLOCKED | SKIPPED | DISABLED
    raw_discovered: int = 0
    stage: str = ""
    error: str = ""
    blocked_reason: str = ""
    queries_run: int = 0

    def mark_success(self, count: int) -> None:
        self.status = "SUCCESS"
        self.raw_discovered = count

    def mark_blocked(self, reason: str) -> None:
        self.status = "BLOCKED"
        self.blocked_reason = reason
        self.stage = "security_challenge"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class DiscoveryStatsCollector:
    """Collect and print source-level discovery metrics."""

    def __init__(self) -> None:
        self._sources: Dict[str, SourceStats] = {}

    def get(self, name: str) -> SourceStats:
        if name not in self._sources:
            self._sources[name] = SourceStats(name=name)
        return self._sources[name]

    def to_dict(self) -> Dict[str, Any]:
        sources = [self._sources[k].to_dict() for k in sorted(self._sources.keys())]
        by_status: Dict[str, int] = {}
        for s in sources:
            by_status[s["status"]] = by_status.get(s["status"], 0) + 1
        return {
            "sources": sources,
            "by_status": by_status,
            "total_sources": len(sources),
            "successful": by_status.get("SUCCESS", 0),
            "blocked": by_status.get("BLOCKED", 0),
            "disabled": by_status.get("DISABLED", 0),
            "failed": by_status.get("FAILED", 0),
        }

    def coverage_lines(self) -> List[str]:
        """Short operator-facing coverage summary."""
        data = self.to_dict()
        lines = [
            f"Sources: {data['total_sources']} "
            f"(ok={data['successful']}, blocked={data['blocked']}, "
            f"disabled={data['disabled']}, failed={data['failed']})"
        ]
        for s in data["sources"]:
            if s["status"] in ("BLOCKED", "FAILED"):
                detail = s.get("blocked_reason") or s.get("error") or ""
                lines.append(f"  ! {s['name']}: {s['status']} {detail[:60]}")
            elif s["status"] == "DISABLED":
                lines.append(f"  - {s['name']}: skipped ({(s.get('error') or '')[:50]})")
        return lines

    def record_success(self, name: str, count: int, queries_run: int = 1) -> None:
        stat = self.get(name)
        stat.mark_success(count)
        stat.queries_run += queries_run

    def record_blocked(self, name: str, reason: str) -> None:
        self.get(name).mark_blocked(reason)

    def record_disabled(self, name: str, reason: str = "not configured") -> None:
        stat = self.get(name)
        stat.status = "DISABLED"
        stat.error = reason

    def merge_portal_counts(self, portal_counts: Dict[str, int], blocked: Dict[str, str]) -> None:
        for portal, count in portal_counts.items():
            if portal in blocked:
                reason = blocked[portal]
                # Early-abort empty/login walls are not security challenges
                if "0 jobs" in reason or "login" in reason.lower() or "selector" in reason.lower():
                    self.record_disabled(portal, reason)
                else:
                    self.record_blocked(portal, reason)
            elif count == 0:
                self.record_disabled(portal, "0 jobs (login wall / selector / empty)")
            else:
                self.record_success(portal, count)

    def format_health(self) -> str:
        lines = ["SOURCE HEALTH"]
        for name in sorted(self._sources.keys()):
            s = self._sources[name]
            if s.status == "SUCCESS":
                mark = "✅" if s.raw_discovered > 0 else "⚠️"
                lines.append(f"  {name:<22} {mark} {s.raw_discovered}")
            elif s.status == "BLOCKED":
                lines.append(f"  {name:<22} ❌ BLOCKED {s.blocked_reason[:40]}")
            elif s.status == "DISABLED":
                lines.append(f"  {name:<22} ⏭  {s.error[:40]}")
            elif s.status == "FAILED":
                lines.append(f"  {name:<22} ❌ {s.error[:40]}")
            else:
                lines.append(f"  {name:<22} {s.status} {s.raw_discovered}")
        return "\n".join(lines)

    def format_summary(
        self,
        total_raw: int,
        after_dedup: int,
        profile_counts: dict[str, int],
        within_24h: int,
        top_count: int,
    ) -> str:
        lines = [
            "=" * 44,
            "JOB SOURCE DISCOVERY",
            "=" * 44,
        ]
        for name in sorted(self._sources.keys()):
            s = self._sources[name]
            if s.status == "SUCCESS":
                lines.append(f"{name:<22} SUCCESS   {s.raw_discovered:>4} jobs")
            elif s.status == "BLOCKED":
                lines.append(f"{name:<22} BLOCKED   {s.blocked_reason[:30]}")
            elif s.status == "DISABLED":
                lines.append(f"{name:<22} DISABLED  {s.error[:30]}")
            elif s.status == "FAILED":
                lines.append(f"{name:<22} FAILED    {s.stage}: {s.error[:24]}")
            else:
                lines.append(f"{name:<22} {s.status:<8}  {s.raw_discovered:>4} jobs")

        lines.extend([
            "-" * 44,
            f"Total raw jobs:        {total_raw}",
            f"After deduplication:   {after_dedup}",
            *(f"Relevant {name}: {count}" for name, count in profile_counts.items()),
            f"Jobs within 24h:       {within_24h}",
            f"Top jobs in report:    {top_count}",
            "=" * 44,
        ])
        return "\n".join(lines)

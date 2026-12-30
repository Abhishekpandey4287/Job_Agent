"""Profile catalog abstraction (Dependency Inversion for PROFILE_* gating)."""

from __future__ import annotations

from typing import Protocol, Sequence, runtime_checkable

from job_agent.profiles import ResumeProfile, load_profiles, profile_agent_flags, role_allowed_by_profiles


@runtime_checkable
class ProfileCatalog(Protocol):
    """Active resume profiles for agent execution."""

    def load_active(self) -> list[ResumeProfile]: ...

    def profile_based_agent_enabled(self) -> bool: ...

    def role_allowed(self, role: str | None, profiles: Sequence[ResumeProfile]) -> bool: ...


class DefaultProfileCatalog:
    """Production catalog backed by ``data/resume/profiles`` + ``.env`` flags."""

    def load_active(self) -> list[ResumeProfile]:
        return load_profiles()

    def profile_based_agent_enabled(self) -> bool:
        master, _ = profile_agent_flags()
        return master

    def role_allowed(self, role: str | None, profiles: Sequence[ResumeProfile]) -> bool:
        return role_allowed_by_profiles(role, profiles)

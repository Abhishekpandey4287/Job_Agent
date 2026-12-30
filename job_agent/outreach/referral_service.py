"""Referral research service — curated contacts + optional Hunter.io.

Domain logic lives here (not under ``scripts/``) so agents can depend on it
without inverting the dependency direction.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from job_agent.config import get_settings
from job_agent.outreach.hunter_client import HunterClient
from job_agent.outreach.referral_research import (
    CompanyResearchResult,
    ReferralProfile,
    TargetJob,
    _priority_for_title,
    build_referral_message,
    build_why,
    export_referral_excel,
    export_referral_markdown,
    load_jobs_from_excel,
)
from job_agent.profiles import ResumeProfile, load_profiles, profile_agent_flags, role_allowed_by_profiles

# Public-web verified seed profiles (current roles).
CURATED: dict[str, list[dict]] = {
    "gitlab": [
        {
            "person": "Tiffany Rea",
            "current_role": "Sr Backend Engineer - Developer Experience @ GitLab",
            "linkedin_url": "https://www.linkedin.com/in/tiffanyrea",
            "source": "public_web",
        },
        {
            "person": "Shinya Maeda",
            "current_role": "Staff Backend Engineer @ GitLab",
            "linkedin_url": "https://www.linkedin.com/in/shinya-maeda-830467129",
            "source": "public_web",
        },
        {
            "person": "Matthew Nohr",
            "current_role": "Backend Engineering Manager (Code Review) @ GitLab",
            "linkedin_url": "https://www.linkedin.com/in/matthewnohr",
            "source": "public_web",
        },
    ],
    "ust": [
        {
            "person": "Narendra Singh",
            "current_role": "Android Engineer @ UST (Bengaluru)",
            "linkedin_url": "https://www.linkedin.com/in/narendra-singh-87b6aa109",
            "source": "public_web",
        },
        {
            "person": "Jayakrishnan Krishnapillai",
            "current_role": "Lead Android Developer @ UST (Kochi)",
            "linkedin_url": "https://www.linkedin.com/in/jayakrishnan-krishnapillai-828719250",
            "source": "public_web",
        },
        {
            "person": "Nimith Thomas",
            "current_role": "Lead Android Engineer @ UST",
            "linkedin_url": "https://www.linkedin.com/in/nimithth",
            "source": "public_web",
        },
    ],
    "rentokil pci": [
        {
            "person": "KRISHNA NEEHAR REDDY GUNTURU",
            "current_role": "Mobile Engineer @ Rentokil Initial",
            "linkedin_url": "https://www.linkedin.com/in/krishna-neehar-reddy-gunturu-94b30453",
            "source": "public_web",
        },
    ],
    "aimbeat technology": [
        {
            "person": "Uzma Ansari",
            "current_role": "Senior Android Developer @ Aimbeat Softech Pvt Ltd",
            "linkedin_url": "https://www.linkedin.com/in/uzma-ansari-677854196",
            "source": "public_web",
        },
    ],
    "origin info system": [
        {
            "person": "Amarendra Maharana",
            "current_role": "Android Developer @ Origin Info System",
            "linkedin_url": "https://www.linkedin.com/in/amarendra-maharana-51962425b",
            "source": "public_web",
        },
    ],
    "isync evolution": [
        {
            "person": "Alakh Pandya",
            "current_role": "Senior Software Developer @ iSyncEvolution",
            "linkedin_url": "https://www.linkedin.com/in/alakhpandya",
            "source": "public_web",
        },
    ],
}


def company_key(name: str) -> str:
    return name.strip().lower()


def profile_from_dict(job: TargetJob, c: dict) -> ReferralProfile:
    role = c.get("current_role") or c.get("position") or ""
    person = c.get("person") or c.get("name") or ""
    _, prio = _priority_for_title(role)
    msg = build_referral_message(
        person, role, job.company, job.job_title, job.role_category, prio
    )
    assert len(msg) <= 250, f"Message too long ({len(msg)}): {msg}"
    linkedin = c.get("linkedin_url") or ""
    email = c.get("email") or ""
    why = build_why(role, job.company, job.job_title, prio)
    if email and not linkedin:
        why += f" Hunter email available ({email}); confirm LinkedIn profile before messaging."
    return ReferralProfile(
        company=job.company,
        role_category=job.role_category,
        person=person,
        current_role=role or "Role not confirmed",
        linkedin_url=linkedin,
        why=why,
        message=msg,
        characters=len(msg),
        priority=prio,
        job_title=job.job_title,
        verified=bool(linkedin or email),
        email=email,
        source=c.get("source") or "public_web",
    )


def merge_candidates(
    job: TargetJob, curated: list[dict], hunter: list[dict]
) -> list[ReferralProfile]:
    combined: list[dict] = []
    seen_names: set[str] = set()

    for c in curated:
        name = (c.get("person") or "").strip().lower()
        if name and name not in seen_names:
            seen_names.add(name)
            combined.append(c)

    for h in hunter:
        name = (h.get("name") or "").strip().lower()
        if not name or name in seen_names:
            for c in combined:
                if (c.get("person") or "").strip().lower() == name:
                    if h.get("email") and not c.get("email"):
                        c["email"] = h["email"]
                    if h.get("linkedin_url") and not c.get("linkedin_url"):
                        c["linkedin_url"] = h["linkedin_url"]
            continue
        seen_names.add(name)
        combined.append(
            {
                "person": h["name"],
                "current_role": h.get("position") or "",
                "linkedin_url": h.get("linkedin_url") or "",
                "email": h.get("email") or "",
                "source": "hunter",
                "relevance_score": h.get("relevance_score", 40),
            }
        )

    curated_names = {(c.get("person") or "").lower() for c in curated}
    curated_part = [c for c in combined if (c.get("person") or "").lower() in curated_names]
    hunter_part = [c for c in combined if (c.get("person") or "").lower() not in curated_names]
    hunter_part.sort(key=lambda x: x.get("relevance_score", 40))

    ordered = curated_part + hunter_part
    profiles: list[ReferralProfile] = []
    for c in ordered:
        if c.get("source") == "hunter" and not (c.get("current_role") or "").strip():
            continue
        profiles.append(profile_from_dict(job, c))
        if len(profiles) >= 3:
            break
    return profiles


async def run_referral_for_excel(
    excel: Path,
    *,
    verbose: bool = True,
    active_profiles: list[ResumeProfile] | None = None,
    hunter_client: HunterClient | None = None,
) -> dict[str, Any]:
    """Build referral_profiles.xlsx/md for jobs in ``excel``."""
    settings = get_settings()
    excel = Path(excel).expanduser().resolve()
    day = excel.parent

    profiles = active_profiles if active_profiles is not None else load_profiles()
    master_on, _ = profile_agent_flags()
    if not profiles:
        raise FileNotFoundError(
            "No active resume profiles. With PROFILE_BASED_AGENT=true, enable "
            "PROFILE_<ID>=true in .env (or set PROFILE_BASED_AGENT=false)."
        )

    jobs = load_jobs_from_excel(excel)
    before = len(jobs)
    jobs = [j for j in jobs if role_allowed_by_profiles(j.role_category, profiles)]
    if before and len(jobs) < before:
        print(
            f"Profile filter: {len(jobs)}/{before} jobs kept "
            f"(PROFILE_BASED_AGENT={str(master_on).lower()}, "
            f"profiles={[p.id for p in profiles]})"
        )

    by_company: dict[str, TargetJob] = {}
    for j in jobs:
        k = company_key(j.company)
        if k not in by_company or j.match_score > by_company[k].match_score:
            by_company[k] = j

    hunter = hunter_client or HunterClient()
    if hunter.enabled and settings.hunter_enabled:
        sync = await hunter.sync_usage_from_hunter()
        if sync:
            print(
                f"Hunter.io: ENABLED — plan used {sync['used']}/{sync['available']} "
                f"(~{sync['remaining']} left this month)"
            )
        else:
            print(f"Hunter.io: ENABLED — {hunter.budget_summary()}")
        print(f"  Local budget: {hunter.budget_summary()}")
        if verbose:
            print("  → max 1 Domain Search credit per company; skips when curated ≥3")
            if hunter.remaining <= 0:
                print(
                    "  ⚠ Hunter budget exhausted for this month/run — using curated/public only."
                )
    else:
        print("Hunter.io: DISABLED — add HUNTER_API_KEY to .env to enrich contacts")
        if verbose:
            print("  Get key: https://hunter.io/api-keys")

    print(f"Companies to research: {len(by_company)}\n")

    companies = sorted(
        by_company.items(),
        key=lambda kv: (
            0 if HunterClient.resolve_domain(kv[1].company) else 1,
            -kv[1].match_score,
        ),
    )

    results: list[CompanyResearchResult] = []
    for _k, job in companies:
        curated = CURATED.get(company_key(job.company), [])
        if not curated:
            key = company_key(job.company)
            for ck, cv in CURATED.items():
                if ck in key or key in ck:
                    curated = cv
                    break

        hunter_people: list[dict] = []
        if hunter.enabled and settings.hunter_enabled:
            try:
                hunter_people = await hunter.find_referral_candidates(
                    job.company,
                    job.role_category,
                    job.job_title,
                    max_people=5,
                    curated_count=len(curated),
                )
            except Exception as e:
                print(f"  Hunter error for {job.company}: {e}")

        company_profiles = merge_candidates(job, curated, hunter_people)
        note = ""
        if not company_profiles:
            note = (
                "No publicly verifiable current profiles found. "
                + (
                    "Hunter returned no relevant people."
                    if hunter.enabled
                    else "Set HUNTER_API_KEY to search company domains."
                )
            )
        elif len(company_profiles) < 3:
            note = (
                f"Only {len(company_profiles)} verifiable profile(s) found; "
                "did not pad with random employees."
            )

        results.append(
            CompanyResearchResult(
                company=job.company,
                role_category=job.role_category,
                job_title=job.job_title,
                profiles=company_profiles,
                notes=note,
                job_id=job.job_id,
                job_url=job.job_url,
            )
        )
        src = ", ".join(sorted({p.source for p in company_profiles})) or "none"
        print(f"  {job.company}: {len(company_profiles)} profiles ({src})")

    if hunter.enabled and settings.hunter_enabled and verbose:
        print(f"\nHunter credits after run: {hunter.budget_summary()}")

    xlsx_path = day / "referral_profiles.xlsx"
    md_path = day / "referral_profiles.md"
    export_referral_excel(results, xlsx_path)
    export_referral_markdown(results, md_path)

    found = sum(len(r.profiles) for r in results)
    print(f"\nSource Excel: {excel}")
    print(f"Companies: {len(results)}")
    print(f"Profiles found: {found}")
    print(f"Wrote: {xlsx_path}")
    print(f"Wrote: {md_path}")
    return {
        "excel": excel,
        "companies": len(results),
        "profiles": found,
        "xlsx": xlsx_path,
        "md": md_path,
    }

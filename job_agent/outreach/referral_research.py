"""Public-web referral profile research (no LinkedIn login / CDP scraping).

Builds referral messages and Excel/Markdown exports from curated + Hunter contacts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from job_agent.logging_config import get_logger

logger = get_logger(__name__)

MAX_NOTE_CHARS = 250
MAX_PROFILES_PER_COMPANY = 3


ENGINEER_HINTS = [
    "android", "mobile", "kotlin", "ios", "backend", "java", "spring",
    "software engineer", "engineer", "developer", "tech lead", "staff",
    "principal", "sde", "full stack", "fullstack",
]
MANAGER_HINTS = [
    "engineering manager", "eng manager", "director of engineering",
    "head of engineering", "technical lead", "team lead", "tech lead",
    "vp engineering", "cto",
]
RECRUITER_HINTS = [
    "recruiter", "talent acquisition", "talent partner", "talent",
    "hiring", "sourcer", "people partner",
]


@dataclass
class TargetJob:
    company: str
    role_category: str
    job_title: str
    job_url: str = ""
    location: str = ""
    match_score: float = 0.0
    job_id: str = ""


@dataclass
class ReferralProfile:
    company: str
    role_category: str
    person: str
    current_role: str
    linkedin_url: str
    why: str
    message: str
    characters: int
    priority: str = ""
    job_title: str = ""
    verified: bool = False
    email: str = ""
    source: str = "public_web"


@dataclass
class CompanyResearchResult:
    company: str
    role_category: str
    job_title: str
    profiles: List[ReferralProfile] = field(default_factory=list)
    notes: str = ""
    job_id: str = ""
    job_url: str = ""


def _role_key(role_category: str) -> str:
    r = (role_category or "").upper()
    if "ANDROID" in r or "MOBILE" in r:
        return "ANDROID"
    if "BACKEND" in r or "JAVA" in r:
        return "BACKEND"
    if "HYBRID" in r or "FULL" in r:
        return "HYBRID"
    return "DEFAULT"


def _priority_for_title(title: str) -> Tuple[int, str]:
    t = title.lower()
    if any(h in t for h in RECRUITER_HINTS):
        return 3, "Recruiter"
    if any(h in t for h in MANAGER_HINTS):
        return 2, "Hiring/Engineering Leadership"
    if any(h in t for h in ENGINEER_HINTS):
        return 1, "Potential Referrer"
    return 4, "Other"


def _trim_message(msg: str) -> str:
    msg = " ".join(msg.split())
    if len(msg) <= MAX_NOTE_CHARS:
        return msg
    cut = msg[: MAX_NOTE_CHARS - 1].rsplit(" ", 1)[0]
    return cut.rstrip(".,;") + "."


def build_referral_message(
    person_name: str,
    current_role: str,
    company: str,
    job_title: str,
    role_category: str,
    priority_label: str,
) -> str:
    first = person_name.split()[0] if person_name and person_name != "LinkedIn Profile" else "there"
    role_key = _role_key(role_category)
    job_short = job_title
    if len(job_short) > 40:
        job_short = job_short[:37] + "..."

    if role_key == "DEFAULT":
        return _trim_message(
            f"Hi {first}, I’m applying for {job_short} at {company}. "
            "Would you be open to referring me if my background fits the role? Thanks!"
        )
    company_l = company.lower()
    if role_key == "ANDROID":
        skill_bit = "Kotlin & Jetpack Compose"
        exp_bit = "Android developer with 2+ yrs"
    elif "gitlab" in company_l:
        # GitLab backend roles are typically Ruby/Go — don't claim Java/Spring
        skill_bit = "backend systems & APIs"
        exp_bit = "backend-focused engineer with 2+ yrs"
    elif role_key == "BACKEND":
        skill_bit = "Java & Spring Boot"
        exp_bit = "backend engineer with 2+ yrs"
    else:
        skill_bit = "Kotlin, Java & Spring Boot"
        exp_bit = "mobile/backend engineer with 2+ yrs"

    role_l = current_role.lower()
    variants = []

    if priority_label.startswith("Potential") or any(h in role_l for h in ENGINEER_HINTS):
        variants.append(
            f"Hi {first}, I’m an {exp_bit} in {skill_bit}. Applying for {job_short} at {company}. "
            f"Would you be open to referring me if my profile fits? Thanks!"
        )
        variants.append(
            f"Hi {first}, saw you’re on the eng team at {company}. I’m applying for {job_short} "
            f"({skill_bit}). Open to a referral if it seems like a fit? Thanks!"
        )
    elif priority_label.startswith("Hiring"):
        variants.append(
            f"Hi {first}, I’m an {exp_bit} focused on {skill_bit}. Interested in the {job_short} "
            f"role at {company}. Would you consider referring me? Thanks!"
        )
    else:
        variants.append(
            f"Hi {first}, I’m an {exp_bit} ({skill_bit}) applying for {job_short} at {company}. "
            f"Would you be open to referring me or pointing me to the right person? Thanks!"
        )

    # Pick variant by stable hash of person+company for diversity
    idx = abs(hash(f"{person_name}|{company}|{current_role}")) % len(variants)
    return _trim_message(variants[idx])


def build_why(current_role: str, company: str, job_title: str, priority_label: str) -> str:
    if priority_label.startswith("Potential"):
        return (
            f"{current_role}. Likely on a team relevant to the {job_title} opening "
            f"and a strong internal referral target."
        )
    if priority_label.startswith("Hiring"):
        return (
            f"{current_role}. Engineering leadership who may influence hiring for "
            f"roles like {job_title}."
        )
    if priority_label == "Recruiter":
        return (
            f"{current_role}. Involved in hiring and can route or support a referral "
            f"for {job_title}."
        )
    return f"Publicly listed professional related to {company}; may be relevant to {job_title}."


def load_jobs_from_excel(path) -> List[TargetJob]:
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h or "").strip() for h in rows[0]]
    jobs: List[TargetJob] = []
    for row in rows[1:]:
        d = {headers[i]: row[i] for i in range(len(headers))}
        company = str(d.get("Company") or "").strip()
        title = str(d.get("Job Title") or "").strip()
        if not company:
            continue
        score = d.get("Match Score") or 0
        try:
            score_f = float(score)
        except (TypeError, ValueError):
            score_f = 0.0
        apply = str(d.get("Direct Application Link") or "").strip()
        if apply.lower() == "apply here":
            apply = ""
        job_id = str(d.get("Job ID") or "").strip()
        jobs.append(
            TargetJob(
                company=company,
                role_category=str(d.get("Role Category") or "Android").strip(),
                job_title=title or "Software Engineer",
                job_url=apply,
                location=str(d.get("Location") or "").strip(),
                match_score=score_f,
                job_id=job_id,
            )
        )
    wb.close()
    return jobs


def export_referral_excel(results: List[CompanyResearchResult], path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Referral Profiles"
    cols = [
        ("Company", 28),
        ("Role Category", 14),
        ("Target Job Title", 32),
        ("Job ID", 22),
        ("Job URL", 40),
        ("Person", 24),
        ("Current Role", 36),
        ("Priority", 28),
        ("LinkedIn Profile", 48),
        ("Email", 32),
        ("Why This Person", 55),
        ("Personalized Referral Request", 60),
        ("Characters", 12),
        ("Source", 12),
    ]
    fill = PatternFill("solid", fgColor="1F4E79")
    font = Font(color="FFFFFF", bold=True)
    link_font = Font(color="0563C1", underline="single")

    for i, (h, w) in enumerate(cols, 1):
        cell = ws.cell(1, i, h)
        cell.fill = fill
        cell.font = font
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"

    row_i = 2
    for result in results:
        if not result.profiles:
            for slot in range(MAX_PROFILES_PER_COMPANY):
                ws.cell(row_i, 1, result.company)
                ws.cell(row_i, 2, result.role_category)
                ws.cell(row_i, 3, result.job_title)
                ws.cell(row_i, 4, result.job_id or "—")
                url_cell = ws.cell(row_i, 5, result.job_url or "—")
                if result.job_url.startswith("http"):
                    url_cell.hyperlink = result.job_url
                    url_cell.font = link_font
                ws.cell(row_i, 6, "No reliable profile found")
                ws.cell(row_i, 7, "—")
                ws.cell(row_i, 8, "—")
                ws.cell(row_i, 9, "—")
                ws.cell(row_i, 10, "—")
                note = result.notes if slot == 0 else "Could not verify an additional relevant public profile."
                ws.cell(row_i, 11, note or "No publicly verifiable profiles found.")
                ws.cell(row_i, 12, "—")
                ws.cell(row_i, 13, 0)
                ws.cell(row_i, 14, "—")
                row_i += 1
            continue

        for p in result.profiles:
            ws.cell(row_i, 1, p.company)
            ws.cell(row_i, 2, p.role_category)
            ws.cell(row_i, 3, p.job_title)
            ws.cell(row_i, 4, result.job_id or "—")
            url_cell = ws.cell(row_i, 5, result.job_url or "—")
            if result.job_url.startswith("http"):
                url_cell.hyperlink = result.job_url
                url_cell.font = link_font
            ws.cell(row_i, 6, p.person)
            ws.cell(row_i, 7, p.current_role)
            ws.cell(row_i, 8, p.priority)
            link_val = p.linkedin_url or "—"
            link_cell = ws.cell(row_i, 9, link_val)
            if p.linkedin_url.startswith("http"):
                link_cell.hyperlink = p.linkedin_url
                link_cell.font = link_font
            email_cell = ws.cell(row_i, 10, p.email or "—")
            if p.email and "@" in p.email:
                email_cell.hyperlink = f"mailto:{p.email}"
                email_cell.font = link_font
            ws.cell(row_i, 11, p.why)
            ws.cell(row_i, 12, p.message)
            ws.cell(row_i, 13, p.characters)
            ws.cell(row_i, 14, p.source)
            for c in range(1, 15):
                ws.cell(row_i, c).alignment = Alignment(wrap_text=True, vertical="top")
            row_i += 1

        missing = MAX_PROFILES_PER_COMPANY - len(result.profiles)
        for _ in range(missing):
            ws.cell(row_i, 1, result.company)
            ws.cell(row_i, 2, result.role_category)
            ws.cell(row_i, 3, result.job_title)
            ws.cell(row_i, 4, result.job_id or "—")
            ws.cell(row_i, 5, result.job_url or "—")
            ws.cell(row_i, 6, "No reliable profile found")
            ws.cell(row_i, 11, "Could not verify an additional relevant public profile.")
            ws.cell(row_i, 12, "—")
            ws.cell(row_i, 13, 0)
            ws.cell(row_i, 14, "—")
            row_i += 1

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def export_referral_markdown(results: List[CompanyResearchResult], path) -> None:
    lines = [
        "# Referral Profiles",
        "",
        "Public-web + optional Hunter.io research (no LinkedIn login scraping). "
        "Verify each profile before messaging. Messages are ≤250 characters.",
        "",
    ]
    found = sum(len(r.profiles) for r in results)
    lines.append(f"**Companies:** {len(results)}  ")
    lines.append(f"**Profiles found:** {found}  ")
    lines.append("")

    for result in results:
        lines.append(f"## {result.company}")
        lines.append(f"- **Role category:** {result.role_category}")
        lines.append(f"- **Target job:** {result.job_title}")
        if result.job_id:
            lines.append(f"- **Job ID:** `{result.job_id}`")
        if result.job_url:
            lines.append(f"- **Job URL:** {result.job_url}")
        if result.notes:
            lines.append(f"- **Note:** {result.notes}")
        lines.append("")
        if not result.profiles:
            lines.append("_No reliable profile found_")
            lines.append("")
            continue
        for i, p in enumerate(result.profiles, 1):
            lines.append(f"### {i}. {p.person}")
            lines.append(f"- **Current role:** {p.current_role}")
            lines.append(f"- **Priority:** {p.priority}")
            lines.append(f"- **Source:** {p.source}")
            if p.linkedin_url:
                lines.append(f"- **LinkedIn:** {p.linkedin_url}")
            if p.email:
                lines.append(f"- **Email:** {p.email}")
            lines.append(f"- **Why:** {p.why}")
            lines.append(f"- **Message ({p.characters} chars):**")
            lines.append(f"  > {p.message}")
            lines.append("")
        missing = MAX_PROFILES_PER_COMPANY - len(result.profiles)
        for _ in range(missing):
            lines.append("- _No reliable profile found_")
        lines.append("")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")

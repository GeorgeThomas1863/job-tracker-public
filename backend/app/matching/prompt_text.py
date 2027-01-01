from app.config import PROMPTS
from app.models.jobs import Job
from app.models.profile import Profile

MAX_DESCRIPTION_LENGTH = 30_000


def system_prompt(name: str, profile: Profile, **values: object) -> str:
    instructions = (PROMPTS / name).read_text(encoding="utf-8").format(**values)
    return f"{instructions}\n{_marked('profile', _profile_text(profile))}\n"


def job_text(job: Job, company_name: str) -> str:
    posting = _labelled_lines(
        {
            "Title": job.title,
            "Company": company_name,
            "Department": job.department,
            "Location": job.location,
            "Remote": {True: "yes", False: "no", None: None}[job.is_remote],
            "Salary": job.salary,
            "Description": (job.description or "")[:MAX_DESCRIPTION_LENGTH],
        }
    )
    return _marked("job_posting", posting)


def _marked(mark: str, text: str) -> str:
    # With no "<" left, the text cannot close its mark and speak outside it.
    return f"<{mark}>\n{text.replace('<', '‹')}\n</{mark}>"


def _profile_text(profile: Profile) -> str:
    return _labelled_lines(
        {
            "Target job titles": _joined(profile.target_titles),
            "Title keywords": _joined(profile.title_keywords),
            "Summary": profile.summary,
            "Skills": _joined(profile.skills),
            "Years of experience": profile.years_experience,
            "Seniority levels": _joined(profile.seniority_levels),
            "Wants": profile.wants,
            "Does not want": profile.avoids,
            "Home location": profile.home_location,
            "Country": "United States",
            "Distance": _distance_text(profile),
            "Work arrangement": "Remote only" if profile.remote_only else None,
            "Minimum yearly salary": _salary(profile.salary_min, profile.salary_currency),
            "Target yearly salary": _salary(profile.salary_target, profile.salary_currency),
            "Preferred industries": _joined(profile.preferred_industries),
            "Resume": profile.resume_text,
        }
    )


def _distance_text(profile: Profile) -> str | None:
    if not profile.zip_code or profile.remote_only:
        return None
    remote = "yes" if profile.include_remote else "no"
    return (
        f"within {profile.radius_miles} miles of zip code {profile.zip_code}; "
        f"include remote jobs: {remote}"
    )


def _labelled_lines(values: dict[str, object]) -> str:
    lines = []
    for label, value in values.items():
        if value is not None and value != "":
            lines.append(f"{label}: {value}")
    return "\n".join(lines)


def _joined(values: list[str] | None) -> str | None:
    return ", ".join(values) if values else None


def _salary(amount: int | None, currency: str) -> str | None:
    return None if amount is None else f"{amount} {currency}"

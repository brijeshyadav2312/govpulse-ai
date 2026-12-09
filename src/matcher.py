"""Two-stage eligibility filter and relevance scorer for personalized job matching."""

from __future__ import annotations

import json
from datetime import date

from src.db import parse_deadline
from src.models import UserProfile

CATEGORY_RELAXATION: dict[str, int] = {
    "General": 0,
    "OBC": 3,
    "SC": 5,
    "ST": 5,
    "PwBD": 10,
    "Ex-Serviceman": 5,
}

GRADUATE_OR_HIGHER: frozenset[str] = frozenset(
    {"BTech", "AnyGraduate", "MBA", "MTech", "MCA", "MSc", "LLB", "MBBS", "CA"}
)

STREAM_TO_DOMAIN_MAP: dict[str, set[str]] = {
    "IT_CS": {"IT/Software"},
    "ECE": {"IT/Software", "Electrical"},
    "Electrical": {"Electrical"},
    "Mechanical": {"Mechanical"},
    "Chemical": {"Chemical"},
    "Civil": {"Civil"},
    "HR": {"HR/Admin", "Management/Leadership"},
    "Finance": {"Banking/Finance", "Management/Leadership"},
    "All": set(),
}


def _degree_matches(user_degree: str, job_degrees: list[str], is_competitive: bool) -> bool:
    if not job_degrees or "All" in job_degrees:
        return True
    if user_degree in job_degrees:
        return True
    if "AnyGraduate" in job_degrees and user_degree in GRADUATE_OR_HIGHER:
        return True
    if user_degree == "MTech" and "BTech" in job_degrees:
        return True
    if user_degree == "12th" and "10th" in job_degrees:
        return True
    if is_competitive and user_degree in GRADUATE_OR_HIGHER and any(
        d in job_degrees for d in ("10th", "12th")
    ):
        return True
    return False


def _stream_matches(
    user_stream: str,
    job_branches: list[str],
    job_domains: list[str],
    is_competitive: bool,
) -> tuple[bool, bool]:
    """Return (is_eligible, is_exact_branch_match)."""
    specific_branches = [b for b in job_branches if b != "All"]
    if user_stream == "All":
        return True, False

    if specific_branches:
        if user_stream in specific_branches:
            return True, True
        if user_stream == "ECE" and any(
            b in specific_branches for b in ("Electrical", "IT_CS")
        ):
            return True, False
        return False, False

    # Fallback when job_branches is ["All"]: check domain tags for non-competitive roles
    if not is_competitive and job_domains:
        mapped_domains = STREAM_TO_DOMAIN_MAP.get(user_stream, set())
        specific_domains = {
            "IT/Software",
            "Electrical",
            "Mechanical",
            "Chemical",
            "Civil",
            "HR/Admin",
            "Banking/Finance",
        }
        job_specific_domains = set(job_domains) & specific_domains
        if job_specific_domains:
            if mapped_domains and (job_specific_domains & mapped_domains):
                return True, True
            return False, False

    return True, False


def _interest_matches(profile: UserProfile, job_row: dict, job_domains: list[str]) -> bool:
    if not profile.interests:
        return True
    interests = set(profile.interests)
    org_type = job_row.get("org_type", "")
    if org_type in interests:
        return True
    if "Semi-Gov" in interests and org_type in ("Semi-Gov", "Autonomous"):
        return True
    if "Police/Defence" in interests and "Police/Defence" in job_domains:
        return True
    if "Railway" in interests and "Railway" in job_domains:
        return True
    if profile.include_competitive_exams and bool(job_row.get("is_competitive_exam")):
        return True
    return False


def _blocking_reason(profile: UserProfile, row: dict) -> str:
    """Name the first rule that keeps this notice out of the user's shortlist."""
    is_comp = bool(row.get("is_competitive_exam"))
    if is_comp and not profile.include_competitive_exams:
        return "Competitive exam — not included in your alerts"
    if bool(row.get("requires_gate")) and not profile.has_gate_score:
        return "GATE score required"

    min_age = row.get("min_age") or 18
    if profile.age < min_age:
        return f"Minimum age {min_age}, you are {profile.age}"
    max_age = row.get("max_age_general")
    relaxation = CATEGORY_RELAXATION.get(profile.category, 0)
    if max_age is not None and profile.age > (max_age + relaxation):
        return f"Age limit {max_age + relaxation} for {profile.category}, you are {profile.age}"

    min_exp = float(row.get("min_experience_years") or 0.0)
    if profile.experience_years < min_exp:
        return f"Needs {min_exp:g} yrs experience, you have {profile.experience_years:g}"

    job_degrees = json.loads(row.get("eligible_degrees_json") or '["AnyGraduate"]')
    if not _degree_matches(profile.degree, job_degrees, is_comp):
        return "Asks for " + " / ".join(job_degrees)

    job_branches = json.loads(row.get("eligible_branches_json") or '["All"]')
    job_domains = json.loads(row.get("domains_json") or "[]")
    stream_ok, _ = _stream_matches(profile.stream, job_branches, job_domains, is_comp)
    if not stream_ok:
        specific = [b for b in job_branches if b != "All"]
        return "Branch limited to " + " / ".join(specific or job_domains or ["other disciplines"])

    if not _interest_matches(profile, row, job_domains):
        return f"Outside the sectors you follow ({row.get('org_type') or 'this sector'})"
    return "Does not meet the stated eligibility"


def match_jobs_for_profile(
    profile: UserProfile, jobs: list[dict], today: date | None = None
) -> list[dict]:
    """Filter and score active jobs for a specific user profile."""
    ref_date = today or date.today()
    relaxation = CATEGORY_RELAXATION.get(profile.category, 0)
    matched: list[dict] = []

    for row in jobs:
        is_comp = bool(row.get("is_competitive_exam"))
        if is_comp and not profile.include_competitive_exams:
            continue

        if bool(row.get("requires_gate")) and not profile.has_gate_score:
            continue

        min_age = row.get("min_age") or 18
        max_age = row.get("max_age_general")
        if profile.age < min_age:
            continue
        if max_age is not None and profile.age > (max_age + relaxation):
            continue

        min_exp = float(row.get("min_experience_years") or 0.0)
        if profile.experience_years < min_exp:
            continue

        job_degrees = json.loads(row.get("eligible_degrees_json") or '["AnyGraduate"]')
        if not _degree_matches(profile.degree, job_degrees, is_comp):
            continue

        job_branches = json.loads(row.get("eligible_branches_json") or '["All"]')
        job_domains = json.loads(row.get("domains_json") or "[]")
        stream_ok, exact_branch = _stream_matches(
            profile.stream, job_branches, job_domains, is_comp
        )
        if not stream_ok:
            continue

        if not _interest_matches(profile, row, job_domains):
            continue

        # Stage 2: Relevance scoring (0-100) + human-readable reasons
        score = 35
        reasons: list[str] = []

        if exact_branch:
            score += 35
            reasons.append(f"Matches {profile.stream} stream")
        elif "All" in job_branches:
            score += 15
            reasons.append(f"Open to {profile.degree}")

        if min_exp > 0 and profile.experience_years >= min_exp:
            score += 15
            reasons.append(f"Fits {profile.experience_years:g} yr exp")
        elif min_exp == 0:
            score += 10
            reasons.append("Open to freshers & experienced")

        if max_age is not None:
            eff_max = max_age + relaxation
            reasons.append(f"Age {profile.age} <= {eff_max}")
        else:
            reasons.append(f"Age {profile.age} eligible")

        if row.get("org_type") in profile.interests:
            score += 10
            reasons.append(row["org_type"])

        deadline = parse_deadline(row.get("last_date", ""))
        if deadline is not None and 0 <= (deadline - ref_date).days <= 7:
            score += 5
            reasons.append("Closing soon")

        enriched = dict(row)
        enriched["domains"] = job_domains
        enriched["eligible_degrees"] = job_degrees
        enriched["eligible_branches"] = job_branches
        enriched["match_score"] = min(100, score)
        enriched["match_reasons"] = reasons
        matched.append(enriched)

    matched.sort(key=lambda x: (-x["match_score"], x.get("last_date", "9999-99-99")))
    return matched


def explain_jobs_for_profile(
    profile: UserProfile, jobs: list[dict], today: date | None = None
) -> tuple[list[dict], list[dict]]:
    """Return (eligible, blocked) over every active notice, each with a verdict.

    Eligible rows keep the score and reasons from ``match_jobs_for_profile`` so the
    two paths can never disagree; blocked rows carry ``blocked_by`` instead, which
    lets the shortlist show why a notice is not yours rather than hiding it.
    """
    ref_date = today or date.today()
    eligible: list[dict] = []
    blocked: list[dict] = []

    for row in jobs:
        verdict = match_jobs_for_profile(profile, [row], today=ref_date)
        if verdict:
            job = verdict[0]
            job["eligible"] = True
            eligible.append(job)
            continue

        job = dict(row)
        job["eligible"] = False
        job["match_score"] = 0
        job["match_reasons"] = []
        job["blocked_by"] = _blocking_reason(profile, row)
        job["domains"] = json.loads(row.get("domains_json") or "[]")
        blocked.append(job)

    eligible.sort(key=lambda x: (-x["match_score"], x.get("last_date", "9999-99-99")))
    blocked.sort(key=lambda x: x.get("last_date", "9999-99-99"))
    return eligible, blocked

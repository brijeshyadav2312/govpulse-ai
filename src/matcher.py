"""Two-stage eligibility filter and relevance scorer for personalized job matching."""

from __future__ import annotations

import json
from datetime import date

from src.db import parse_deadline
from src.models import UserProfile
from src.verifier import sanitize_official_urls

from config.states import ALL_INDIA, normalize_state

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


def _as_int(value: object, default: int | None = None) -> int | None:
    """Coerce a possibly-corrupt DB value to int without ever raising."""
    try:
        if isinstance(value, bool):
            return default
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _as_float(value: object, default: float = 0.0) -> float:
    try:
        if isinstance(value, bool):
            return default
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _json_list(value: object, default: list[str]) -> list[str]:
    """Parse a JSON list column, falling back to ``default`` when corrupt."""
    if isinstance(value, list):
        return [str(v) for v in value] or list(default)
    try:
        loaded = json.loads(str(value)) if value is not None else default
    except (TypeError, ValueError):
        return list(default)
    if not isinstance(loaded, list) or not loaded:
        return list(default)
    return [str(v) for v in loaded]


def _degree_matches(
    user_degree: str,
    job_degrees: list[str],
    is_competitive: bool,
    has_diploma: bool = False,
) -> bool:
    if not job_degrees or "All" in job_degrees:
        return True
    if user_degree in job_degrees:
        return True
    if has_diploma and user_degree in ("BTech", "MTech") and "Diploma" in job_degrees:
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
    is_competitive: bool,
    user_degree: str = "",
) -> tuple[bool, bool]:
    """Return (is_eligible, is_exact_branch_match).

    ``["All"]`` means the notice is open to every branch. It must not be
    narrowed using the descriptive domain tags on the notice.
    """
    if not job_branches or "All" in job_branches:
        return True, False
    if user_stream == "All":
        # 10th, 12th, ITI, and Diploma candidates do not select an engineering
        # branch in onboarding; notices that explicitly list those degrees
        # remain open to them even when engineering/trade branches are also listed.
        if user_degree in ("10th", "12th", "ITI", "Diploma"):
            return True, False
        return False, False

    if user_stream in job_branches:
        return True, True
    if user_stream == "ECE" and any(
        branch in job_branches for branch in ("Electrical", "IT_CS")
    ):
        return True, False
    return False, False


def _preferred_states(profile: UserProfile) -> set[str]:
    states = {normalize_state(s) for s in (profile.preferred_states or [ALL_INDIA])}
    return states or {ALL_INDIA}


def _state_matches(profile: UserProfile, job_row: dict) -> bool:
    """True when the notice is national or one of the user's chosen states."""
    state = normalize_state(job_row.get("state"))
    if state in ("", ALL_INDIA):
        return True
    preferred = _preferred_states(profile)
    return ALL_INDIA in preferred or state in preferred


def _interest_matches(profile: UserProfile, job_row: dict) -> bool:
    if not _state_matches(profile, job_row):
        return False
    if not profile.interests:
        return True
    interests = set(profile.interests)
    org_type = job_row.get("org_type", "")
    state = normalize_state(job_row.get("state"))
    if org_type in interests:
        return True
    # Choosing a state is itself an interest in that state's government posts.
    if (
        org_type == "State Gov"
        and state not in ("", ALL_INDIA)
        and state in _preferred_states(profile)
    ):
        return True
    if "Semi-Gov" in interests and org_type in ("Semi-Gov", "Autonomous"):
        return True
    if profile.include_competitive_exams and bool(job_row.get("is_competitive_exam")):
        return True
    return False


def _blocking_reason(profile: UserProfile, row: dict) -> str:
    """Name the first rule that keeps this notice out of the user's shortlist."""
    is_comp = bool(row.get("is_competitive_exam"))
    if is_comp and not profile.include_competitive_exams:
        return "Competitive exam (excluded by settings)"
    if bool(row.get("requires_gate")) and not profile.has_gate_score:
        return "GATE score required"

    min_age = _as_int(row.get("min_age"), 18) or 18
    if profile.age < min_age:
        return f"Minimum age {min_age}, you are {profile.age}"
    max_age = _as_int(row.get("max_age_general"))
    relaxation = CATEGORY_RELAXATION.get(profile.category, 0)
    if max_age is not None and profile.age > (max_age + relaxation):
        return f"Age limit {max_age + relaxation} for {profile.category}, you are {profile.age}"

    min_exp = _as_float(row.get("min_experience_years"))
    if profile.experience_years < min_exp:
        return f"Needs {min_exp:g} yrs experience, you have {profile.experience_years:g}"

    job_degrees = _json_list(row.get("eligible_degrees_json"), ["AnyGraduate"])
    if not _degree_matches(profile.degree, job_degrees, is_comp, profile.has_diploma):
        return "Asks for " + " / ".join(job_degrees)

    job_branches = _json_list(row.get("eligible_branches_json"), ["All"])
    stream_ok, _ = _stream_matches(profile.stream, job_branches, is_comp, profile.degree)
    if not stream_ok:
        return "Branch limited to " + " / ".join(job_branches or ["other disciplines"])

    if not _state_matches(profile, row):
        return f"State not in your selected states ({normalize_state(row.get('state'))})"

    if not _interest_matches(profile, row):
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
        raw_off = row.get("official_url", "")
        raw_app = row.get("apply_url", "")
        off, app = sanitize_official_urls(raw_off, raw_app)
        if (raw_off or raw_app) and not off:
            continue

        deadline = parse_deadline(row.get("last_date", ""))
        if deadline is not None and deadline < ref_date:
            continue

        is_comp = bool(row.get("is_competitive_exam"))
        if is_comp and not profile.include_competitive_exams:
            continue

        if bool(row.get("requires_gate")) and not profile.has_gate_score:
            continue

        min_age = _as_int(row.get("min_age"), 18) or 18
        max_age = _as_int(row.get("max_age_general"))
        if profile.age < min_age:
            continue
        if max_age is not None and profile.age > (max_age + relaxation):
            continue

        min_exp = _as_float(row.get("min_experience_years"))
        if profile.experience_years < min_exp:
            continue

        job_degrees = _json_list(row.get("eligible_degrees_json"), ["AnyGraduate"])
        if not _degree_matches(profile.degree, job_degrees, is_comp, profile.has_diploma):
            continue

        job_branches = _json_list(row.get("eligible_branches_json"), ["All"])
        job_domains = _json_list(row.get("domains_json"), [])
        stream_ok, exact_branch = _stream_matches(profile.stream, job_branches, is_comp, profile.degree)
        if not stream_ok:
            continue

        if not _state_matches(profile, row):
            continue

        if not _interest_matches(profile, row):
            continue

        # Stage 2: Relevance scoring (0-100) + human-readable reasons
        score = 35
        reasons: list[str] = []
        unknowns: list[str] = []

        if exact_branch:
            score += 35
            reasons.append(f"Matches {profile.stream} stream")
        elif not job_branches or "All" in job_branches:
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
            unknowns.append("Verify max age on notice")

        if row.get("date_unknown"):
            unknowns.append("Verify deadline on notice")

        if row.get("org_type") in profile.interests:
            score += 10
            reasons.append(row["org_type"])

        job_state = normalize_state(row.get("state"))
        preferred = _preferred_states(profile)
        if job_state not in ("", ALL_INDIA) and job_state in preferred:
            score += 8
            reasons.append(job_state)

        deadline = parse_deadline(row.get("last_date", ""))
        if deadline is not None and 0 <= (deadline - ref_date).days <= 7:
            score += 5
            reasons.append("Closing soon")

        enriched = dict(row)
        enriched["official_url"] = off
        enriched["apply_url"] = app
        enriched["domains"] = job_domains
        enriched["eligible_degrees"] = job_degrees
        enriched["eligible_branches"] = job_branches
        enriched["match_score"] = min(100, score)
        enriched["match_reasons"] = reasons
        enriched["needs_review"] = bool(unknowns)
        enriched["unknowns"] = unknowns
        matched.append(enriched)

    matched.sort(key=lambda x: (-x["match_score"], str(x.get("last_date") or "9999-99-99")))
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
        raw_off = row.get("official_url", "")
        raw_app = row.get("apply_url", "")
        off, app = sanitize_official_urls(raw_off, raw_app)
        if (raw_off or raw_app) and not off:
            continue

        deadline = parse_deadline(row.get("last_date", ""))
        if deadline is not None and deadline < ref_date:
            continue
        verdict = match_jobs_for_profile(profile, [row], today=ref_date)
        if verdict:
            job = verdict[0]
            job["eligible"] = True
            eligible.append(job)
            continue

        job = dict(row)
        job["official_url"] = off
        job["apply_url"] = app
        job["eligible"] = False
        job["match_score"] = 0
        job["match_reasons"] = []
        job["needs_review"] = False
        job["unknowns"] = []
        job["blocked_by"] = _blocking_reason(profile, row)
        job["domains"] = _json_list(row.get("domains_json"), [])
        blocked.append(job)

    eligible.sort(key=lambda x: (-x["match_score"], str(x.get("last_date") or "9999-99-99")))
    blocked.sort(key=lambda x: str(x.get("last_date") or "9999-99-99"))
    return eligible, blocked

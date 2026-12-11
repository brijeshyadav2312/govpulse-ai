"""Combinatorial regression tests for the eligibility matcher.

The one-off audit swept thousands of profiles against the production database;
this test keeps a representative slice so every rule, filter and boundary stays
covered in CI without depending on local data or slowing the suite down.
"""

from __future__ import annotations

import itertools
import json
from datetime import date
from pathlib import Path

import pytest

from config.states import ALL_INDIA, STATE_OPTIONS, normalize_state
from src.db import JobRepository, parse_deadline
from src.matcher import CATEGORY_RELAXATION, explain_jobs_for_profile, match_jobs_for_profile
from src.models import JobOpening, UserProfile
from src.verifier import sanitize_official_urls

TODAY = date(2026, 12, 11)
SEED_PATH = Path(__file__).resolve().parent.parent / "data" / "seed_jobs.json"

DEGREES = [
    "10th", "12th", "ITI", "Diploma", "BTech", "AnyGraduate", "MBA",
    "MTech", "MCA", "MSc", "LLB", "MBBS", "CA",
]
STREAMS = [
    "All", "IT_CS", "ECE", "Electrical", "Mechanical", "Chemical",
    "Civil", "HR", "Finance", "Legal", "Medical", "Veterinary",
]
CATEGORIES = ["General", "OBC", "SC", "ST", "PwBD", "Ex-Serviceman"]
SECTORS = ["Central Gov", "State Gov", "PSU", "Semi-Gov", "Autonomous", "Bank/Regulator"]
EXPERIENCE = [0, 1, 3, 7, 12, 40]
GRADUATE_OR_HIGHER = {"BTech", "AnyGraduate", "MBA", "MTech", "MCA", "MSc", "LLB", "MBBS", "CA"}


@pytest.fixture(scope="module")
def jobs(tmp_path_factory) -> list[dict]:
    """Seed notices loaded from the committed seed file, with open deadlines."""
    repo = JobRepository(tmp_path_factory.mktemp("combos") / "jobs.db")
    rows = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    inserted = 0
    for row in rows:
        try:
            job = JobOpening(
                organization=row["organization"],
                org_type=row["org_type"],
                state=row.get("state", "All India"),
                post_title=row["post_title"],
                role_level=row["role_level"],
                domains=json.loads(row.get("domains_json") or "[]"),
                advt_number=row.get("advt_number", ""),
                total_vacancies=row.get("total_vacancies", "Not specified"),
                qualification=row["qualification"],
                age_limit=row.get("age_limit", "As per norms"),
                salary_or_pay_level=row.get("salary_or_pay_level", "As per norms"),
                last_date="2099-12-31",
                official_url=row["official_url"],
                apply_url=row.get("apply_url", ""),
                summary=row["summary"],
                min_age=row.get("min_age") or 18,
                max_age_general=row.get("max_age_general"),
                min_experience_years=float(row.get("min_experience_years") or 0.0),
                eligible_degrees=json.loads(row.get("eligible_degrees_json") or '["AnyGraduate"]'),
                eligible_branches=json.loads(row.get("eligible_branches_json") or '["All"]'),
                requires_gate=bool(row.get("requires_gate")),
                is_competitive_exam=bool(row.get("is_competitive_exam")),
            )
        except Exception:
            continue
        if repo.upsert_job(job, "seed", today=TODAY, trust_level="VERIFIED") == "inserted":
            inserted += 1
    active = repo.get_all_active_jobs(today=TODAY)
    assert inserted >= 10, "seed fixture should produce a meaningful job set"
    assert len(active) == inserted
    return active


def _profile(**overrides) -> UserProfile:
    base = dict(
        name="Combo", age=30, category="General", degree="AnyGraduate", stream="All",
        experience_years=12.0, has_gate_score=True, has_diploma=False,
        interests=list(SECTORS), preferred_states=[ALL_INDIA], include_competitive_exams=True,
    )
    base.update(overrides)
    return UserProfile(**base)


def _degree_ok(degree, job_degrees, is_comp, has_diploma) -> bool:
    if not job_degrees or "All" in job_degrees:
        return True
    if degree in job_degrees:
        return True
    if has_diploma and degree in ("BTech", "MTech") and "Diploma" in job_degrees:
        return True
    if "AnyGraduate" in job_degrees and degree in GRADUATE_OR_HIGHER:
        return True
    if degree == "MTech" and "BTech" in job_degrees:
        return True
    if degree == "12th" and "10th" in job_degrees:
        return True
    if is_comp and degree in GRADUATE_OR_HIGHER and any(d in job_degrees for d in ("10th", "12th")):
        return True
    return False


def _branch_ok(stream, job_branches, degree) -> bool:
    if not job_branches or "All" in job_branches:
        return True
    if stream == "All":
        return degree in ("10th", "12th", "ITI", "Diploma")
    if stream in job_branches:
        return True
    return stream == "ECE" and any(b in job_branches for b in ("Electrical", "IT_CS"))


def _preferred(profile: UserProfile) -> set[str]:
    states = {normalize_state(s) for s in (profile.preferred_states or [ALL_INDIA])}
    return states or {ALL_INDIA}


def _state_ok(profile: UserProfile, row: dict) -> bool:
    state = normalize_state(row.get("state"))
    if state in ("", ALL_INDIA):
        return True
    pref = _preferred(profile)
    return ALL_INDIA in pref or state in pref


def _interest_ok(profile: UserProfile, row: dict) -> bool:
    if not _state_ok(profile, row):
        return False
    if not profile.interests:
        return True
    interests = set(profile.interests)
    org_type = row.get("org_type", "")
    state = normalize_state(row.get("state"))
    if org_type in interests:
        return True
    if org_type == "State Gov" and state not in ("", ALL_INDIA) and state in _preferred(profile):
        return True
    if "Semi-Gov" in interests and org_type in ("Semi-Gov", "Autonomous"):
        return True
    return profile.include_competitive_exams and bool(row.get("is_competitive_exam"))


def _violations(profile: UserProfile, row: dict) -> list[str]:
    """Rule categories violated, in the same order the matcher checks them."""
    out: list[str] = []
    is_comp = bool(row.get("is_competitive_exam"))
    if is_comp and not profile.include_competitive_exams:
        out.append("competitive")
    if bool(row.get("requires_gate")) and not profile.has_gate_score:
        out.append("gate")
    if profile.age < (row.get("min_age") or 18):
        out.append("min_age")
    max_age = row.get("max_age_general")
    relax = CATEGORY_RELAXATION.get(profile.category, 0)
    if max_age is not None and profile.age > max_age + relax:
        out.append("max_age")
    if profile.experience_years < float(row.get("min_experience_years") or 0.0):
        out.append("experience")
    if not _degree_ok(
        profile.degree,
        json.loads(row.get("eligible_degrees_json") or '["AnyGraduate"]'),
        is_comp,
        profile.has_diploma,
    ):
        out.append("degree")
    if not _branch_ok(
        profile.stream,
        json.loads(row.get("eligible_branches_json") or '["All"]'),
        profile.degree,
    ):
        out.append("branch")
    if not _state_ok(profile, row):
        out.append("state")
    if not _interest_ok(profile, row):
        out.append("interest")
    return out


REASON_PREFIXES = [
    ("Competitive exam", "competitive"),
    ("GATE score required", "gate"),
    ("Minimum age", "min_age"),
    ("Age limit", "max_age"),
    ("Needs ", "experience"),
    ("Asks for ", "degree"),
    ("Branch limited", "branch"),
    ("State not in", "state"),
    ("Outside the sectors", "interest"),
]


def _reason_category(reason: str) -> str:
    for prefix, category in REASON_PREFIXES:
        if reason.startswith(prefix):
            return category
    return "fallback" if reason == "Does not meet the stated eligibility" else f"unknown:{reason}"


def _profiles() -> list[UserProfile]:
    profiles: list[UserProfile] = []

    # every age, one by one
    profiles += [_profile(age=age) for age in range(16, 66)]

    # category relaxation around upper-age bands
    for age in (26, 28, 30, 33, 35, 38, 40, 45, 55):
        profiles += [_profile(age=age, category=cat) for cat in CATEGORIES]

    # every degree x branch pair
    profiles += [_profile(degree=d, stream=s) for d in DEGREES for s in STREAMS]

    # experience, GATE/diploma/competitive toggles
    profiles += [_profile(experience_years=e) for e in EXPERIENCE]
    profiles += [
        _profile(has_gate_score=g, include_competitive_exams=c, has_diploma=dip)
        for g in (False, True) for c in (False, True) for dip in (False, True)
    ]

    # every sector subset and every state on its own
    for r in range(len(SECTORS) + 1):
        profiles += [_profile(interests=list(combo)) for combo in itertools.combinations(SECTORS, r)]
    profiles += [_profile(preferred_states=[state]) for state in STATE_OPTIONS]

    return profiles


def test_matcher_invariants_across_profile_grid(jobs: list[dict]) -> None:
    failures: list[str] = []

    for profile in _profiles():
        eligible, blocked = explain_jobs_for_profile(profile, jobs, today=TODAY)
        matched = match_jobs_for_profile(profile, jobs, today=TODAY)

        eligible_ids = {str(j["id"]) for j in eligible}
        blocked_ids = {str(j["id"]) for j in blocked}
        matched_ids = {str(j["id"]) for j in matched}
        label = profile.model_dump()

        if eligible_ids != matched_ids:
            failures.append(f"entry points disagree {label}")
        if eligible_ids & blocked_ids:
            failures.append(f"row in both lists {label}")

        considered = set()
        for row in jobs:
            off, _ = sanitize_official_urls(row.get("official_url", ""), row.get("apply_url", ""))
            deadline = parse_deadline(row.get("last_date", ""))
            if off and (deadline is None or deadline >= TODAY):
                considered.add(str(row["id"]))
        if eligible_ids | blocked_ids != considered:
            failures.append(f"rows not accounted for {label}")

        scores = [j.get("match_score", 0) for j in eligible]
        if scores != sorted(scores, reverse=True):
            failures.append(f"eligible not sorted {label}")

        for job in eligible:
            if job.get("eligible") is not True or job.get("blocked_by"):
                failures.append(f"bad eligible flags {label} {job['id']}")
            if not (isinstance(job.get("match_score"), int) and 35 <= job["match_score"] <= 100):
                failures.append(f"score out of range {label} {job['id']}")
            row = next(r for r in jobs if str(r["id"]) == str(job["id"]))
            if _violations(profile, row):
                failures.append(f"eligible but violates a rule {label} {job['id']}")

        for job in blocked:
            if job.get("eligible") is not False or job.get("match_score") != 0:
                failures.append(f"bad blocked flags {label} {job['id']}")
            reason = job.get("blocked_by") or ""
            if not reason:
                failures.append(f"blocked without reason {label} {job['id']}")
                continue
            row = next(r for r in jobs if str(r["id"]) == str(job["id"]))
            violated = _violations(profile, row)
            if not violated:
                failures.append(f"blocked but satisfies every rule {label} {job['id']}")
            elif _reason_category(reason) != violated[0]:
                failures.append(
                    f"reason is not the first violation {label} {job['id']}: {reason!r} vs {violated}"
                )
            if _reason_category(reason) == "fallback":
                failures.append(f"generic fallback reason {label} {job['id']}")

    assert not failures, "\n".join(failures[:20])

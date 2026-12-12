"""Unit and API tests for 2-stage eligibility matching and FastAPI endpoints."""

from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from app import app
from src.db import JobRepository
from src.matcher import explain_jobs_for_profile, match_jobs_for_profile
from src.models import JobOpening, UserProfile


def _seed_sample_jobs(repo: JobRepository) -> None:
    ref = date(2026, 12, 9)
    jobs = [
        JobOpening(
            organization="ONGC",
            org_type="PSU",
            post_title="IT Officer (Software Developer)",
            role_level="Officer",
            domains=["IT/Software"],
            advt_number="ONGC/IT/2026",
            total_vacancies="40",
            qualification="B.Tech in IT/CS with 2 years experience",
            age_limit="Max 30 years",
            min_age=21,
            max_age_general=30,
            min_experience_years=2.0,
            eligible_degrees=["BTech", "MTech", "MCA"],
            eligible_branches=["IT_CS"],
            requires_gate=False,
            is_competitive_exam=False,
            last_date="2026-12-31",
            official_url="https://ongcindia.com/it",
            summary="ONGC IT Officer recruitment.",
        ),
        JobOpening(
            organization="IOCL",
            org_type="PSU",
            post_title="Chemical Engineer Trainee",
            role_level="GET",
            domains=["Chemical"],
            advt_number="IOCL/CHEM/2026",
            total_vacancies="60",
            qualification="B.Tech Chemical",
            age_limit="Max 26 years",
            min_age=21,
            max_age_general=26,
            min_experience_years=0.0,
            eligible_degrees=["BTech"],
            eligible_branches=["Chemical"],
            requires_gate=False,
            is_competitive_exam=False,
            last_date="2026-12-31",
            official_url="https://iocl.com/chem",
            summary="IOCL Chemical Engineer opening.",
        ),
        JobOpening(
            organization="SSC",
            org_type="Central Gov",
            post_title="SSC CGL 2026",
            role_level="Officer",
            domains=["UPSC/SSC/PCS"],
            advt_number="SSC/CGL/2026",
            total_vacancies="8000",
            qualification="Any Graduate",
            age_limit="18-30 years",
            min_age=18,
            max_age_general=30,
            min_experience_years=0.0,
            eligible_degrees=["AnyGraduate"],
            eligible_branches=["All"],
            requires_gate=False,
            is_competitive_exam=True,
            last_date="2026-12-31",
            official_url="https://ssc.gov.in/cgl",
            summary="Combined Graduate Level Examination.",
        ),
    ]
    for j in jobs:
        repo.upsert_job(j, "test", today=ref, trust_level="VERIFIED")


def test_matcher_filters_by_stream_age_and_competitive_toggle(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "match.db")
    _seed_sample_jobs(repo)
    active = repo.get_all_active_jobs(today=date(2026, 12, 9))

    # B.Tech IT, 3 yrs exp, Age 28, competitive exams OFF
    it_profile = UserProfile(
        name="Brijesh",
        age=28,
        category="General",
        degree="BTech",
        stream="IT_CS",
        experience_years=3.0,
        has_gate_score=False,
        interests=["PSU", "Central Gov"],
        include_competitive_exams=False,
    )
    matched = match_jobs_for_profile(it_profile, active, today=date(2026, 12, 9))
    assert [m["organization"] for m in matched] == ["ONGC"]

    # Turn competitive exams ON -> should now include SSC CGL too
    it_profile_with_comp = it_profile.model_copy(update={"include_competitive_exams": True})
    matched_comp = match_jobs_for_profile(it_profile_with_comp, active, today=date(2026, 12, 9))
    assert [m["organization"] for m in matched_comp] == ["ONGC", "SSC"]

    # Chemical engineer age 28, OBC (+3 yrs relaxation -> effective max 29 >= 28)
    chem_obc = UserProfile(
        name="Asha",
        age=28,
        category="OBC",
        degree="BTech",
        stream="Chemical",
        experience_years=0.0,
        interests=["PSU"],
        include_competitive_exams=False,
    )
    matched_chem = match_jobs_for_profile(chem_obc, active, today=date(2026, 12, 9))
    assert [m["organization"] for m in matched_chem] == ["IOCL"]


def test_fastapi_profile_and_matched_endpoint(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "api.db"
    monkeypatch.setenv("JOBSEARCH_DB_PATH", str(db_file))
    repo = JobRepository(db_file)
    _seed_sample_jobs(repo)

    client = TestClient(app)
    res_home = client.get("/")
    assert res_home.status_code == 200
    assert "GovPulse AI" in res_home.text
    assert client.get("/favicon.ico").status_code == 200
    assert client.get("/govpulse-logo.png").status_code == 200
    assert client.get("/apple-touch-icon.png").status_code == 200

    res_prof = client.post(
        "/api/profile",
        json={
            "name": "Brijesh",
            "age": 28,
            "category": "General",
            "degree": "BTech",
            "stream": "IT_CS",
            "experience_years": 3,
            "has_gate_score": False,
            "interests": ["PSU", "Central Gov"],
            "include_competitive_exams": True,
        },
    )
    assert res_prof.status_code == 200
    pid = res_prof.json()["profile_id"]

    res_match = client.get(f"/api/jobs/matched?profile_id={pid}")
    assert res_match.status_code == 200
    data = res_match.json()
    assert data["matched_count"] == 2
    assert data["jobs"][0]["organization"] == "ONGC"
    # Every active notice is accounted for: eligible rows plus the blocked ones.
    assert data["blocked_count"] == len(data["blocked"])
    assert data["matched_count"] + data["blocked_count"] == data["total_active_in_db"]
    assert all(j["eligible"] is True for j in data["jobs"])
    assert all(j["eligible"] is False and j["blocked_by"] for j in data["blocked"])


def test_blocked_rows_name_the_blocking_rule() -> None:
    active = [
        {
            "id": "med-1",
            "organization": "ESIC",
            "org_type": "Central Gov",
            "post_title": "Insurance Medical Officer",
            "qualification": "MBBS",
            "min_age": 21,
            "max_age_general": 30,
            "min_experience_years": 0.0,
            "eligible_degrees_json": '["MBBS"]',
            "eligible_branches_json": '["All"]',
            "domains_json": '["Medical"]',
            "requires_gate": False,
            "is_competitive_exam": False,
            "last_date": "2026-12-31",
        },
        {
            "id": "gate-1",
            "organization": "BARC",
            "org_type": "Central Gov",
            "post_title": "Scientific Officer",
            "qualification": "B.Tech with GATE",
            "min_age": 18,
            "max_age_general": 26,
            "min_experience_years": 0.0,
            "eligible_degrees_json": '["BTech"]',
            "eligible_branches_json": '["IT_CS"]',
            "domains_json": '["Engineering"]',
            "requires_gate": True,
            "is_competitive_exam": False,
            "last_date": "2026-12-31",
        },
    ]
    profile = UserProfile(
        name="Brijesh",
        age=28,
        category="General",
        degree="BTech",
        stream="IT_CS",
        experience_years=3.0,
        interests=["Central Gov"],
        include_competitive_exams=False,
    )
    eligible, blocked = explain_jobs_for_profile(profile, active, today=date(2026, 12, 9))
    assert eligible == []
    reasons = {b["organization"]: b["blocked_by"] for b in blocked}
    assert "MBBS" in reasons["ESIC"]
    assert reasons["BARC"] == "GATE score required"


def test_matcher_skips_expired_rows() -> None:
    job = {
        "id": "old-1",
        "organization": "ONGC",
        "org_type": "PSU",
        "post_title": "Graduate Trainee",
        "qualification": "B.Tech",
        "min_age": 21,
        "max_age_general": 30,
        "min_experience_years": 0.0,
        "eligible_degrees_json": '["BTech"]',
        "eligible_branches_json": '["All"]',
        "domains_json": '["Mechanical"]',
        "requires_gate": False,
        "is_competitive_exam": False,
        "last_date": "2026-01-01",
    }
    profile = UserProfile(
        name="Asha",
        age=25,
        category="General",
        degree="BTech",
        stream="Mechanical",
        experience_years=1.0,
        interests=["PSU"],
        include_competitive_exams=False,
    )
    assert match_jobs_for_profile(profile, [job], today=date(2026, 12, 9)) == []
    eligible, blocked = explain_jobs_for_profile(profile, [job], today=date(2026, 12, 9))
    assert eligible == [] and blocked == []


def test_discover_requires_token_when_configured(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("JOBSEARCH_DB_PATH", str(tmp_path / "token.db"))
    monkeypatch.setenv("DISCOVER_TOKEN", "s3cret")
    client = TestClient(app)
    assert client.post("/api/discover").status_code == 401
    assert (
        client.post("/api/discover", headers={"Authorization": "Bearer wrong"}).status_code
        == 401
    )


def test_any_graduate_does_not_match_specialized_branch() -> None:
    job = {
        "id": "vet-1",
        "organization": "WBPSC",
        "org_type": "State Gov",
        "post_title": "Veterinary Officer",
        "qualification": "B.V.Sc & A.H.",
        "min_age": 21,
        "max_age_general": 41,
        "min_experience_years": 0.0,
        "eligible_degrees_json": '["AnyGraduate"]',
        "eligible_branches_json": '["Veterinary"]',
        "domains_json": '["Other"]',
        "requires_gate": False,
        "is_competitive_exam": False,
        "last_date": "2026-12-29",
    }
    prof = UserProfile(
        name="GeneralGrad",
        age=25,
        degree="AnyGraduate",
        stream="All",
        interests=["State Gov"],
    )
    eligible, blocked = explain_jobs_for_profile(prof, [job], today=date(2026, 12, 10))
    assert eligible == []
    assert len(blocked) == 1
    assert "branch" in blocked[0]["blocked_by"].lower()


def test_preferred_states_multiselect_and_all_india() -> None:
    jobs = [
        {
            "id": "up-1",
            "organization": "UPPRPB",
            "org_type": "State Gov",
            "state": "Uttar Pradesh",
            "post_title": "UP Police Constable",
            "qualification": "12th",
            "min_age": 18,
            "max_age_general": 25,
            "min_experience_years": 0.0,
            "eligible_degrees_json": '["12th"]',
            "eligible_branches_json": '["All"]',
            "domains_json": '["Police/Defence"]',
            "requires_gate": False,
            "is_competitive_exam": True,
            "last_date": "2026-12-31",
        },
        {
            "id": "wb-1",
            "organization": "CMOH Purulia",
            "org_type": "State Gov",
            "state": "West Bengal",
            "post_title": "Medical Officer",
            "qualification": "12th",
            "min_age": 18,
            "max_age_general": 30,
            "min_experience_years": 0.0,
            "eligible_degrees_json": '["12th"]',
            "eligible_branches_json": '["All"]',
            "domains_json": '["Other"]',
            "requires_gate": False,
            "is_competitive_exam": False,
            "last_date": "2026-12-31",
        },
        {
            "id": "psu-1",
            "organization": "IOCL",
            "org_type": "PSU",
            "state": "All India",
            "post_title": "Apprentice",
            "qualification": "12th",
            "min_age": 18,
            "max_age_general": 25,
            "min_experience_years": 0.0,
            "eligible_degrees_json": '["12th"]',
            "eligible_branches_json": '["All"]',
            "domains_json": '["Other"]',
            "requires_gate": False,
            "is_competitive_exam": False,
            "last_date": "2026-12-31",
        },
    ]
    prof = UserProfile(
        name="MultiState",
        age=21,
        degree="12th",
        stream="All",
        interests=["PSU", "State Gov"],
        preferred_states=["Uttar Pradesh", "Delhi"],
        include_competitive_exams=True,
    )
    eligible, blocked = explain_jobs_for_profile(prof, jobs, today=date(2026, 12, 11))
    assert {j["id"] for j in eligible} == {"up-1", "psu-1"}
    assert len(blocked) == 1
    assert blocked[0]["id"] == "wb-1"
    assert "West Bengal" in blocked[0]["blocked_by"]


def test_10th_12th_iti_match_multipost_and_trade_notices() -> None:
    job = {
        "id": "ccl-1",
        "organization": "Central Coalfields Limited (CCL)",
        "org_type": "PSU",
        "state": "All India",
        "post_title": "Fresher / Trade / Technician & Graduate Apprentice",
        "qualification": "10th / 12th / ITI / Diploma / Graduate",
        "min_age": 18,
        "max_age_general": 27,
        "min_experience_years": 0.0,
        "eligible_degrees_json": '["10th", "12th", "ITI", "Diploma", "BTech"]',
        "eligible_branches_json": '["Electrical", "Mechanical", "Civil"]',
        "domains_json": '["Electrical", "Mechanical"]',
        "requires_gate": False,
        "is_competitive_exam": False,
        "last_date": "2026-12-22",
    }
    for deg in ("10th", "12th", "ITI", "Diploma"):
        prof = UserProfile(
            name=f"Candidate {deg}",
            age=20,
            degree=deg,
            stream="All",
            interests=["PSU"],
        )
        eligible, blocked = explain_jobs_for_profile(prof, [job], today=date(2026, 12, 11))
        assert len(eligible) == 1, (deg, blocked)
        assert blocked == []


def test_btech_after_diploma_lateral_entry_support() -> None:
    diploma_only_job = {
        "id": "je-dip-1",
        "organization": "ALHW",
        "org_type": "Central Gov",
        "state": "All India",
        "post_title": "Junior Engineer (Mechanical)",
        "qualification": "Diploma in Mechanical Engineering",
        "min_age": 18,
        "max_age_general": 30,
        "min_experience_years": 0.0,
        "eligible_degrees_json": '["Diploma"]',
        "eligible_branches_json": '["Mechanical"]',
        "domains_json": '["Mechanical"]',
        "requires_gate": False,
        "is_competitive_exam": False,
        "last_date": "2026-12-31",
    }
    regular_btech = UserProfile(
        name="Regular BTech",
        age=24,
        degree="BTech",
        stream="Mechanical",
        has_diploma=False,
        interests=["Central Gov"],
    )
    lateral_btech = UserProfile(
        name="Diploma+BTech",
        age=24,
        degree="BTech",
        stream="Mechanical",
        has_diploma=True,
        interests=["Central Gov"],
    )
    el_reg, bl_reg = explain_jobs_for_profile(regular_btech, [diploma_only_job], today=date(2026, 12, 11))
    el_lat, bl_lat = explain_jobs_for_profile(lateral_btech, [diploma_only_job], today=date(2026, 12, 11))
    assert el_reg == [] and len(bl_reg) == 1
    assert len(el_lat) == 1 and bl_lat == []


def test_third_party_urls_are_rejected_and_drive_promoted(tmp_path) -> None:
    repo = JobRepository(str(tmp_path / "urls.db"))
    aggregator_only = JobOpening(
        organization="Test Org",
        org_type="Central Gov",
        post_title="Assistant",
        qualification="Any Graduate",
        last_date="2026-12-31",
        official_url="https://www.freejobalert.com/articles/test-123",
        apply_url="https://www.indgovtjobs.in/2026/12/test.html",
        min_age=18,
        max_age_general=30,
        min_experience_years=0.0,
        eligible_degrees=["AnyGraduate"],
        eligible_branches=["All"],
        requires_gate=False,
        is_competitive_exam=False,
    )
    assert repo.upsert_job(aggregator_only, source_track="rss", today=date(2026, 12, 11)) == "skipped_third_party"

    drive_plus_official = aggregator_only.model_copy(
        update={
            "organization": "WBPSC",
            "official_url": "https://drive.google.com/file/d/abc/view",
            "apply_url": "https://psc.wb.gov.in/index.jsp",
        }
    )
    assert repo.upsert_job(drive_plus_official, source_track="rss", today=date(2026, 12, 11)) == "inserted"
    active = repo.get_all_active_jobs()
    assert len(active) == 1
    assert active[0]["official_url"] == "https://psc.wb.gov.in/index.jsp"
    assert active[0]["apply_url"] == "https://psc.wb.gov.in/index.jsp"


def test_reconcile_degrees_and_state_scope() -> None:
    import json
    from src.models import reconcile_eligible_degrees, reconcile_job_state

    # PG / Master's / Professional-only notices must not accept AnyGraduate/BTech
    assert reconcile_eligible_degrees(
        "Master's Degree with NET/SET/PhD as per norms", ["AnyGraduate"]
    ) == ["MTech", "MSc", "MBA", "MCA"]
    assert reconcile_eligible_degrees(
        "Post Graduate Degree with NET/PhD in relevant discipline", ["AnyGraduate"]
    ) == ["MTech", "MSc", "MBA", "MCA"]
    assert reconcile_eligible_degrees(
        "Master\u2019s Degree (55%) + B.Ed.", ["AnyGraduate", "MCA", "MSc"]
    ) == ["MCA", "MSc"]
    assert reconcile_eligible_degrees(
        "CA/ICWA/MBA (Finance)", ["AnyGraduate", "MBA", "CA"]
    ) == ["MBA", "CA"]

    # Notices explicitly allowing Graduate / Degree + PG keep AnyGraduate
    assert reconcile_eligible_degrees(
        "Graduate / Post Graduate in relevant discipline", ["AnyGraduate", "MSc"]
    ) == ["AnyGraduate", "MSc"]
    assert reconcile_eligible_degrees(
        "Degree/PG in GIS / Remote Sensing", ["AnyGraduate", "MSc"]
    ) == ["AnyGraduate", "MSc"]

    # National Central Gov / PSU / Autonomous bodies stay All India; state bodies keep state
    assert reconcile_job_state("Central Gov", "Himachal Pradesh", "AIIMS Bilaspur") == "All India"
    assert reconcile_job_state("PSU", "Himachal Pradesh", "SJVN Limited") == "All India"
    assert reconcile_job_state(
        "PSU", "All India", "Madhya Pradesh Road Development Corporation"
    ) == "Madhya Pradesh"
    assert reconcile_job_state(
        "State Gov", "Uttar Pradesh", "Khwaja Moinuddin Chishti Language University"
    ) == "Uttar Pradesh"

    # End-to-end: BTech + Uttar Pradesh user is blocked from Master's-only post,
    # while Central Gov AIIMS Bilaspur stays eligible.
    prof = UserProfile(
        name="Brijesh",
        age=28,
        category="OBC",
        degree="BTech",
        stream="IT_CS",
        interests=["Central Gov", "State Gov", "PSU"],
        preferred_states=["Uttar Pradesh"],
    )
    masters_job = JobOpening(
        organization="Khwaja Moinuddin Chishti Language University, Lucknow",
        org_type="State Gov",
        state="Uttar Pradesh",
        post_title="Assistant Professor",
        qualification="Master's Degree with NET/SET/PhD as per norms",
        last_date="2027-01-01",
        official_url="https://kmclu.ac.in/notice",
        min_age=21,
        max_age_general=None,
        min_experience_years=0.0,
        eligible_degrees=["AnyGraduate"],
        eligible_branches=["All"],
        requires_gate=False,
        is_competitive_exam=False,
    )
    aiims_job = JobOpening(
        organization="AIIMS Bilaspur",
        org_type="Central Gov",
        state="Himachal Pradesh",
        post_title="IT Officer",
        qualification="B.E./B.Tech in Computer Science",
        last_date="2027-01-01",
        official_url="https://aiimsbilaspur.edu.in/notice",
        min_age=18,
        max_age_general=35,
        min_experience_years=0.0,
        eligible_degrees=["BTech"],
        eligible_branches=["IT_CS"],
        requires_gate=False,
        is_competitive_exam=False,
    )
    rows = [
        {
            **masters_job.model_dump(),
            "id": 1,
            "eligible_degrees_json": json.dumps(masters_job.eligible_degrees),
            "eligible_branches_json": json.dumps(masters_job.eligible_branches),
            "domains_json": json.dumps(masters_job.domains),
        },
        {
            **aiims_job.model_dump(),
            "id": 2,
            "eligible_degrees_json": json.dumps(aiims_job.eligible_degrees),
            "eligible_branches_json": json.dumps(aiims_job.eligible_branches),
            "domains_json": json.dumps(aiims_job.domains),
        },
    ]
    el, bl = explain_jobs_for_profile(prof, rows, today=date(2026, 12, 11))
    assert [j["id"] for j in el] == [2]
    assert [j["id"] for j in bl] == [1]
    assert "MTech" in bl[0]["blocked_by"]


def test_reconcile_job_state_canonicalises_unknown_values() -> None:
    from src.models import reconcile_job_state

    # A city or abbreviation in the state field is re-inferred instead of
    # being kept as a value no user preference can ever match.
    assert (
        reconcile_job_state("State Gov", "Bangalore", "Karnataka Public Service Commission")
        == "Karnataka"
    )
    assert (
        reconcile_job_state("State Gov", "Prayagraj", "Allahabad High Court")
        == "Uttar Pradesh"
    )
    assert reconcile_job_state("State Gov", "Atlantis", "Mystery Trust") == "All India"
    assert reconcile_job_state("State Gov", "Uttar Pradesh", "Anything") == "Uttar Pradesh"

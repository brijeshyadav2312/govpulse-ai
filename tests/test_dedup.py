"""Unit tests for SQLite deduplication, expiry filtering, and source trust rules."""

from datetime import date
from pathlib import Path

import src.verifier as verifier
from src.db import JobRepository, parse_deadline
from src.models import JobOpening
from src.rss_fetcher import extract_clean_article
from src.verifier import is_trusted_official_domain, is_valid_domain, resolve_logo_url


def _sample_job(**overrides) -> JobOpening:
    data = {
        "organization": "ONGC",
        "org_type": "PSU",
        "post_title": "Graduate Trainee (Electrical & Mechanical)",
        "role_level": "Officer / GET",
        "domains": ["Electrical", "Mechanical"],
        "advt_number": "ONGC/GT/2026/01",
        "total_vacancies": "250",
        "qualification": "B.E./B.Tech in Electrical or Mechanical",
        "age_limit": "21-30 years",
        "salary_or_pay_level": "Rs. 60,000 - 1,80,000 (E1)",
        "last_date": "2026-12-31",
        "is_corrigendum_or_extension": False,
        "official_url": "https://ongcindia.com/careers",
        "apply_url": "https://ongcindia.com/apply",
        "summary": "ONGC invites applications for Graduate Trainees across India.",
        "min_age": 21,
        "max_age_general": 30,
        "min_experience_years": 0.0,
        "eligible_degrees": ["BTech"],
        "eligible_branches": ["Electrical", "Mechanical"],
        "requires_gate": False,
        "is_competitive_exam": False,
    }
    data.update(overrides)
    return JobOpening(**data)


def test_exact_and_fuzzy_deduplication(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "test.db")
    ref_today = date(2026, 12, 9)

    first = _sample_job()
    assert repo.upsert_job(first, "engineering_tech", today=ref_today) == "inserted"

    # Exact duplicate (same org + post + advt_number)
    assert repo.upsert_job(first, "rss", today=ref_today) == "duplicate_exact"

    # Cross-portal fuzzy duplicate (missing advt_number, slightly varied title)
    fuzzy_dup = _sample_job(
        advt_number="",
        post_title="Graduate Trainee Electrical Mechanical Recruitment",
        last_date="31 Dec 2026",
    )
    assert repo.upsert_job(fuzzy_dup, "rss", today=ref_today) == "duplicate_fuzzy"

    # Distinct job should insert cleanly
    other = _sample_job(
        organization="SSC",
        org_type="Central Gov",
        post_title="Combined Graduate Level (SSC CGL) 2026",
        role_level="Officer / Inspector",
        domains=["UPSC/SSC/PCS"],
        advt_number="SSC-CGL-2026",
        eligible_degrees=["AnyGraduate"],
        eligible_branches=["All"],
        is_competitive_exam=True,
    )
    assert repo.upsert_job(other, "upsc_ssc_state_pcs", today=ref_today) == "inserted"
    assert len(repo.get_all_active_jobs(today=ref_today)) == 2


def test_multi_post_advertisement_inserts_each_post(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "multi.db")
    ref_today = date(2026, 12, 9)

    first = _sample_job(post_title="Manager (HR)", advt_number="04/2026")
    second = _sample_job(post_title="Deputy Manager (Finance)", advt_number="04/2026")
    assert repo.upsert_job(first, "psu", today=ref_today) == "inserted"
    assert repo.upsert_job(second, "psu", today=ref_today) == "inserted"
    assert len(repo.get_all_active_jobs(today=ref_today)) == 2


def test_distinct_exams_and_annual_cycles_are_not_merged(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "exams.db")
    ref_today = date(2026, 12, 9)

    def exam(title: str) -> JobOpening:
        return _sample_job(
            organization="Staff Selection Commission (SSC)",
            org_type="Central Gov",
            post_title=title,
            advt_number="",
            domains=["UPSC/SSC/PCS"],
            eligible_degrees=["AnyGraduate"],
            eligible_branches=["All"],
            is_competitive_exam=True,
        )

    assert repo.upsert_job(exam("SSC CGL 2026"), "exams", today=ref_today) == "inserted"
    assert repo.upsert_job(exam("SSC CHSL 2026"), "exams", today=ref_today) == "inserted"
    assert repo.upsert_job(exam("SSC CGL 2027"), "exams", today=ref_today) == "inserted"


def test_same_role_different_branch_is_not_merged(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "branches.db")
    ref_today = date(2026, 12, 9)

    def je(branch: str) -> JobOpening:
        return _sample_job(
            organization="Staff Selection Commission (SSC)",
            org_type="Central Gov",
            post_title=f"SSC Junior Engineer 2026 ({branch})",
            advt_number="",
            domains=["Civil"],
            eligible_branches=[branch],
        )

    assert repo.upsert_job(je("Civil"), "exams", today=ref_today) == "inserted"
    assert repo.upsert_job(je("Mechanical"), "exams", today=ref_today) == "inserted"
    assert len(repo.get_all_active_jobs(today=ref_today)) == 2


def test_expired_job_is_rejected(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "test.db")
    expired = _sample_job(last_date="2026-11-01")
    assert repo.upsert_job(expired, "engineering_tech", today=date(2026, 12, 9)) == "expired"
    assert repo.get_all_active_jobs(today=date(2026, 12, 9)) == []


def test_extension_updates_existing_job(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "test.db")
    ref_today = date(2026, 12, 9)

    job = _sample_job()
    assert repo.upsert_job(job, "engineering_tech", today=ref_today, trust_level="VERIFIED") == "inserted"

    extended = _sample_job(
        last_date="2027-01-15",
        is_corrigendum_or_extension=True,
        summary="Last date extended to 15 Jan 2027.",
    )
    assert repo.upsert_job(extended, "engineering_tech", today=ref_today) == "updated_extension"
    active = repo.get_all_active_jobs(today=ref_today)
    assert len(active) == 1
    assert active[0]["last_date"] == "2027-01-15"


def test_exact_duplicate_upgrades_trust_and_metadata(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "trust.db")
    ref_today = date(2026, 12, 9)

    unverified = _sample_job(salary_or_pay_level="As per norms")
    assert repo.upsert_job(unverified, "rss", today=ref_today, trust_level="UNVERIFIED") == "inserted"

    verified = _sample_job(salary_or_pay_level="Rs. 60,000 - 1,80,000 (E1)")
    assert (
        repo.upsert_job(
            verified,
            "rss",
            today=ref_today,
            trust_level="VERIFIED",
            verification_note="Official domain + HTTP 200",
        )
        == "duplicate_exact"
    )
    row = repo.get_all_active_jobs(today=ref_today)[0]
    assert row["trust_level"] == "VERIFIED"
    assert row["verification_note"] == "Official domain + HTTP 200"
    assert row["salary_or_pay_level"] == "Rs. 60,000 - 1,80,000 (E1)"


def test_unparseable_deadline_is_flagged_not_silently_trusted(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "dates.db")
    job = _sample_job(last_date="Rolling applications")
    assert repo.upsert_job(job, "rss", today=date(2026, 12, 9)) == "inserted"
    rows = repo.get_all_active_jobs(today=date(2026, 12, 9))
    assert len(rows) == 1
    assert rows[0]["date_unknown"] is True


def test_parse_deadline_common_formats() -> None:
    assert parse_deadline("2026-12-31") == date(2026, 12, 31)
    assert parse_deadline("31 Dec 2026") == date(2026, 12, 31)
    assert parse_deadline("31st December 2026") == date(2026, 12, 31)
    assert parse_deadline("31/12/2026") == date(2026, 12, 31)
    assert parse_deadline("31-12-26") == date(2026, 12, 31)
    assert parse_deadline("Last date: 2026-12-31 (23:59)") == date(2026, 12, 31)
    assert parse_deadline("Rolling applications") is None


def test_official_domain_trust_rules(tmp_path: Path) -> None:
    assert is_trusted_official_domain("https://upsc.gov.in/recruitment") is True
    assert is_trusted_official_domain("https://hrms.hurl.net.in/jobs") is True
    assert is_trusted_official_domain("https://iocl.com/admin/notice.pdf") is True
    assert is_trusted_official_domain("https://drive.google.com/file/d/123/view") is False
    assert is_trusted_official_domain("https://www.indgovtjobs.in/2026/12/test.html") is False
    assert is_valid_domain("ssc.gov.in") is True
    assert is_valid_domain("https://ssc.gov.in/jobs") is False
    assert is_valid_domain("127.0.0.1") is False
    # A host that starts with "w" must not be mangled by stripping "www.".
    assert is_trusted_official_domain("https://wbpsc.gov.in/notice.pdf") is True

    repo = JobRepository(tmp_path / "quarantine.db")
    repo.upsert_job(
        _sample_job(),
        "rss",
        today=date(2026, 12, 9),
        trust_level="UNVERIFIED",
    )
    row = repo.get_all_active_jobs(today=date(2026, 12, 9))[0]
    assert row["trust_level"] == "UNVERIFIED"


def test_antibot_and_ad_stripping() -> None:
    bot_html = "<html><body><h1>Just a moment...</h1><p>Verify you are human</p></body></html>"
    assert extract_clean_article(bot_html, "https://example.com/job") == ""

    article_html = """
    <html><body>
      <aside class="sidebar"><a href="https://ads.example.com/buy">Buy Course</a></aside>
      <div class="post-body">
        <p>ONGC invites applications for 100 IT Officer posts across India.
        Candidates with B.Tech in IT or Computer Science can apply online before 31 Dec 2026.</p>
        <a href="https://ongcindia.com/notice.pdf">Official Notice</a>
      </div>
      <div class="popup-modal">Subscribe Now!</div>
    </body></html>
    """
    cleaned = extract_clean_article(article_html, "https://www.indgovtjobs.in/2026/12/ongc.html")
    assert "ONGC invites applications" in cleaned
    assert "https://ongcindia.com/notice.pdf" in cleaned
    assert "Buy Course" not in cleaned
    assert "Subscribe Now" not in cleaned


def test_resolve_logo_url() -> None:
    assert (
        resolve_logo_url("https://drive.google.com/file/123", "https://ibpsreg.ibps.in/apply")
        == "https://www.google.com/s2/favicons?domain=ibpsreg.ibps.in&sz=128"
    )
    assert resolve_logo_url("https://www.indgovtjobs.in/2026/12/a.html") == ""


def test_discover_direct_logo_uses_first_working_provider(monkeypatch) -> None:
    calls: list[str] = []

    def fake_reachable(url: str, timeout: float) -> bool:
        calls.append(url)
        return "unavatar" in url

    monkeypatch.setattr(verifier, "_logo_reachable", fake_reachable)
    result = verifier.discover_direct_logo("example.gov.in")
    assert result == "https://unavatar.io/example.gov.in?fallback=false"
    assert len(calls) == 3


def test_discover_direct_logo_rejects_invalid_domain(monkeypatch) -> None:
    def fail(url: str, timeout: float) -> bool:  # pragma: no cover - must not run
        raise AssertionError("providers should not be called for an invalid domain")

    monkeypatch.setattr(verifier, "_logo_reachable", fail)
    assert verifier.discover_direct_logo("not a domain") == ""
    assert verifier.discover_direct_logo("") == ""


def test_logo_candidate_urls_only_for_valid_domains() -> None:
    urls = verifier.logo_candidate_urls("example.gov.in")
    assert len(urls) == 3
    assert all("example.gov.in" in url for url in urls)
    assert verifier.logo_candidate_urls("not a domain") == []
    assert verifier.logo_candidate_urls("") == []


def test_is_allowed_logo_provider_locks_down_hosts() -> None:
    assert verifier.is_allowed_logo_provider(
        "https://www.google.com/s2/favicons?domain=example.gov.in"
    )
    assert verifier.is_allowed_logo_provider("https://t2.gstatic.com/faviconV2")
    assert verifier.is_allowed_logo_provider("https://icon.horse/icon/example.gov.in")
    assert verifier.is_allowed_logo_provider("https://unavatar.io/example.gov.in")
    assert not verifier.is_allowed_logo_provider("http://icon.horse/icon/example.gov.in")
    assert not verifier.is_allowed_logo_provider("https://example.gov.in/favicon.ico")
    assert not verifier.is_allowed_logo_provider("https://icon.horse.evil.test/icon/x")
    assert not verifier.is_allowed_logo_provider("")

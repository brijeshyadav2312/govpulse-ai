"""Unit tests for SQLite deduplication, expiry filtering, and WhatsApp formatting."""

from datetime import date
from pathlib import Path

from src.db import JobRepository
from src.formatter import format_whatsapp_post
from src.models import JobOpening
from src.rss_fetcher import extract_clean_article
from src.verifier import is_trusted_official_domain, resolve_logo_url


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
    }
    data.update(overrides)
    return JobOpening(**data)


def test_exact_and_fuzzy_deduplication(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "test.db")
    ref_today = date(2026, 12, 9)

    first = _sample_job()
    assert repo.upsert_job(first, "engineering_tech", today=ref_today) == "inserted"

    # Exact duplicate (same org + advt_number)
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
    )
    assert repo.upsert_job(other, "upsc_ssc_state_pcs", today=ref_today) == "inserted"
    assert len(repo.get_pending_jobs(include_unverified=True)) == 2


def test_expired_job_is_rejected(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "test.db")
    expired = _sample_job(last_date="2026-11-01")
    assert repo.upsert_job(expired, "engineering_tech", today=date(2026, 12, 9)) == "expired"
    assert repo.get_pending_jobs() == []


def test_extension_updates_existing_job(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "test.db")
    ref_today = date(2026, 12, 9)

    job = _sample_job()
    assert repo.upsert_job(job, "engineering_tech", today=ref_today, trust_level="VERIFIED") == "inserted"
    pending = repo.get_pending_jobs()
    repo.mark_posted(pending[0]["id"])
    assert repo.get_pending_jobs() == []

    # Corrigendum extending last_date should re-queue the job
    extended = _sample_job(
        last_date="2027-01-15",
        is_corrigendum_or_extension=True,
        summary="Last date extended to 15 Jan 2027.",
    )
    assert repo.upsert_job(extended, "engineering_tech", today=ref_today) == "updated_extension"
    requeued = repo.get_pending_jobs()
    assert len(requeued) == 1
    assert requeued[0]["last_date"] == "2027-01-15"


def test_whatsapp_formatter_output(tmp_path: Path) -> None:
    repo = JobRepository(tmp_path / "test.db")
    repo.upsert_job(_sample_job(), "engineering_tech", today=date(2026, 12, 9), trust_level="VERIFIED")
    row = repo.get_pending_jobs()[0]
    msg = format_whatsapp_post(row)

    assert "*ONGC Recruitment — Graduate Trainee (Electrical & Mechanical)*" in msg
    assert "#PSU" in msg
    assert "#Electrical" in msg
    assert "#Mechanical" in msg
    assert "https://ongcindia.com/careers" in msg
    assert "https://ongcindia.com/apply" in msg
    assert "Verified Official Source" in msg


def test_official_domain_trust_rules(tmp_path: Path) -> None:
    assert is_trusted_official_domain("https://upsc.gov.in/recruitment") is True
    assert is_trusted_official_domain("https://hrms.hurl.net.in/jobs") is True
    assert is_trusted_official_domain("https://iocl.com/admin/notice.pdf") is True
    assert is_trusted_official_domain("https://drive.google.com/file/d/123/view") is False
    assert is_trusted_official_domain("https://www.indgovtjobs.in/2026/12/test.html") is False

    repo = JobRepository(tmp_path / "quarantine.db")
    repo.upsert_job(_sample_job(), "rss", today=date(2026, 12, 9), trust_level="UNVERIFIED")
    assert len(repo.get_pending_jobs()) == 1
    assert repo.get_pending_jobs(include_unverified=False) == []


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

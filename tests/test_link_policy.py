"""Link policy tests: users must only ever be sent to official destinations.

Third-party job portals, file-sharing hosts and free hosting domains must be
stripped even when they appear as the ``apply_url`` of an otherwise official
notice.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from src.matcher import explain_jobs_for_profile
from src.models import UserProfile
from src.verifier import is_third_party_url, sanitize_official_urls

SEED_PATH = Path(__file__).resolve().parent.parent / "data" / "seed_jobs.json"


def test_third_party_apply_portals_are_never_exposed() -> None:
    notice = "https://www.deendayalport.gov.in/uploads/notice.pdf"
    assert sanitize_official_urls(notice, "https://jobapply.in/IPA2026ALHW") == (notice, notice)
    assert sanitize_official_urls(
        "https://academic-recruitment.academicsjh.workers.dev/candidate/jan-2027"
    ) == ("", "")

    assert is_third_party_url("https://jobapply.in/IPA2026ALHW")
    assert is_third_party_url("https://foo.workers.dev/x")
    assert is_third_party_url("https://www.freejobalert.com/articles/x")
    assert is_third_party_url("https://drive.google.com/file/d/abc/view")


def test_organisation_domains_are_not_mistaken_for_third_parties() -> None:
    allowed = [
        "https://bank.sbi/careers/",
        "https://sbi.bank.in/web/careers",
        "https://hckrecruitment.keralacourts.in/hckrecruitment/",
        "https://ukssscrecruitment.in/",
        "https://edcilteacherrecruitment.com",
        "https://afcat.edcil.co.in/",
        "https://www.nlcindia.in/website/en/",
        "https://cihtsnt.samarth.edu.in/index.php/site/login",
        "https://careers.bhel.in/index.jsp",
        "https://hrms.hurl.net.in/jobs",
        "https://bankappsweb.bankofbaroda.bank.in/Prof_Recruit_Cont/",
    ]
    for url in allowed:
        assert not is_third_party_url(url), url


def test_trusted_notice_wins_over_untrusted_apply_portal() -> None:
    notice = "https://upsc.gov.in/notice.pdf"
    assert sanitize_official_urls(notice, "https://random-apply.example/form") == (
        notice,
        notice,
    )


def test_seed_notices_expose_only_official_links() -> None:
    rows = json.loads(SEED_PATH.read_text(encoding="utf-8"))

    for row in rows:
        off, app = sanitize_official_urls(row["official_url"], row.get("apply_url", ""))
        if not off:
            continue
        assert not is_third_party_url(off), row["organization"]
        assert not is_third_party_url(app), row["organization"]

    vmmc = next(r for r in rows if "Vardhman Mahavir" in r["organization"])
    assert sanitize_official_urls(vmmc["official_url"], vmmc.get("apply_url", "")) == ("", "")


def test_matcher_output_never_contains_third_party_urls() -> None:
    row = {
        "id": "link-1",
        "organization": "ALHW",
        "org_type": "PSU",
        "state": "All India",
        "post_title": "Junior Engineer",
        "qualification": "Diploma",
        "min_age": 18,
        "max_age_general": 40,
        "min_experience_years": 0.0,
        "eligible_degrees_json": '["Diploma"]',
        "eligible_branches_json": '["All"]',
        "domains_json": '["Mechanical"]',
        "requires_gate": False,
        "is_competitive_exam": False,
        "last_date": "2099-12-31",
        "official_url": "https://www.deendayalport.gov.in/uploads/notice.pdf",
        "apply_url": "https://jobapply.in/IPA2026ALHW",
    }
    profile = UserProfile(
        name="Link Policy",
        age=25,
        degree="Diploma",
        stream="All",
        interests=["PSU"],
        preferred_states=["All India"],
    )
    eligible, blocked = explain_jobs_for_profile(profile, [row], today=date(2026, 12, 11))
    assert len(eligible) + len(blocked) == 1
    for item in eligible + blocked:
        assert not is_third_party_url(item["official_url"])
        assert not is_third_party_url(item["apply_url"])
        assert item["apply_url"] == row["official_url"]

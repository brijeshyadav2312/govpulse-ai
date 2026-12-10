"""Universal annual Indian Government, PSU, and Competitive Exam calendar."""

from __future__ import annotations

from dataclasses import dataclass

from src.matcher import CATEGORY_RELAXATION, _degree_matches, _stream_matches
from src.models import UserProfile


@dataclass(frozen=True)
class UpcomingCycle:
    """Expected recurring recruitment cycle tagged for profile-based filtering."""

    cycle_id: str
    title: str
    organization: str
    org_type: str
    typical_window: str
    eligible_degrees: tuple[str, ...]
    eligible_branches: tuple[str, ...]
    min_age: int
    max_age_general: int | None
    requires_gate: bool
    is_competitive_exam: bool
    official_portal: str
    highlights: str


UPCOMING_CYCLES: tuple[UpcomingCycle, ...] = (
    UpcomingCycle(
        cycle_id="gate-psu-eng",
        title="GATE PSU Graduate Engineer Trainee (GET)",
        organization="ONGC, IOCL, NTPC, BHEL, GAIL, PGCIL",
        org_type="PSU",
        typical_window="Jan – Apr (Post-GATE)",
        eligible_degrees=("BTech", "MTech"),
        eligible_branches=("IT_CS", "ECE", "Electrical", "Mechanical", "Chemical", "Civil"),
        min_age=18,
        max_age_general=28,
        requires_gate=True,
        is_competitive_exam=False,
        official_portal="https://www.iocl.com/latest-job-opening",
        highlights="Maharatna/Navratna PSUs shortlist via GATE score + Group Discussion & Interview.",
    ),
    UpcomingCycle(
        cycle_id="barc-oces",
        title="BARC Scientific Officer (OCES / DGFS)",
        organization="Bhabha Atomic Research Centre (BARC)",
        org_type="Central Gov",
        typical_window="Dec – Jan",
        eligible_degrees=("BTech", "MSc"),
        eligible_branches=("IT_CS", "ECE", "Electrical", "Mechanical", "Chemical", "Civil"),
        min_age=18,
        max_age_general=26,
        requires_gate=False,
        is_competitive_exam=False,
        official_portal="https://www.barcocesexam.in/",
        highlights="Entry via BARC Online Screening Test or GATE score; Level-10 Pay Matrix after training.",
    ),
    UpcomingCycle(
        cycle_id="isro-icrb",
        title="ISRO Scientist / Engineer 'SC'",
        organization="Indian Space Research Organisation (ISRO)",
        org_type="Central Gov",
        typical_window="Apr – Jul / Rolling",
        eligible_degrees=("BTech", "MTech"),
        eligible_branches=("IT_CS", "ECE", "Electrical", "Mechanical", "Civil"),
        min_age=18,
        max_age_general=28,
        requires_gate=False,
        is_competitive_exam=False,
        official_portal="https://www.isro.gov.in/Careers.html",
        highlights="Direct written test + interview for B.E./B.Tech graduates (65%+ marks).",
    ),
    UpcomingCycle(
        cycle_id="nic-scientist-b",
        title="NIC Scientist-B & Scientific/Technical Assistant-A",
        organization="National Informatics Centre (NIC / NIELIT)",
        org_type="Central Gov",
        typical_window="Mar – Sep",
        eligible_degrees=("BTech", "MTech", "MCA", "MSc"),
        eligible_branches=("IT_CS", "ECE"),
        min_age=18,
        max_age_general=30,
        requires_gate=False,
        is_competitive_exam=False,
        official_portal="https://www.calicut.nielit.in/nic/",
        highlights="Group-A Gazetted IT/CS officer posts under MeitY.",
    ),
    UpcomingCycle(
        cycle_id="sebi-grade-a",
        title="SEBI Grade A (Assistant Manager — General / IT / Legal)",
        organization="Securities and Exchange Board of India (SEBI)",
        org_type="Bank/Regulator",
        typical_window="Feb – Jun",
        eligible_degrees=("BTech", "MBA", "MCA", "LLB", "CA", "AnyGraduate"),
        eligible_branches=("IT_CS", "Finance", "Legal", "All"),
        min_age=21,
        max_age_general=30,
        requires_gate=False,
        is_competitive_exam=True,
        official_portal="https://www.sebi.gov.in/sebiweb/other/career.jsp",
        highlights="Dedicated IT, Legal, Research, and General streams with ~Rs. 1.5L+/mo CTC.",
    ),
    UpcomingCycle(
        cycle_id="rbi-grade-b",
        title="RBI Grade B Officer",
        organization="Reserve Bank of India (RBI)",
        org_type="Bank/Regulator",
        typical_window="May – Jul",
        eligible_degrees=("AnyGraduate", "BTech", "MBA"),
        eligible_branches=("All",),
        min_age=21,
        max_age_general=30,
        requires_gate=False,
        is_competitive_exam=True,
        official_portal="https://opportunities.rbi.org.in/",
        highlights="Premier central banking cadre open to graduates (60%+ marks).",
    ),
    UpcomingCycle(
        cycle_id="ibps-so",
        title="IBPS Specialist Officer (IT, HR, Marketing, Law, AFO)",
        organization="Institute of Banking Personnel Selection (IBPS)",
        org_type="Bank/Regulator",
        typical_window="Jul – Aug",
        eligible_degrees=("BTech", "MCA", "MSc", "MBA", "LLB", "AnyGraduate"),
        eligible_branches=("IT_CS", "HR", "Finance", "Legal"),
        min_age=20,
        max_age_general=30,
        requires_gate=False,
        is_competitive_exam=True,
        official_portal="https://www.ibps.in/",
        highlights="Centralized Scale-I Specialist Officer drive across 11 public sector banks.",
    ),
    UpcomingCycle(
        cycle_id="ibps-po-clerk",
        title="IBPS PO / Clerk & SBI PO / Clerk",
        organization="IBPS & State Bank of India",
        org_type="Bank/Regulator",
        typical_window="Jul – Oct",
        eligible_degrees=("AnyGraduate",),
        eligible_branches=("All",),
        min_age=20,
        max_age_general=30,
        requires_gate=False,
        is_competitive_exam=True,
        official_portal="https://www.ibps.in/",
        highlights="High-volume annual banking recruitment open to any graduate.",
    ),
    UpcomingCycle(
        cycle_id="ssc-cgl",
        title="SSC Combined Graduate Level (CGL)",
        organization="Staff Selection Commission (SSC)",
        org_type="Central Gov",
        typical_window="Apr – Jul",
        eligible_degrees=("AnyGraduate",),
        eligible_branches=("All",),
        min_age=18,
        max_age_general=30,
        requires_gate=False,
        is_competitive_exam=True,
        official_portal="https://ssc.gov.in/",
        highlights="Central ministries, Income Tax, GST Inspector, ASO, and Auditor posts.",
    ),
    UpcomingCycle(
        cycle_id="ssc-je",
        title="SSC Junior Engineer (Civil, Mechanical, Electrical)",
        organization="Staff Selection Commission (SSC)",
        org_type="Central Gov",
        typical_window="Feb – Apr",
        eligible_degrees=("Diploma", "BTech"),
        eligible_branches=("Civil", "Mechanical", "Electrical"),
        min_age=18,
        max_age_general=32,
        requires_gate=False,
        is_competitive_exam=True,
        official_portal="https://ssc.gov.in/",
        highlights="Group-B Non-Gazetted Junior Engineer posts in CPWD, MES, BRO, and CWC.",
    ),
    UpcomingCycle(
        cycle_id="ssc-chsl",
        title="SSC Combined Higher Secondary Level (CHSL 10+2)",
        organization="Staff Selection Commission (SSC)",
        org_type="Central Gov",
        typical_window="Apr – May",
        eligible_degrees=("12th",),
        eligible_branches=("All",),
        min_age=18,
        max_age_general=27,
        requires_gate=False,
        is_competitive_exam=True,
        official_portal="https://ssc.gov.in/",
        highlights="LDC, JSA, and Data Entry Operator posts for 12th pass candidates.",
    ),
    UpcomingCycle(
        cycle_id="upsc-cse",
        title="UPSC Civil Services Examination (IAS / IPS / IFS)",
        organization="Union Public Service Commission (UPSC)",
        org_type="Central Gov",
        typical_window="Jan – Feb",
        eligible_degrees=("AnyGraduate",),
        eligible_branches=("All",),
        min_age=21,
        max_age_general=32,
        requires_gate=False,
        is_competitive_exam=True,
        official_portal="https://upsc.gov.in/",
        highlights="All-India Group-A Civil Services examination.",
    ),
    UpcomingCycle(
        cycle_id="rrb-ntpc-alp",
        title="RRB NTPC, JE & Technician Recruitment",
        organization="Railway Recruitment Boards (RRB)",
        org_type="Central Gov",
        typical_window="Rolling / Quarterly",
        eligible_degrees=("10th", "12th", "ITI", "Diploma", "AnyGraduate", "BTech"),
        eligible_branches=("All", "Mechanical", "Electrical", "Civil", "ECE"),
        min_age=18,
        max_age_general=33,
        requires_gate=False,
        is_competitive_exam=True,
        official_portal="https://www.rrbcdg.gov.in/",
        highlights="Major railway technical and non-technical recruitment drives.",
    ),
)


def get_upcoming_for_profile(profile: UserProfile) -> list[dict]:
    """Filter recurring annual recruitment cycles against the user's profile."""
    relaxation = CATEGORY_RELAXATION.get(profile.category, 0)
    matched: list[dict] = []

    for c in UPCOMING_CYCLES:
        if c.is_competitive_exam and not profile.include_competitive_exams:
            continue
        if c.requires_gate and not profile.has_gate_score:
            continue
        if profile.age < c.min_age:
            continue
        if c.max_age_general is not None and profile.age > (c.max_age_general + relaxation):
            continue
        if not _degree_matches(profile.degree, list(c.eligible_degrees), c.is_competitive_exam):
            continue
        stream_ok, _ = _stream_matches(
            profile.stream, list(c.eligible_branches), c.is_competitive_exam
        )
        if not stream_ok:
            continue

        matched.append(
            {
                "cycle_id": c.cycle_id,
                "title": c.title,
                "organization": c.organization,
                "org_type": c.org_type,
                "typical_window": c.typical_window,
                "eligible_degrees": list(c.eligible_degrees),
                "eligible_branches": list(c.eligible_branches),
                "max_age_effective": (c.max_age_general + relaxation)
                if c.max_age_general is not None
                else None,
                "requires_gate": c.requires_gate,
                "is_competitive_exam": c.is_competitive_exam,
                "official_portal": c.official_portal,
                "highlights": c.highlights,
            }
        )
    return matched

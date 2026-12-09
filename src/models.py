"""Pydantic data models for structured job extraction and persistence."""

from typing import Literal
from pydantic import BaseModel, Field


OrgType = Literal[
    "Central Gov",
    "State Gov",
    "PSU",
    "Semi-Gov",
    "Autonomous",
    "Bank/Regulator",
    "Other",
]

DomainField = Literal[
    "IT/Software",
    "Electrical",
    "Mechanical",
    "Chemical",
    "Civil",
    "HR/Admin",
    "Management/Leadership",
    "Banking/Finance",
    "UPSC/SSC/PCS",
    "Police/Defence",
    "Railway",
    "Other",
]


class JobOpening(BaseModel):
    """Structured representation of a single government/PSU job or exam notification."""

    organization: str = Field(
        description="Official hiring organization or commission (e.g., ONGC, SSC, IBPS, UPSC, NIC)."
    )
    org_type: OrgType = Field(
        description="Organization category: Central Gov, State Gov, PSU, Semi-Gov, Autonomous, Bank/Regulator."
    )
    post_title: str = Field(
        description="Exact post or exam title (e.g., 'Graduate Engineer Trainee (Electrical/Mechanical)', 'SSC CGL 2026', 'Senior Manager (HR)')."
    )
    role_level: str = Field(
        description="Role level such as Clerk, Constable, SI, Officer, Developer, JE/AE, Manager, Senior Manager, Lead, HR, Management Trainee."
    )
    domains: list[DomainField] = Field(
        description="Matching domain tags from the allowed list."
    )
    advt_number: str = Field(
        default="",
        description="Official advertisement or notification number if available (e.g., 'Advt. No. 04/2026'). Empty string if unknown.",
    )
    total_vacancies: str = Field(
        default="Not specified",
        description="Number of vacancies (e.g., '450', '12,000+', 'Various').",
    )
    qualification: str = Field(
        description="Concise eligibility/degree requirement (e.g., 'B.Tech/B.E. in Mechanical/Electrical', 'Any Graduate', 'MBA/PGDM in HR')."
    )
    age_limit: str = Field(
        default="As per norms",
        description="Age limit range (e.g., '21-30 years').",
    )
    salary_or_pay_level: str = Field(
        default="As per norms",
        description="Pay scale, CTC, or 7th CPC Pay Level (e.g., 'Rs. 60,000 - 1,80,000 (E2)', 'Pay Level 7').",
    )
    application_fee: str = Field(
        default="As per official notification",
        description="Application fee details by category (e.g., 'Gen/OBC: Rs. 500 | SC/ST/PwBD: Nil').",
    )
    selection_process: str = Field(
        default="As per official notification",
        description="Selection stages (e.g., 'Written Exam (CBT) + Interview + Document Verification').",
    )
    last_date: str = Field(
        description="Application deadline in YYYY-MM-DD format if known, otherwise exact date string (e.g., '2026-12-31' or '31 Dec 2026')."
    )
    is_corrigendum_or_extension: bool = Field(
        default=False,
        description="True ONLY if this notice extends a deadline or amends an existing advertisement.",
    )
    official_url: str = Field(
        description="Direct official notification or career portal URL found in search results."
    )
    apply_url: str = Field(
        default="",
        description="Direct application portal URL if different from official_url.",
    )
    summary: str = Field(
        description="1-2 sentence concise summary of the opportunity and key highlights."
    )
    min_age: int = Field(
        default=18,
        description="Minimum eligible age in years (integer, e.g., 18 or 21).",
    )
    max_age_general: int | None = Field(
        default=None,
        description="Maximum age for General/UR category in years (integer, e.g., 26, 30, 35), or null if not specified/varies widely.",
    )
    min_experience_years: float = Field(
        default=0.0,
        description="Minimum years of post-qualification experience required (0 for freshers).",
    )
    eligible_degrees: list[str] = Field(
        default_factory=lambda: ["AnyGraduate"],
        description="List from: '10th', '12th', 'ITI', 'Diploma', 'BTech', 'AnyGraduate', 'MBA', 'MTech', 'MCA', 'MSc', 'LLB', 'MBBS', 'CA'.",
    )
    eligible_branches: list[str] = Field(
        default_factory=lambda: ["All"],
        description="List from: 'IT_CS', 'ECE', 'Electrical', 'Mechanical', 'Chemical', 'Civil', 'HR', 'Finance', 'Legal', 'Medical', 'Veterinary', 'All'.",
    )
    requires_gate: bool = Field(
        default=False,
        description="True ONLY if a valid GATE score is mandatory to apply.",
    )
    is_competitive_exam: bool = Field(
        default=False,
        description="True for general competitive exams (UPSC, SSC CGL/CHSL/MTS, State PCS, IBPS/SBI PO & Clerk, Police SI/Constable, RRB NTPC/Group D).",
    )


class JobDiscoveryBatch(BaseModel):
    """Batch of verified active job openings returned by Gemini."""

    jobs: list[JobOpening] = Field(
        default_factory=list,
        description="List of active, currently open government/PSU job notifications.",
    )


class UserProfile(BaseModel):
    """Targeted job seeker profile collected via dynamic onboarding."""

    profile_id: str | None = None
    name: str = Field(min_length=1, max_length=80)
    age: int = Field(ge=16, le=65)
    category: Literal["General", "OBC", "SC", "ST", "PwBD", "Ex-Serviceman"] = "General"
    degree: str = Field(
        description="Highest degree: 10th, 12th, ITI, Diploma, BTech, AnyGraduate, MBA, MTech, MCA, MSc, LLB, MBBS, CA"
    )
    stream: str = Field(
        default="All",
        description="Branch/specialization: IT_CS, ECE, Electrical, Mechanical, Chemical, Civil, HR, Finance, Legal, Medical, All",
    )
    experience_years: float = Field(default=0.0, ge=0.0, le=40.0)
    has_gate_score: bool = False
    interests: list[str] = Field(
        default_factory=lambda: ["PSU", "Central Gov", "Bank/Regulator"]
    )
    include_competitive_exams: bool = True
    preferred_state: str = "All India"

"""Pydantic data models for structured job extraction and persistence."""

import re
from typing import Literal, get_args

from pydantic import BaseModel, Field, field_validator, model_validator

from config.states import ALL_INDIA, STATE_OPTIONS, infer_state, infer_state_body, normalize_state

VALID_DEGREES: frozenset[str] = frozenset(
    {
        "10th",
        "12th",
        "ITI",
        "Diploma",
        "BTech",
        "AnyGraduate",
        "MBA",
        "MTech",
        "MCA",
        "MSc",
        "LLB",
        "MBBS",
        "CA",
    }
)

VALID_STREAMS: frozenset[str] = frozenset(
    {
        "All",
        "IT_CS",
        "ECE",
        "Electrical",
        "Mechanical",
        "Chemical",
        "Civil",
        "HR",
        "Finance",
        "Legal",
        "Medical",
        "Veterinary",
    }
)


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
    "Medical",
    "Legal",
    "Veterinary",
    "Other",
]

_ORG_TYPE_ALIASES: dict[str, str] = {
    "central government": "Central Gov",
    "central govt": "Central Gov",
    "state government": "State Gov",
    "state govt": "State Gov",
    "semi government": "Semi-Gov",
    "semi govt": "Semi-Gov",
    "semi-government": "Semi-Gov",
    "psu": "PSU",
    "public sector": "PSU",
    "autonomous body": "Autonomous",
    "autonomous": "Autonomous",
    "bank": "Bank/Regulator",
    "banking": "Bank/Regulator",
    "regulator": "Bank/Regulator",
}

_DOMAIN_ALIASES: dict[str, str] = {
    "it": "IT/Software",
    "it software": "IT/Software",
    "it/software": "IT/Software",
    "software": "IT/Software",
    "software development": "IT/Software",
    "computer science": "IT/Software",
    "information technology": "IT/Software",
    "it cs": "IT/Software",
    "it/cs": "IT/Software",
    "ece": "Electrical",
    "electronics": "Electrical",
    "electrical engineering": "Electrical",
    "electrical": "Electrical",
    "mechanical engineering": "Mechanical",
    "mechanical": "Mechanical",
    "chemical engineering": "Chemical",
    "chemical": "Chemical",
    "civil engineering": "Civil",
    "civil": "Civil",
    "human resources": "HR/Admin",
    "human resource": "HR/Admin",
    "hr": "HR/Admin",
    "admin": "HR/Admin",
    "administration": "HR/Admin",
    "management": "Management/Leadership",
    "leadership": "Management/Leadership",
    "finance": "Banking/Finance",
    "banking": "Banking/Finance",
    "financial": "Banking/Finance",
    "upsc": "UPSC/SSC/PCS",
    "ssc": "UPSC/SSC/PCS",
    "pcs": "UPSC/SSC/PCS",
    "civil services": "UPSC/SSC/PCS",
    "police": "Police/Defence",
    "defence": "Police/Defence",
    "defense": "Police/Defence",
    "armed forces": "Police/Defence",
    "railway": "Railway",
    "railways": "Railway",
    "rrb": "Railway",
    "medical": "Medical",
    "healthcare": "Medical",
    "legal": "Legal",
    "law": "Legal",
    "veterinary": "Veterinary",
}


def _coerce_org_type(value: object) -> str:
    text = str(value or "").strip()
    if not text:
        return "Other"
    lowered = text.lower()
    for alias, target in _ORG_TYPE_ALIASES.items():
        if alias in lowered:
            return target
    for allowed in get_args(OrgType):
        if lowered == allowed.lower():
            return allowed
    return "Other"


def _coerce_domains(value: object) -> list[str]:
    if isinstance(value, str):
        parts: list[object] = [value]
    elif isinstance(value, (list, tuple, set)):
        parts = list(value)
    else:
        parts = []

    result: list[str] = []
    for part in parts:
        text = str(part or "").strip()
        if not text:
            continue
        lowered = text.lower()
        mapped = next(
            (target for alias, target in _DOMAIN_ALIASES.items() if lowered == alias),
            None,
        )
        if mapped is None:
            mapped = next(
                (target for alias, target in _DOMAIN_ALIASES.items() if alias in lowered),
                None,
            )
        if mapped is None:
            mapped = next(
                (allowed for allowed in get_args(DomainField) if lowered == allowed.lower()),
                None,
            )
        result.append(mapped or "Other")

    if not result:
        result = ["Other"]
    return list(dict.fromkeys(result))


class JobOpening(BaseModel):
    """Structured representation of a single government/PSU job or exam notification."""

    organization: str = Field(
        description="Official hiring organization or commission (e.g., ONGC, SSC, IBPS, UPSC, NIC)."
    )
    org_type: OrgType = Field(
        description="Organization category: Central Gov, State Gov, PSU, Semi-Gov, Autonomous, Bank/Regulator."
    )
    state: str = Field(
        default=ALL_INDIA,
        description=(
            "Indian state or union territory for a state-government notice; "
            "'All India' for central, PSU, bank and all-India recruitment."
        ),
    )
    post_title: str = Field(
        description="Exact post or exam title (e.g., 'Graduate Engineer Trainee (Electrical/Mechanical)', 'SSC CGL 2026', 'Senior Manager (HR)')."
    )
    role_level: str = Field(
        default="Not specified",
        description="Role level such as Clerk, Constable, SI, Officer, Developer, JE/AE, Manager, Senior Manager, Lead, HR, Management Trainee."
    )
    domains: list[DomainField] = Field(
        default_factory=lambda: ["Other"],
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
        default="",
        description="1-2 sentence concise summary of the opportunity and key highlights."
    )
    min_age: int = Field(
        description="Minimum eligible age in years (integer, e.g., 18 or 21)."
    )
    max_age_general: int | None = Field(
        default=None,
        description="Maximum age for General/UR category in years (integer, e.g., 26, 30, 35), or null if not specified/varies widely.",
    )
    min_experience_years: float = Field(
        description="Minimum years of post-qualification experience required (0 for freshers)."
    )
    eligible_degrees: list[str] = Field(
        description="List from: '10th', '12th', 'ITI', 'Diploma', 'BTech', 'AnyGraduate', 'MBA', 'MTech', 'MCA', 'MSc', 'LLB', 'MBBS', 'CA'."
    )
    eligible_branches: list[str] = Field(
        description="List from: 'IT_CS', 'ECE', 'Electrical', 'Mechanical', 'Chemical', 'Civil', 'HR', 'Finance', 'Legal', 'Medical', 'Veterinary', 'All'."
    )
    requires_gate: bool = Field(
        description="True ONLY if a valid GATE score is mandatory to apply."
    )
    is_competitive_exam: bool = Field(
        description="True for general competitive exams (UPSC, SSC CGL/CHSL/MTS, State PCS, IBPS/SBI PO & Clerk, Police SI/Constable, RRB NTPC/Group D)."
    )

    @field_validator("org_type", mode="before")
    @classmethod
    def _normalise_org_type(cls, value: object) -> str:
        return _coerce_org_type(value)

    @field_validator("state", mode="before")
    @classmethod
    def _normalise_state(cls, value: object) -> str:
        return normalize_state(value)

    @field_validator("domains", mode="before")
    @classmethod
    def _normalise_domains(cls, value: object) -> list[str]:
        return _coerce_domains(value)

    @field_validator("post_title", "organization", "qualification", "last_date", "official_url", "summary", mode="before")
    @classmethod
    def _strip_text(cls, value: object) -> str:
        return re.sub(r"\s+", " ", str(value or "")).strip()

    @model_validator(mode="after")
    def _reconcile_eligibility_fields(self) -> "JobOpening":
        self.eligible_degrees = reconcile_eligible_degrees(
            self.qualification, self.eligible_degrees
        )
        self.state = reconcile_job_state(
            self.org_type,
            self.state,
            self.organization,
            self.post_title,
            self.official_url,
        )
        return self


_PG_STRIP_RE = re.compile(
    r"\b(?:post[\s-]*graduat(?:e|ion)(?:\s+degree)?|master(?:['’]s|s)?\s+degree|pg\s+degree|law\s+degree|medical\s+degree)\b",
    re.IGNORECASE,
)
_BACHELOR_OR_LOWER_RE = re.compile(
    r"\b(?:any\s+graduate|graduat(?:e|ion)|bachelor(?:['’]s|s)?|degree|b\.?tech|b\.?e\.?|b\.?sc|b\.?com|b\.?a\.?|diploma|iti|10th|12th|matric|intermediate)\b",
    re.IGNORECASE,
)
_PG_SIGNAL_RE = re.compile(
    r"\b(?:master(?:['’]s|s)?|post[\s-]*graduat(?:e|ion)|pg|ph\.?d|m\.?tech|mtech|m\.?e\.?|m\.?sc|msc|mba|pgdm|mca|ll\.?b|llb|mbbs|md|ms|ca|icwa|cma)\b",
    re.IGNORECASE,
)


def reconcile_eligible_degrees(
    qualification: str, eligible_degrees: list[str]
) -> list[str]:
    """Strip false 'AnyGraduate'/'BTech' tags when qualification requires PG/professional."""
    degrees = [str(d) for d in (eligible_degrees or []) if str(d)]
    q = str(qualification or "").strip()
    if not q:
        return degrees or ["AnyGraduate"]

    stripped = _PG_STRIP_RE.sub(" ", q)
    accepts_bachelor = bool(_BACHELOR_OR_LOWER_RE.search(stripped))
    has_pg_signal = bool(_PG_SIGNAL_RE.search(q))
    if not (has_pg_signal and not accepts_bachelor):
        return degrees or ["AnyGraduate"]

    filtered = [d for d in degrees if d not in ("AnyGraduate", "BTech")]
    if filtered:
        return filtered

    inferred: list[str] = []
    if re.search(r"\b(?:m\.?tech|mtech|m\.?e\.?)\b", q, re.IGNORECASE):
        inferred.append("MTech")
    if re.search(r"\b(?:m\.?sc|msc)\b", q, re.IGNORECASE):
        inferred.append("MSc")
    if re.search(r"\b(?:mba|pgdm)\b", q, re.IGNORECASE):
        inferred.append("MBA")
    if re.search(r"\bmca\b", q, re.IGNORECASE):
        inferred.append("MCA")
    if re.search(r"\b(?:mbbs|md|ms)\b", q, re.IGNORECASE):
        inferred.append("MBBS")
    if re.search(r"\b(?:ll\.?b|llb)\b", q, re.IGNORECASE):
        inferred.append("LLB")
    if re.search(r"\b(?:ca|icwa|cma)\b", q, re.IGNORECASE):
        inferred.append("CA")
    return inferred or ["MTech", "MSc", "MBA", "MCA"]


_CANONICAL_STATES: frozenset[str] = frozenset(
    normalize_state(name) for name in STATE_OPTIONS
) | {ALL_INDIA}


def reconcile_job_state(
    org_type: str,
    state: str,
    organization: str = "",
    post_title: str = "",
    official_url: str = "",
) -> str:
    """Keep state scopes for State Gov and state-owned bodies; national bodies stay All India."""
    norm = normalize_state(state)
    if org_type == "State Gov":
        # A city or shorthand ("Bangalore", "UP") would never match a user's
        # canonical preferred state, hiding the notice. Re-infer those.
        if norm in _CANONICAL_STATES and norm != ALL_INDIA:
            return norm
        # The state field itself may hold a city ("Prayagraj") or abbreviation.
        from_state_field = infer_state(norm, "", "", org_type)
        if from_state_field != ALL_INDIA:
            return from_state_field
        return infer_state(organization, post_title, official_url, org_type)
    body_state = infer_state_body(organization, post_title, official_url)
    if body_state != ALL_INDIA:
        return body_state
    return ALL_INDIA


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
    has_diploma: bool = False
    interests: list[str] = Field(
        default_factory=lambda: ["PSU", "Central Gov", "Bank/Regulator"]
    )
    preferred_states: list[str] = Field(
        default_factory=lambda: [ALL_INDIA],
        description=(
            "States/UTs the user will work in for state-government posts. "
            "['All India'] means every state is acceptable."
        ),
    )
    include_competitive_exams: bool = True

    @field_validator("stream", mode="before")
    @classmethod
    def _normalise_stream(cls, value: object) -> str:
        # Older profiles stored values such as "None" or "Arts_Commerce".
        # Treat anything outside the taxonomy as "All branches" so a legacy
        # row can still be loaded and edited instead of failing validation.
        text = str(value or "").strip()
        return text if text in VALID_STREAMS else "All"

    @field_validator("preferred_states", mode="before")
    @classmethod
    def _normalise_preferred_states(cls, value: object) -> list[str]:
        if value is None:
            return [ALL_INDIA]
        if isinstance(value, str):
            parts: list[object] = [value]
        elif isinstance(value, (list, tuple, set)):
            parts = list(value)
        else:
            return [ALL_INDIA]
        known = set(STATE_OPTIONS)
        seen: set[str] = set()
        states: list[str] = []
        for part in parts:
            state = normalize_state(part)
            # Drop unknown/legacy values (e.g. "ALL_INDIA") instead of passing
            # them through, which used to hide every state-specific notice.
            if state in known and state not in seen:
                seen.add(state)
                states.append(state)
        return states or [ALL_INDIA]

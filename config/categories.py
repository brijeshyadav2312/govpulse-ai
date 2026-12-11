"""Search tracks, RSS feeds, and domain taxonomies for Indian government & PSU jobs."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SearchTrack:
    """A focused discovery query track covering a slice of the gov/PSU job market."""

    track_id: str
    label: str
    query_prompt: str


# Verified live RSS feeds covering Central Gov, State Gov, PSUs, Banks, and Exams
DEFAULT_RSS_FEEDS: list[dict[str, str]] = [
    {
        "name": "IndGovtJobs",
        "url": "https://www.indgovtjobs.in/feeds/posts/default?alt=rss",
    },
    {
        "name": "SarkariResult",
        "url": "https://www.sarkariresult.com/feed/",
    },
    {
        "name": "SarkariNaukriBlog",
        "url": "https://www.sarkarinaukriblog.com/feeds/posts/default?alt=rss",
    },
    {
        "name": "FreeJobAlert",
        "url": "https://www.freejobalert.com/feed/",
    },
    {
        "name": "20Govt",
        "url": "https://www.20govt.com/feed/",
    },
    # Topic-specific label feeds keep high-value categories (police/defence,
    # state jobs) visible even after they roll off the site-wide front page.
    {
        "name": "IndGovtJobs Police",
        "url": "https://www.indgovtjobs.in/feeds/posts/default/-/Police%20Jobs?alt=rss",
    },
]

# One feed per state/UT that IndGovtJobs publishes. Each run samples a handful
# of items per state; the shared queue then fills gaps the national feed misses.
_STATE_FEED_NAMES: tuple[str, ...] = (
    "Andhra Pradesh",
    "Assam",
    "Bihar",
    "Chhattisgarh",
    "Goa",
    "Gujarat",
    "Haryana",
    "Himachal Pradesh",
    "Jharkhand",
    "Karnataka",
    "Kerala",
    "Madhya Pradesh",
    "Maharashtra",
    "Manipur",
    "Meghalaya",
    "Mizoram",
    "Odisha",
    "Punjab",
    "Rajasthan",
    "Sikkim",
    "Tamil Nadu",
    "Telangana",
    "Tripura",
    "Uttar Pradesh",
    "Uttarakhand",
    "West Bengal",
    "Chandigarh",
    "Delhi",
    "Jammu and Kashmir",
    "Ladakh",
    "Puducherry",
)

DEFAULT_RSS_FEEDS.extend(
    {
        "name": f"IndGovtJobs {state}",
        "url": "https://www.indgovtjobs.in/feeds/posts/default/-/"
        + state.replace(" ", "%20")
        + "%20Jobs?alt=rss",
        "max_items": "6",
    }
    for state in _STATE_FEED_NAMES
)


# Comprehensive discovery tracks covering all user-requested fields, roles, orgs, and exams
SEARCH_TRACKS: list[SearchTrack] = [
    SearchTrack(
        track_id="engineering_tech",
        label="Engineering & IT (IT, Electrical, Mechanical, Chemical, Civil)",
        query_prompt=(
            "Latest official government, PSU, and semi-government job notifications in India "
            "for Engineering and Technical roles: IT, Software Developer, Computer Science, "
            "Electrical, Mechanical, Chemical, and Civil Engineering (including GATE PSU, "
            "ONGC, NTPC, BHEL, IOCL, GAIL, SAIL, PGCIL, HAL, BEL, ISRO, DRDO, BARC, NIC, "
            "NIELIT, C-DAC, SSC JE, RRB JE, State AE/JE)."
        ),
    ),
    SearchTrack(
        track_id="corporate_psu_management",
        label="Corporate, HR, Manager, Senior Manager, Lead & Developer (Gov/PSU/Semi-Gov)",
        query_prompt=(
            "Latest official recruitment notifications in Indian PSUs, Semi-Government, "
            "Autonomous Bodies, Regulators (RBI, SEBI, NABARD, SIDBI), Digital India / NeGD, "
            "and IIT/NIT/Central Universities for: HR, Management Trainee, Manager, "
            "Senior Manager, Team Lead, Tech Lead, Software Developer, Data Analyst, Finance, "
            "and Legal roles."
        ),
    ),
    SearchTrack(
        track_id="banking_insurance",
        label="Banking, Finance & Insurance (PO, Clerk, SO, Assistant)",
        query_prompt=(
            "Latest official Indian Banking and Insurance recruitment notifications: "
            "IBPS PO, IBPS Clerk, IBPS SO, IBPS RRB, SBI PO, SBI Clerk, SBI SO, "
            "RBI Grade B, RBI Assistant, NABARD, SEBI, LIC AAO/ADO, NIACL, Cooperative Banks."
        ),
    ),
    SearchTrack(
        track_id="upsc_ssc_state_pcs",
        label="UPSC, SSC & State PCS Competitive Exams",
        query_prompt=(
            "Latest official Indian competitive exam and civil services notifications: "
            "UPSC CSE, IES, CDS, NDA, CAPF, SSC CGL, SSC CHSL, SSC MTS, SSC CPO, "
            "SSC Selection Post, and State Public Service Commissions (UPPSC, BPSC, MPPSC, "
            "MPSC, RPSC, TNPSC, WBPSC, KPSC, GPSC, OPSC)."
        ),
    ),
    SearchTrack(
        track_id="police_defence_railway",
        label="Police, Defence, Railway & General Gov",
        query_prompt=(
            "Latest official Indian Police, Paramilitary, Defence, and Railway job notifications: "
            "Sub-Inspector (SI), Constable, SSC GD, Delhi Police, State Police SI/Constable, "
            "RRB NTPC, RRB Group D, RRB ALP, Indian Army/Navy/Airforce Agniveer, "
            "and Central/State Government clerk/assistant openings."
        ),
    ),
]

"""Indian state/UT taxonomy plus conservative inference for state notices.

``state`` is only meaningful for state-government jobs. Central government,
PSU, bank and all-India notices stay ``All India`` so a state preference can
never hide them.
"""

from __future__ import annotations

import re

ALL_INDIA = "All India"

STATES: tuple[str, ...] = (
    "Andhra Pradesh",
    "Arunachal Pradesh",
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
    "Nagaland",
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
)

UNION_TERRITORIES: tuple[str, ...] = (
    "Andaman and Nicobar Islands",
    "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu",
    "Delhi",
    "Jammu and Kashmir",
    "Ladakh",
    "Lakshadweep",
    "Puducherry",
)

STATE_OPTIONS: tuple[str, ...] = (ALL_INDIA, *STATES, *UNION_TERRITORIES)

_LOOKUP = {name.casefold(): name for name in STATE_OPTIONS}
_LOOKUP.update(
    {
        "all-india": ALL_INDIA,
        "all india": ALL_INDIA,
        "pan india": ALL_INDIA,
        "pan-india": ALL_INDIA,
        "india": ALL_INDIA,
        "central": ALL_INDIA,
        "central government": ALL_INDIA,
        "nct of delhi": "Delhi",
        "new delhi": "Delhi",
        "orissa": "Odisha",
        "pondicherry": "Puducherry",
        "jammu & kashmir": "Jammu and Kashmir",
        "j&k": "Jammu and Kashmir",
        "andaman & nicobar islands": "Andaman and Nicobar Islands",
        "andaman and nicobar": "Andaman and Nicobar Islands",
        "dadra and nagar haveli": "Dadra and Nagar Haveli and Daman and Diu",
        "daman and diu": "Dadra and Nagar Haveli and Daman and Diu",
        "dadra & nagar haveli and daman & diu": "Dadra and Nagar Haveli and Daman and Diu",
    }
)

# Phrases that identify a state even when the full state name is absent.
_PHRASE_HINTS: tuple[tuple[str, str], ...] = (
    ("uttar pradesh", "Uttar Pradesh"),
    ("uppbpb", "Uttar Pradesh"),
    ("uppsc", "Uttar Pradesh"),
    ("up police", "Uttar Pradesh"),
    ("madhya pradesh", "Madhya Pradesh"),
    ("mppsc", "Madhya Pradesh"),
    ("mprdc", "Madhya Pradesh"),
    ("andhra pradesh", "Andhra Pradesh"),
    ("apcrda", "Andhra Pradesh"),
    ("appsc", "Andhra Pradesh"),
    ("arunachal pradesh", "Arunachal Pradesh"),
    ("appsc arunachal", "Arunachal Pradesh"),
    ("himachal pradesh", "Himachal Pradesh"),
    ("hppsc", "Himachal Pradesh"),
    ("west bengal", "West Bengal"),
    ("wbpsc", "West Bengal"),
    ("wbprb", "West Bengal"),
    ("cmoh purulia", "West Bengal"),
    ("tamil nadu", "Tamil Nadu"),
    ("tnpsc", "Tamil Nadu"),
    ("jammu and kashmir", "Jammu and Kashmir"),
    ("jkpsc", "Jammu and Kashmir"),
    ("andaman and nicobar", "Andaman and Nicobar Islands"),
    ("alhw", "Andaman and Nicobar Islands"),
    ("dadra and nagar haveli", "Dadra and Nagar Haveli and Daman and Diu"),
    ("daman and diu", "Dadra and Nagar Haveli and Daman and Diu"),
    ("delhi subordinate", "Delhi"),
    ("dsssb", "Delhi"),
    ("nct of delhi", "Delhi"),
    ("puducherry", "Puducherry"),
    ("pondicherry", "Puducherry"),
    ("chandigarh", "Chandigarh"),
    ("goa", "Goa"),
    ("gujarat", "Gujarat"),
    ("gpsc", "Gujarat"),
    ("haryana", "Haryana"),
    ("hpsc", "Haryana"),
    ("hridc", "Haryana"),
    ("jharkhand", "Jharkhand"),
    ("jpsc", "Jharkhand"),
    ("karnataka", "Karnataka"),
    ("kpsc", "Karnataka"),
    ("kerala psc", "Kerala"),
    ("keralapsc", "Kerala"),
    ("maharashtra", "Maharashtra"),
    ("mpsc", "Maharashtra"),
    ("manipur", "Manipur"),
    ("meghalaya", "Meghalaya"),
    ("mizoram", "Mizoram"),
    ("nagaland", "Nagaland"),
    ("odisha", "Odisha"),
    ("orissa", "Odisha"),
    ("opsc", "Odisha"),
    ("punjab", "Punjab"),
    ("ppsc", "Punjab"),
    ("rajasthan", "Rajasthan"),
    ("rpsc", "Rajasthan"),
    ("sikkim", "Sikkim"),
    ("telangana", "Telangana"),
    ("tgpsc", "Telangana"),
    ("tspsc", "Telangana"),
    ("tripura", "Tripura"),
    ("uttarakhand", "Uttarakhand"),
    ("ukpsc", "Uttarakhand"),
    ("assam", "Assam"),
    ("apsc", "Assam"),
    ("bihar", "Bihar"),
    ("bpsc", "Bihar"),
    ("chhattisgarh", "Chhattisgarh"),
    ("cgpsc", "Chhattisgarh"),
    ("lakshadweep", "Lakshadweep"),
    ("ladakh", "Ladakh"),
)

# Domain fragments are a strong signal for state government portals.
_DOMAIN_HINTS: tuple[tuple[str, str], ...] = (
    ("uppbpb.gov.in", "Uttar Pradesh"),
    ("up.gov.in", "Uttar Pradesh"),
    ("mprdc.gov.in", "Madhya Pradesh"),
    ("mp.gov.in", "Madhya Pradesh"),
    ("biada1.bihar.gov.in", "Bihar"),
    ("bihar.gov.in", "Bihar"),
    ("dsssb.delhi.gov.in", "Delhi"),
    ("delhi.gov.in", "Delhi"),
    ("wb.gov.in", "West Bengal"),
    ("tn.gov.in", "Tamil Nadu"),
    ("ap.gov.in", "Andhra Pradesh"),
    ("haryana.gov.in", "Haryana"),
    ("hridc.co.in", "Haryana"),
    ("rajasthan.gov.in", "Rajasthan"),
    ("maharashtra.gov.in", "Maharashtra"),
    ("gujarat.gov.in", "Gujarat"),
    ("karnataka.gov.in", "Karnataka"),
    ("kerala.gov.in", "Kerala"),
    ("odisha.gov.in", "Odisha"),
    ("assam.gov.in", "Assam"),
    ("jharkhand.gov.in", "Jharkhand"),
    ("chhattisgarh.gov.in", "Chhattisgarh"),
    ("uttarakhand.gov.in", "Uttarakhand"),
    ("hp.gov.in", "Himachal Pradesh"),
    ("punjab.gov.in", "Punjab"),
    ("goa.gov.in", "Goa"),
    ("sikkim.gov.in", "Sikkim"),
    ("telangana.gov.in", "Telangana"),
    ("tripura.gov.in", "Tripura"),
    ("manipur.gov.in", "Manipur"),
    ("meghalaya.gov.in", "Meghalaya"),
    ("mizoram.gov.in", "Mizoram"),
    ("nagaland.gov.in", "Nagaland"),
    ("arunachal.gov.in", "Arunachal Pradesh"),
    ("jammu.gov.in", "Jammu and Kashmir"),
    ("ladakh.gov.in", "Ladakh"),
    ("chandigarh.gov.in", "Chandigarh"),
    ("py.gov.in", "Puducherry"),
    ("andaman.gov.in", "Andaman and Nicobar Islands"),
)

# City names are useful when a district office is the employer.
_CITY_HINTS: tuple[tuple[str, str], ...] = (
    ("madurai", "Tamil Nadu"),
    ("erode", "Tamil Nadu"),
    ("chennai", "Tamil Nadu"),
    ("coimbatore", "Tamil Nadu"),
    ("purulia", "West Bengal"),
    ("kolkata", "West Bengal"),
    ("shillong", "Meghalaya"),
    ("indore", "Madhya Pradesh"),
    ("bhopal", "Madhya Pradesh"),
    ("kottayam", "Kerala"),
    ("kochi", "Kerala"),
    ("thiruvananthapuram", "Kerala"),
    ("bengaluru", "Karnataka"),
    ("bangalore", "Karnataka"),
    ("mysuru", "Karnataka"),
    ("hyderabad", "Telangana"),
    ("vijayawada", "Andhra Pradesh"),
    ("visakhapatnam", "Andhra Pradesh"),
    ("patna", "Bihar"),
    ("ranchi", "Jharkhand"),
    ("raipur", "Chhattisgarh"),
    ("bhubaneswar", "Odisha"),
    ("guwahati", "Assam"),
    ("imphal", "Manipur"),
    ("shimla", "Himachal Pradesh"),
    ("dehradun", "Uttarakhand"),
    ("jaipur", "Rajasthan"),
    ("jodhpur", "Rajasthan"),
    ("lucknow", "Uttar Pradesh"),
    ("kanpur", "Uttar Pradesh"),
    ("noida", "Uttar Pradesh"),
    ("ghaziabad", "Uttar Pradesh"),
    ("varanasi", "Uttar Pradesh"),
    ("prayagraj", "Uttar Pradesh"),
    ("agra", "Uttar Pradesh"),
    ("jammu", "Jammu and Kashmir"),
    ("srinagar", "Jammu and Kashmir"),
    ("leh", "Ladakh"),
    ("puducherry", "Puducherry"),
    ("panaji", "Goa"),
    ("ahmedabad", "Gujarat"),
    ("gandhinagar", "Gujarat"),
    ("mumbai", "Maharashtra"),
    ("pune", "Maharashtra"),
    ("nagpur", "Maharashtra"),
    ("itanagar", "Arunachal Pradesh"),
    ("gangtok", "Sikkim"),
    ("aizawl", "Mizoram"),
    ("kohima", "Nagaland"),
    ("agartala", "Tripura"),
    ("port blair", "Andaman and Nicobar Islands"),
)

# State-owned bodies that aggregators sometimes classify as PSU/Autonomous.
_STATE_BODY_HINTS: tuple[tuple[str, str], ...] = (
    ("bihar industrial area development authority", "Bihar"),
    ("biada", "Bihar"),
    ("madhya pradesh road development corporation", "Madhya Pradesh"),
    ("mprdc", "Madhya Pradesh"),
    ("haryana rail infrastructure development corporation", "Haryana"),
    ("hridc", "Haryana"),
    ("apcrda", "Andhra Pradesh"),
    ("cmoh purulia", "West Bengal"),
    ("district tb centre erode", "Tamil Nadu"),
)


def normalize_state(value: object) -> str:
    """Return a canonical state/UT name, or ``All India`` for unknown/empty input."""
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if not text:
        return ALL_INDIA
    return _LOOKUP.get(text.casefold(), text)


def infer_state(
    organization: str = "",
    post_title: str = "",
    url: str = "",
    org_type: str = "",
) -> str:
    """Best-effort state inference for conservative backfills.

    The caller should only use this for state-government notices or known
    state-owned bodies. Central/PSU notices must stay ``All India``.
    """
    text = f"{organization} {post_title}".casefold()
    url_l = (url or "").casefold()
    for fragment, state in _DOMAIN_HINTS:
        if fragment in url_l:
            return state
    for fragment, state in _STATE_BODY_HINTS:
        if fragment in text:
            return state
    for phrase, state in _PHRASE_HINTS:
        if re.search(rf"\b{re.escape(phrase)}\b", text):
            return state
    for city, state in _CITY_HINTS:
        if re.search(rf"\b{re.escape(city)}\b", text):
            return state
    return ALL_INDIA


def is_state_specific(value: object) -> bool:
    state = normalize_state(value)
    return state not in ("", ALL_INDIA)


def infer_state_body(
    organization: str = "",
    post_title: str = "",
    url: str = "",
) -> str:
    """Return a state name only for state-domain URLs or known state-owned bodies."""
    text = f"{organization} {post_title}".casefold()
    url_l = (url or "").casefold()
    for fragment, state in _DOMAIN_HINTS:
        if fragment in url_l:
            return state
    for fragment, state in _STATE_BODY_HINTS:
        if fragment in text:
            return state
    return ALL_INDIA

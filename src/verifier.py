"""Official domain trust scoring and concurrent HTTP link verification."""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

OFFICIAL_SUFFIXES: tuple[str, ...] = (
    ".gov.in",
    ".nic.in",
    ".ac.in",
    ".res.in",
    ".edu.in",
    ".org.in",
)

TRUSTED_PSU_AND_EXAM_DOMAINS: frozenset[str] = frozenset(
    {
        "iocl.com",
        "ongcindia.com",
        "ntpc.co.in",
        "bhel.com",
        "gailonline.com",
        "sail.co.in",
        "powergrid.in",
        "bel-india.in",
        "hal-india.co.in",
        "hurl.net.in",
        "coalindia.in",
        "hpcl.co.in",
        "bharatpetroleum.in",
        "ibps.in",
        "sbi.co.in",
        "rbi.org.in",
        "nabard.org",
        "licindia.in",
        "barcocesexam.in",
        "cdac.in",
    }
)

UNTRUSTED_HOSTS: tuple[str, ...] = (
    "drive.google.com",
    "docs.google.com",
    "blogspot.com",
    "wordpress.com",
    "bit.ly",
    "tinyurl.com",
    "indgovtjobs.in",
    "freejobalert.com",
    "sarkariresult.com",
    "sarkarinaukriblog.com",
    "20govt.com",
    "rojgarresult.com",
    "fastjobsearchers.com",
    "jagranjosh.com",
    "adda247.com",
    "testbook.com",
    "careerpower.in",
    "bankersadda.com",
    "byjus.com",
    "vedantu.com",
    "jobapply.in",
    "workers.dev",
    "t.me",
    "telegram.me",
    "whatsapp.com",
    "youtube.com",
    "youtu.be",
    "facebook.com",
    "instagram.com",
    "twitter.com",
    "x.com",
)


def is_third_party_url(url: str) -> bool:
    """Return True if URL is empty, invalid, or points to an aggregator/social/drive host."""
    raw = str(url or "").strip()
    if not raw:
        return True
    try:
        parsed = urlparse(raw)
    except Exception:
        return True
    if parsed.scheme not in ("http", "https"):
        return True
    host = (parsed.netloc or "").lower().split(":")[0].removeprefix("www.")
    if not host:
        return True
    return any(host == bad or host.endswith("." + bad) for bad in UNTRUSTED_HOSTS)


def sanitize_official_urls(official_url: str, apply_url: str = "") -> tuple[str, str]:
    """Ensure only non-aggregator, official/direct URLs are kept.

    Returns ``("", "")`` when neither URL is an official/direct destination.
    When the notice URL is on a trusted official domain but the apply URL is
    not, the notice URL wins: users should never be sent to a third-party
    application portal from a verified government notice.
    """
    off = str(official_url or "").strip()
    app = str(apply_url or "").strip()
    off_bad = is_third_party_url(off)
    app_bad = is_third_party_url(app)
    if off_bad and app_bad:
        return "", ""
    if off_bad and not app_bad:
        return app, app
    if app_bad or not app:
        return off, off
    if is_trusted_official_domain(off) and not is_trusted_official_domain(app):
        return off, off
    return off, app

_DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class VerificationResult:
    """Outcome of domain trust + live HTTP reachability checks."""

    trust_level: str  # "VERIFIED", "PARTIAL", or "UNVERIFIED"
    note: str


def _extract_host(url: str) -> str:
    try:
        host = urlparse(str(url or "").strip()).netloc.lower().split(":")[0]
        return host.removeprefix("www.")
    except Exception:
        return ""


def is_valid_domain(domain: str) -> bool:
    """Return True only for a bare public hostname (no scheme, port, or path)."""
    return bool(_DOMAIN_RE.fullmatch(str(domain or "").strip()))


ORG_PRIMARY_DOMAINS: dict[str, str] = {
    "bank of baroda": "bankofbaroda.in",
    "bharat electronics": "bel-india.in",
    "bharat heavy electricals": "bhel.com",
    "indian oil": "iocl.com",
    "hindustan urvarak": "hurl.net.in",
    "india post payments bank": "ippbonline.com",
    "national seeds corporation": "indiaseeds.com",
    "state bank of india": "sbi.co.in",
    "reserve bank of india": "rbi.org.in",
    "union public service commission": "upsc.gov.in",
    "staff selection commission": "ssc.gov.in",
    "mishra dhatu nigam": "midhani-india.in",
    "bhabha atomic research centre": "barc.gov.in",
    "punjab & sind bank": "punjabandsindbank.co.in",
    "nlc india": "nlcindia.in",
    "steel authority of india": "sail.co.in",
    "ntpc": "ntpc.co.in",
    "oil and natural gas": "ongcindia.com",
    "power grid": "powergrid.in",
    "coal india": "coalindia.in",
    "central coalfields": "centralcoalfields.in",
    "hindustan aeronautics": "hal-india.co.in",
    "gail": "gailonline.com",
    "sjvn": "sjvn.nic.in",
    "drdo": "drdo.gov.in",
    "defence research and development": "drdo.gov.in",
    "csir": "csir.res.in",
    "uttar pradesh police": "uppbpb.gov.in",
    "bihar public service": "bpsc.bihar.gov.in",
    "employees’ state insurance": "esic.gov.in",
    "employees' state insurance": "esic.gov.in",
    "small industries development bank": "sidbi.in",
    "export-import bank": "eximbankindia.in",
    "nabard": "nabard.org",
    "rashtriya chemicals": "rcfltd.com",
    "delhi subordinate services": "dsssb.delhi.gov.in",
}

_PORTAL_SUBDOMAIN_PREFIXES = (
    "careers.",
    "recruitment.",
    "apply.",
    "hrms.",
    "bankappsweb.",
)


def resolve_logo_domain(
    organization: str, official_url: str, apply_url: str = ""
) -> str:
    """Resolve the best official domain for an organization's logo."""
    org_lower = str(organization or "").lower()
    for key, dom in ORG_PRIMARY_DOMAINS.items():
        if key in org_lower:
            return dom
    for candidate in (apply_url, official_url):
        host = _extract_host(candidate)
        if not host:
            continue
        if any(bad in host for bad in UNTRUSTED_HOSTS):
            continue
        for prefix in _PORTAL_SUBDOMAIN_PREFIXES:
            if host.startswith(prefix) and host.count(".") >= 2:
                host = host[len(prefix) :]
                break
        return host
    return ""


def resolve_logo_url(
    official_url: str, apply_url: str = "", organization: str = ""
) -> str:
    """Return a fast favicon/logo URL for the hiring organization's domain, or ''."""
    host = resolve_logo_domain(organization, official_url, apply_url)
    if not host:
        return ""
    return f"https://www.google.com/s2/favicons?domain={host}&sz=128"


_LOGO_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126 Safari/537.36"
    )
}

# Hosts the server is allowed to fetch logo bytes from. Keeping this list
# closed means ``/api/logo/image`` cannot be used to reach arbitrary hosts.
_LOGO_PROVIDER_HOSTS = ("google.com", "gstatic.com", "unavatar.io", "icon.horse")


def _logo_candidates(domain: str) -> list[str]:
    """Public favicon services, in preference order."""
    return [
        f"https://www.google.com/s2/favicons?domain={domain}&sz=128",
        f"https://icon.horse/icon/{domain}",
        f"https://unavatar.io/{domain}?fallback=false",
    ]


def logo_candidate_urls(domain: str) -> list[str]:
    """Return the public logo providers worth trying for a validated domain."""
    clean = str(domain or "").strip().lower()
    if not is_valid_domain(clean):
        return []
    return _logo_candidates(clean)


def is_allowed_logo_provider(url: str) -> bool:
    """True when ``url`` is an HTTPS logo provider the server may fetch."""
    try:
        parsed = urlparse(str(url or "").strip())
    except Exception:
        return False
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    if not host:
        return False
    return any(host == base or host.endswith("." + base) for base in _LOGO_PROVIDER_HOSTS)


def _logo_reachable(url: str, timeout: float) -> bool:
    """Confirm a candidate responds with a decodable image, without downloading it."""
    try:
        with httpx.stream(
            "GET", url, follow_redirects=True, timeout=timeout, headers=_LOGO_HEADERS
        ) as response:
            ctype = response.headers.get("content-type", "").split(";")[0].strip().lower()
            return response.status_code == 200 and ctype.startswith("image/")
    except Exception:
        return False


def discover_direct_logo(domain: str, timeout: float = 4.0) -> str:
    """Return a working public logo URL for a validated domain, or ``''``.

    Only third-party favicon services are contacted. The organisation's own
    homepage is never fetched here, so the public ``/api/logo`` endpoint cannot
    be turned into an SSRF gadget. The browser also tries the site's own
    ``/favicon.ico`` directly as a fallback, and the UI keeps a monogram
    underneath in case every source fails.
    """
    clean = str(domain or "").strip().lower()
    if not is_valid_domain(clean):
        return ""
    candidates = _logo_candidates(clean)
    reachable: dict[str, bool] = {}
    with ThreadPoolExecutor(max_workers=len(candidates)) as pool:
        futures = {pool.submit(_logo_reachable, url, timeout): url for url in candidates}
        for future, url in futures.items():
            try:
                reachable[url] = bool(future.result())
            except Exception:
                reachable[url] = False
    for url in candidates:
        if reachable.get(url):
            return url
    return ""


def is_trusted_official_domain(url: str) -> bool:
    """Check if a URL belongs to an official government, PSU, bank, or exam domain."""
    host = _extract_host(url)
    if not host:
        return False
    if any(bad in host for bad in UNTRUSTED_HOSTS):
        return False
    if host.endswith(OFFICIAL_SUFFIXES):
        return True
    return any(host == dom or host.endswith("." + dom) for dom in TRUSTED_PSU_AND_EXAM_DOMAINS)


def check_url_live(url: str, timeout: float = 6.0) -> tuple[bool, int]:
    """Verify URL responds with HTTP 2xx/3xx using HEAD, falling back to streaming GET."""
    if not url or not url.startswith("http"):
        return False, 0
    headers = {"User-Agent": "Mozilla/5.0 (compatible; GovJobVerifier/1.0)"}
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers=headers) as client:
            resp = client.head(url)
            if resp.status_code == 405:
                with client.stream("GET", url) as get_resp:
                    return 200 <= get_resp.status_code < 400, get_resp.status_code
            return 200 <= resp.status_code < 400, resp.status_code
    except Exception:
        return False, 0


def verify_urls(official_url: str, apply_url: str = "") -> VerificationResult:
    """Evaluate domain trust and live reachability for a job's URLs."""
    primary = official_url.strip()
    apply = (apply_url or official_url).strip()

    primary_trusted = is_trusted_official_domain(primary)
    apply_trusted = is_trusted_official_domain(apply)

    if not primary_trusted and not apply_trusted:
        return VerificationResult(
            trust_level="UNVERIFIED",
            note="No official .gov.in/PSU domain found",
        )

    primary_ok, primary_code = check_url_live(primary) if primary_trusted else (False, 0)
    apply_ok, apply_code = (
        (primary_ok, primary_code)
        if apply == primary
        else (check_url_live(apply) if apply_trusted else (False, 0))
    )

    if primary_trusted and primary_ok and (apply_trusted and apply_ok):
        return VerificationResult(
            trust_level="VERIFIED",
            note=f"Official domain + HTTP {primary_code}",
        )
    if apply_trusted and apply_ok:
        return VerificationResult(
            trust_level="PARTIAL",
            note=f"Official apply portal HTTP {apply_code} (notice mirrored)",
        )
    if primary_trusted and primary_ok:
        return VerificationResult(
            trust_level="VERIFIED",
            note=f"Official notice HTTP {primary_code}",
        )

    return VerificationResult(
        trust_level="UNVERIFIED",
        note=f"Official domain unreachable (HTTP {primary_code or apply_code})",
    )


def verify_batch_concurrently(
    url_pairs: list[tuple[str, str]], max_workers: int = 4
) -> list[VerificationResult]:
    """Verify multiple (official_url, apply_url) pairs concurrently.

    Each worker owns a fresh HTTP client and threads are expensive on a 512 MB
    instance, so keep the pool small; batches are at most five jobs anyway.
    """
    if not url_pairs:
        return []
    with ThreadPoolExecutor(max_workers=min(max_workers, len(url_pairs))) as pool:
        return list(pool.map(lambda pair: verify_urls(pair[0], pair[1]), url_pairs))

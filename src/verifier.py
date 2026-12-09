"""Official domain trust scoring and concurrent HTTP link verification."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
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
)


@dataclass(frozen=True)
class VerificationResult:
    """Outcome of domain trust + live HTTP reachability checks."""

    trust_level: str  # "VERIFIED", "PARTIAL", or "UNVERIFIED"
    note: str


def _extract_host(url: str) -> str:
    try:
        return urlparse(url.strip()).netloc.lower().split(":")[0].lstrip("www.")
    except Exception:
        return ""


ORG_PRIMARY_DOMAINS: dict[str, str] = {
    "bank of baroda": "bankofbaroda.in",
    "bharat electronics": "bel-india.in",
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
}


def resolve_logo_domain(
    organization: str, official_url: str, apply_url: str = ""
) -> str:
    """Resolve the best official domain for an organization's logo."""
    org_lower = organization.lower()
    for key, dom in ORG_PRIMARY_DOMAINS.items():
        if key in org_lower:
            return dom
    for candidate in (apply_url, official_url):
        host = _extract_host(candidate)
        if not host:
            continue
        if any(bad in host for bad in UNTRUSTED_HOSTS):
            continue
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


def discover_direct_logo(domain: str, timeout: float = 5.0) -> str:
    """Resolve a working logo URL for a domain via Google Favicon or homepage HTML."""
    fav = f"https://www.google.com/s2/favicons?domain={domain}&sz=128"
    headers = {"User-Agent": "Mozilla/5.0 (compatible; GovJobLogo/1.0)"}
    try:
        r = httpx.head(fav, follow_redirects=True, timeout=timeout)
        if r.status_code == 200:
            return fav
    except Exception:
        pass

    try:
        r = httpx.get(
            f"https://{domain}/", follow_redirects=True, timeout=timeout, headers=headers
        )
        if r.status_code >= 400:
            return ""
        soup = BeautifulSoup(r.text, "html.parser")
        icon = soup.find(
            "link",
            rel=lambda v: v
            and any("icon" in x.lower() for x in (v if isinstance(v, list) else [v])),
        )
        og = soup.find("meta", property="og:image")
        img = soup.find("img", src=lambda s: s and "logo" in s.lower())
        cand = (
            (icon["href"] if icon and icon.get("href") else None)
            or (og["content"] if og and og.get("content") else None)
            or (img["src"] if img else None)
        )
        if cand:
            return urljoin(str(r.url), cand)
    except Exception:
        pass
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
    url_pairs: list[tuple[str, str]], max_workers: int = 8
) -> list[VerificationResult]:
    """Verify multiple (official_url, apply_url) pairs concurrently."""
    if not url_pairs:
        return []
    with ThreadPoolExecutor(max_workers=min(max_workers, len(url_pairs))) as pool:
        return list(pool.map(lambda pair: verify_urls(pair[0], pair[1]), url_pairs))

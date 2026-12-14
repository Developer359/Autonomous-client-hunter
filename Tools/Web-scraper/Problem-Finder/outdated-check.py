import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

import requests
from bs4 import BeautifulSoup

# Paths anchored cleanly to Tools/Web-scraper
WEB_SCRAPER_DIR = Path(__file__).resolve().parents[1]
DATA_STORE_DIR = WEB_SCRAPER_DIR / "Data-store"
TARGET_JSON_PATH = DATA_STORE_DIR / "problem-finder-data.json"

CONNECT_TIMEOUT = 5
READ_TIMEOUT = 15
REQUEST_TIMEOUT = (CONNECT_TIMEOUT, READ_TIMEOUT)
MAX_RETRIES = 1
RETRY_BACKOFF_SECONDS = 1.5

CURRENT_YEAR = datetime.now().year
OLD_COPYRIGHT_CUTOFF = CURRENT_YEAR - 3

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

COPYRIGHT_REGEX = re.compile(
    r"(?:©|&copy;|copyright)\s*(?:all\s+rights\s+reserved\s*)?(?:\d{4}\s*[-–—/]\s*)?(20\d{2}|19\d{2})",
    re.IGNORECASE,
)

MODERN_ASSET_REGEX = re.compile(
    r"(?:/_next/|/__nuxt|@vite|tailwindcss|bootstrap@5|bootstrap\.bundle\.min\.js|react-dom|vue\.global|svelte)",
    re.IGNORECASE,
)

LEGACY_JQUERY_SRC_REGEX = re.compile(
    r"jquery(?:[-.]min)?[-.]?([12])\.\d+(?:\.\d+)?(?:\.min)?\.js",
    re.IGNORECASE,
)

LEGACY_BOOTSTRAP_REGEX = re.compile(
    r"bootstrap(?:[-.]min)?[-.]([23])\.\d+(?:\.\d+)?(?:\.min)?\.(?:css|js)",
    re.IGNORECASE,
)


def normalize_url(raw_url: Any) -> str | None:
    """Return a clean http/https URL string or None if unusable."""
    if raw_url is None:
        return None

    url = str(raw_url).strip()
    if not url or url.upper() == "NULL":
        return None

    url = url.split("#", 1)[0].strip()
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"

    parsed = urlparse(url)
    if not parsed.netloc or "." not in parsed.netloc:
        return None

    path = parsed.path or "/"
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", "", ""))


def is_lead_live(lead: dict[str, Any]) -> bool:
    """Return True only when 'live & error' indicates the website is live."""
    status = str(lead.get("live & error") or "").strip().lower()
    if not status:
        return False
    if status.startswith("not live"):
        return False
    return status.startswith("live")


def _extract_latest_copyright_year(soup: BeautifulSoup) -> int | None:
    """Find the most recent valid copyright year from footer or page text."""
    footer = soup.find("footer")
    candidates: list[str] = []
    if footer:
        candidates.append(footer.get_text(" ", strip=True))
    candidates.append(soup.get_text(" ", strip=True))

    years: list[int] = []
    for text in candidates:
        for match in COPYRIGHT_REGEX.findall(text):
            try:
                year = int(match)
                if 1995 <= year <= CURRENT_YEAR:
                    years.append(year)
            except ValueError:
                continue
        if years:
            return max(years)

    return None


def _has_modern_stack_markers(soup: BeautifulSoup) -> bool:
    """Check script/link/meta tags accurately for modern frontend frameworks or responsive grids."""
    for tag in soup.find_all(["script", "link"]):
        asset_url = str(tag.get("src") or tag.get("href") or "")
        if asset_url and MODERN_ASSET_REGEX.search(asset_url):
            return True

    generator = soup.find("meta", attrs={"name": re.compile(r"^generator$", re.IGNORECASE)})
    if generator and generator.get("content"):
        gen_val = str(generator["content"]).lower()
        if any(tool in gen_val for tool in ("next.js", "nuxt", "astro", "framer", "webflow", "wix")):
            return True

    responsive_el = soup.find(
        attrs={"class": re.compile(r"\b(?:flex|grid|container|container-fluid|row)\b", re.IGNORECASE)}
    )
    return responsive_el is not None


def detect_outdated_signals(soup: BeautifulSoup, final_url: str) -> list[str]:
    """Inspect parsed HTML structure and asset references for reliable outdated signals."""
    signals: list[str] = []

    # 1. Plain HTTP instead of HTTPS on final resolved URL
    parsed_final = urlparse(final_url)
    if parsed_final.scheme == "http":
        signals.append("no https")

    # 2. Missing mobile viewport meta tag
    viewport_tag = soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.IGNORECASE)})
    if not viewport_tag or not str(viewport_tag.get("content") or "").strip():
        signals.append("missing viewport")

    # 3. Stale copyright year
    latest_year = _extract_latest_copyright_year(soup)
    if latest_year is not None and latest_year <= OLD_COPYRIGHT_CUTOFF:
        signals.append(f"old copyright ({latest_year})")

    # 4. Obsolete HTML tags
    obsolete_tags = soup.find_all(["font", "marquee", "frameset", "frame", "center"])
    if obsolete_tags:
        signals.append("obsolete html tags")

    # 5. Legacy multi-table layout without modern responsive markers
    tables = soup.find_all("table")
    has_modern_stack = _has_modern_stack_markers(soup)
    if len(tables) >= 3 and not has_modern_stack:
        signals.append("table-based layout")

    # 6. Outdated jQuery (1.x / 2.x) or Bootstrap (2.x / 3.x) in asset URLs
    for tag in soup.find_all(["script", "link"]):
        asset_url = str(tag.get("src") or tag.get("href") or "")
        if not asset_url:
            continue

        jq_match = LEGACY_JQUERY_SRC_REGEX.search(asset_url)
        if jq_match:
            signal = f"legacy jquery {jq_match.group(1)}.x"
            if signal not in signals:
                signals.append(signal)

        bs_match = LEGACY_BOOTSTRAP_REGEX.search(asset_url)
        if bs_match:
            signal = f"legacy bootstrap {bs_match.group(1)}.x"
            if signal not in signals:
                signals.append(signal)

    return signals


def _fetch_html_with_retry(url: str) -> tuple[str, str]:
    """Fetch HTML with retry on transient network/5xx errors and return (html, final_url)."""
    last_exc: requests.RequestException | None = None

    with requests.Session() as session:
        for attempt in range(MAX_RETRIES + 1):
            try:
                response = session.get(
                    url,
                    headers=HEADERS,
                    timeout=REQUEST_TIMEOUT,
                    allow_redirects=True,
                )
                if response.status_code >= 500 and attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF_SECONDS * (attempt + 1))
                    continue
                response.raise_for_status()
                return response.text, response.url
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
                last_exc = exc
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF_SECONDS * (attempt + 1))
                    continue
                raise

    if last_exc:
        raise last_exc
    raise requests.exceptions.RequestException("Unknown request error")


def check_website_outdated(raw_url: Any) -> str:
    """Fetch a live website with requests + BeautifulSoup and return outdated status summary."""
    url = normalize_url(raw_url)
    if not url:
        return "not checked | invalid url"

    try:
        raw_html, final_url = _fetch_html_with_retry(url)
        soup = BeautifulSoup(raw_html, "html.parser")
        signals = detect_outdated_signals(soup, final_url)

        if signals:
            return f"outdated | {', '.join(signals[:3])}"
        return "up-to-date | no major outdated signals"

    except requests.exceptions.Timeout:
        return "not checked | timeout"
    except requests.RequestException as exc:
        return f"not checked | {exc.__class__.__name__}"


def save_json(records: list[dict[str, Any]], output_path: Path = TARGET_JSON_PATH) -> None:
    """Write updated records back to problem-finder-data.json."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def run_outdated_check(json_path: Path = TARGET_JSON_PATH) -> list[dict[str, Any]]:
    """Read problem-finder-data.json, check live sites one by one, and save after each."""
    if not json_path.exists():
        raise FileNotFoundError(f"Target JSON file not found: {json_path}")

    with json_path.open("r", encoding="utf-8") as f:
        leads: list[dict[str, Any]] = json.load(f)

    updated_leads: list[dict[str, Any]] = []
    total = len(leads)

    for index, lead in enumerate(leads, start=1):
        current_lead = dict(lead)

        if not is_lead_live(current_lead):
            current_lead["outdated check"] = None
            status_msg = f"skipped (not live: {current_lead.get('live & error')})"
        else:
            outdated_result = check_website_outdated(current_lead.get("website"))
            current_lead["outdated check"] = outdated_result
            status_msg = f"outdated check -> {outdated_result}"

        updated_leads.append(current_lead)
        save_json(updated_leads + leads[index:], json_path)

        print(f"[{index}/{total}] {current_lead.get('title', 'Unknown')} -> {status_msg}")

    return updated_leads


if __name__ == "__main__":
    run_outdated_check()
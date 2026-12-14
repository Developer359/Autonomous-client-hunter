import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

import requests
from bs4 import BeautifulSoup

# Paths anchored cleanly to Tools/Web-scraper
WEB_SCRAPER_DIR = Path(__file__).resolve().parents[1]
DATA_STORE_DIR = WEB_SCRAPER_DIR / "Data-store"
TARGET_JSON_PATH = DATA_STORE_DIR / "problem-finder-data.json"

REQUEST_TIMEOUT = 12
CURRENT_YEAR = 2026
OLD_COPYRIGHT_CUTOFF = 2021

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

COPYRIGHT_REGEX = re.compile(
    r"(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–—]\s*)?(20\d{2}|19\d{2})",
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


def detect_outdated_signals(soup: BeautifulSoup, final_url: str, raw_html: str) -> list[str]:
    """Inspect HTML structure and metadata with BeautifulSoup for signs of an outdated site."""
    signals: list[str] = []

    # 1. Not using HTTPS on final resolved URL
    parsed_final = urlparse(final_url)
    if parsed_final.scheme == "http":
        signals.append("no https")

    # 2. Missing mobile viewport meta tag
    viewport_tag = soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.IGNORECASE)})
    if not viewport_tag or not viewport_tag.get("content"):
        signals.append("missing viewport")

    # 3. Old copyright year in footer/text
    footer = soup.find("footer")
    search_text = footer.get_text(" ", strip=True) if footer else soup.get_text(" ", strip=True)
    years_found: list[int] = []
    for match in COPYRIGHT_REGEX.findall(search_text):
        try:
            year = int(match)
            if 1990 <= year <= CURRENT_YEAR:
                years_found.append(year)
        except ValueError:
            continue

    if years_found:
        latest_year = max(years_found)
        if latest_year <= OLD_COPYRIGHT_CUTOFF:
            signals.append(f"old copyright ({latest_year})")

    # 4. Obsolete HTML tags (<font>, <marquee>, <frameset>, <center>)
    obsolete_tags = soup.find_all(["font", "marquee", "frameset", "frame", "center"])
    if len(obsolete_tags) > 0:
        signals.append("obsolete html tags")

    # 5. Legacy table layout without modern responsive layout markers
    tables = soup.find_all("table")
    has_modern_ui = bool(
        soup.find(attrs={"class": re.compile(r"(flex|grid|container|row|col-)", re.IGNORECASE)})
        or re.search(r"(next|react|tailwind|vite|astro)", raw_html, re.IGNORECASE)
    )
    if len(tables) >= 3 and not has_modern_ui:
        signals.append("table-based layout")

    # 6. Very old jQuery (1.x or 2.x) when detected in script srcs
    jquery_match = re.search(r"jquery[.-]([12])\.\d+(?:\.\d+)?(?:\.min)?\.js", raw_html, re.IGNORECASE)
    if jquery_match:
        signals.append(f"legacy jquery {jquery_match.group(1)}.x")

    return signals


def check_website_outdated(raw_url: Any) -> str:
    """Fetch a live website with requests + BeautifulSoup and return outdated status summary."""
    url = normalize_url(raw_url)
    if not url:
        return "not checked | invalid url"

    try:
        with requests.Session() as session:
            response = session.get(
                url,
                headers=HEADERS,
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True,
            )
            response.raise_for_status()
            raw_html = response.text
            final_url = response.url

        soup = BeautifulSoup(raw_html, "html.parser")
        signals = detect_outdated_signals(soup, final_url, raw_html)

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
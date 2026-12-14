import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse, urlunparse

import requests
from bs4 import BeautifulSoup

BASE_DIR = Path(__file__).resolve().parent
DATA_STORE_DIR = BASE_DIR / "Data-store"
INPUT_JSON_PATH = DATA_STORE_DIR / "lead-extract.json"
# Note: Your Data-store tab showed 'scrape-email-data.py'; writing proper JSON to 'scrape-email-data.json'
OUTPUT_JSON_PATH = DATA_STORE_DIR / "scrape-email-data.json"

REQUEST_TIMEOUT = 10
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

TARGET_KEYWORDS = ("contact", "contract", "about")
COMMON_SUBPATHS = (
    "/contact",
    "/contact-us",
    "/about",
    "/about-us",
    "/contract",
)

EMAIL_REGEX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

FAKE_EMAIL_DOMAINS = {
    "example.com",
    "domain.com",
    "email.com",
    "sentry.io",
    "wixpress.com",
    "wordpress.com",
    "w3.org",
    "schema.org",
    "gstatic.com",
    "googleapis.com",
}

FAKE_EXTENSIONS = (
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".svg",
    ".ico",
    ".css",
    ".js",
    ".woff",
    ".woff2",
    ".ttf",
    ".mp4",
    ".pdf",
    ".zip",
)


def clean_website_url(raw_url: Any) -> str | None:
    """Normalize and clean a website URL; return None if unusable."""
    if not raw_url:
        return None

    url = str(raw_url).strip()
    if not url or url.upper() == "NULL":
        return None

    # Strip accidental mailto: or whitespace/fragments
    url = url.split("#", 1)[0].strip()
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"

    parsed = urlparse(url)
    host = parsed.netloc.strip().lower()
    if not host or "." not in host:
        return None

    path = parsed.path or "/"
    cleaned = urlunparse((parsed.scheme.lower(), host, path, "", "", ""))
    return cleaned


def is_fake_email(email: str) -> bool:
    """Filter out obvious dummy emails, tracking/platform addresses, and asset strings."""
    candidate = email.strip().lower()
    if not candidate or "@" not in candidate:
        return True

    if candidate.endswith(FAKE_EXTENSIONS):
        return True

    local_part, _, domain = candidate.partition("@")
    if not local_part or not domain or "." not in domain:
        return True

    if domain in FAKE_EMAIL_DOMAINS:
        return True

    if local_part in {"noreply", "no-reply", "donotreply", "do-not-reply", "mailer-daemon"}:
        return True

    # Reject strings with concatenated file extensions or weird query/path artifacts
    if any(ext in local_part for ext in FAKE_EXTENSIONS):
        return True

    return False


def normalize_email(raw_email: str) -> str:
    """Clean mailto query params, surrounding punctuation, and casing."""
    cleaned = raw_email.strip()
    if cleaned.lower().startswith("mailto:"):
        cleaned = cleaned[7:]
    cleaned = cleaned.split("?", 1)[0].strip(" \t\r\n<>\"'.,;:")
    return cleaned.lower()


def fetch_soup(url: str, session: requests.Session) -> BeautifulSoup | None:
    """Fetch HTML page and return a BeautifulSoup object, or None on error."""
    try:
        response = session.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT, allow_redirects=True)
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "").lower()
        if "html" not in content_type and response.text.lstrip()[:1] != "<":
            return None
        return BeautifulSoup(response.text, "html.parser")
    except requests.RequestException:
        return None


def collect_candidate_pages(home_url: str, home_soup: BeautifulSoup) -> list[str]:
    """Build ordered list of pages to check: home first, then contract/contact/about pages."""
    parsed_home = urlparse(home_url)
    base_origin = f"{parsed_home.scheme}://{parsed_home.netloc}"

    pages: list[str] = [home_url]
    seen: set[str] = {home_url}

    # Discover internal links matching contact / contract / about
    for anchor in home_soup.find_all("a", href=True):
        href = str(anchor["href"]).strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue

        full_url = urljoin(home_url, href).split("#", 1)[0]
        parsed_link = urlparse(full_url)
        if parsed_link.netloc.lower() != parsed_home.netloc.lower():
            continue

        haystack = f"{parsed_link.path.lower()} {anchor.get_text(' ', strip=True).lower()}"
        if any(keyword in haystack for keyword in TARGET_KEYWORDS) and full_url not in seen:
            seen.add(full_url)
            pages.append(full_url)

    # Fallback common subpaths for contact / contract / about
    for subpath in COMMON_SUBPATHS:
        candidate_url = f"{base_origin}{subpath}"
        if candidate_url not in seen:
            seen.add(candidate_url)
            pages.append(candidate_url)

    return pages[:8]


def extract_emails_from_soup(soup: BeautifulSoup) -> list[str]:
    """Extract and clean valid emails from mailto links and visible page text."""
    found: list[str] = []
    seen: set[str] = set()

    def _add(raw: str) -> None:
        email = normalize_email(raw)
        if email and email not in seen and not is_fake_email(email):
            seen.add(email)
            found.append(email)

    # 1. Check mailto links
    for link in soup.find_all("a", href=True):
        href = str(link["href"]).strip()
        if href.lower().startswith("mailto:"):
            _add(href)

    # 2. Check visible text
    text = soup.get_text(" ", strip=True)
    for match in EMAIL_REGEX.findall(text):
        _add(match)

    return found


def scrape_email_for_lead(lead: dict[str, Any], session: requests.Session) -> str | None:
    """Scrape a single lead's cleaned website across home, contract/contact, and about pages."""
    clean_url = clean_website_url(lead.get("website"))
    if not clean_url:
        return None

    home_soup = fetch_soup(clean_url, session)
    if home_soup is None:
        return None

    pages_to_check = collect_candidate_pages(clean_url, home_soup)

    for idx, page_url in enumerate(pages_to_check):
        soup = home_soup if idx == 0 else fetch_soup(page_url, session)
        if soup is None:
            continue

        emails = extract_emails_from_soup(soup)
        if emails:
            return emails[0]

    return None


def save_json(records: list[dict[str, Any]], output_path: Path = OUTPUT_JSON_PATH) -> None:
    """Persist updated lead records to JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def run_email_scrape(
    input_path: Path = INPUT_JSON_PATH,
    output_path: Path = OUTPUT_JSON_PATH,
) -> list[dict[str, Any]]:
    """Load extracted leads one by one, scrape email from cleaned URL, and store results."""
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    with input_path.open("r", encoding="utf-8") as f:
        leads: list[dict[str, Any]] = json.load(f)

    results: list[dict[str, Any]] = []

    with requests.Session() as session:
        for index, lead in enumerate(leads, start=1):
            updated_lead = dict(lead)
            cleaned_url = clean_website_url(lead.get("website"))
            updated_lead["website"] = cleaned_url

            scraped_email = scrape_email_for_lead(updated_lead, session)
            updated_lead["email"] = scraped_email

            results.append(updated_lead)
            save_json(results, output_path)

            print(
                f"[{index}/{len(leads)}] {lead.get('title', 'Unknown')} "
                f"-> email: {scraped_email}"
            )

    return results


if __name__ == "__main__":
    run_email_scrape()
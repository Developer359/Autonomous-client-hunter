import json
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

import requests
from bs4 import BeautifulSoup

# Paths anchored cleanly to Tools/Web-scraper
WEB_SCRAPER_DIR = Path(__file__).resolve().parents[1]
DATA_STORE_DIR = WEB_SCRAPER_DIR / "Data-store"
INPUT_JSON_PATH = DATA_STORE_DIR / "lead-extract.json"
OUTPUT_JSON_PATH = DATA_STORE_DIR / "problem-finder-data.json"

CONNECT_TIMEOUT = 5
READ_TIMEOUT = 15
REQUEST_TIMEOUT = (CONNECT_TIMEOUT, READ_TIMEOUT)
MAX_RETRIES = 1
RETRY_BACKOFF_SECONDS = 1.5

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

PLACEHOLDER_PHRASES = (
    "coming soon",
    "under construction",
    "site is under maintenance",
    "website is under maintenance",
    "currently under maintenance",
    "maintenance mode",
    "launching soon",
    "domain is for sale",
    "buy this domain",
    "this domain is parked",
    "parked domain",
    "default web site page",
    "test page for the apache",
    "welcome to nginx",
    "future home of something quite cool",
    "account suspended",
    "website suspended",
)


def normalize_url(raw_url: Any, scheme_override: str | None = None) -> str | None:
    """Return a clean http/https URL string or None if missing/invalid."""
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

    scheme = (scheme_override or parsed.scheme or "https").lower()
    path = parsed.path or "/"
    return urlunparse((scheme, parsed.netloc.lower(), path, "", "", ""))


def classify_request_exception(exc: requests.RequestException) -> str:
    """Map requests exceptions into clear, concise error labels."""
    message = str(exc).lower()

    if isinstance(exc, requests.exceptions.Timeout):
        return "not live | timeout"

    if (
        isinstance(exc, requests.exceptions.SSLError)
        or "ssl" in message
        or "certificate" in message
    ):
        return "not live | ssl error"

    if (
        "nameresolutionerror" in message
        or "getaddrinfo failed" in message
        or "name or service not known" in message
        or "nodename nor servname provided" in message
    ):
        return "not live | dns error"

    if isinstance(exc, requests.exceptions.ConnectionError):
        return "not live | connection error"

    return f"not live | request error ({exc.__class__.__name__})"


def is_coming_soon_or_placeholder(html_text: str) -> bool:
    """Detect coming-soon, maintenance, or parked domain pages without false positives."""
    if not html_text:
        return False

    soup = BeautifulSoup(html_text, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    title_text = soup.title.get_text(" ", strip=True).lower() if soup.title else ""
    heading_texts = " ".join(
        h.get_text(" ", strip=True).lower() for h in soup.find_all(["h1", "h2"])
    )
    body_text = " ".join(soup.get_text(" ", strip=True).lower().split())

    for phrase in PLACEHOLDER_PHRASES:
        in_title_or_heading = phrase in title_text or phrase in heading_texts
        in_short_page = phrase in body_text and len(body_text) < 1000
        if in_title_or_heading or in_short_page:
            return True

    return False


def _fetch_with_retry(session: requests.Session, url: str) -> requests.Response:
    """Fetch a URL with retry on transient timeouts, connection errors, or 5xx responses."""
    last_exc: requests.RequestException | None = None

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
            return response
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            last_exc = exc
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF_SECONDS * (attempt + 1))
                continue
            raise

    if last_exc:
        raise last_exc
    raise requests.exceptions.RequestException("Unknown request error")


def check_single_lead(lead: dict[str, Any]) -> dict[str, Any]:
    """Check a single lead's website for live status and errors, returning an updated copy."""
    updated_lead = dict(lead)
    url = normalize_url(lead.get("website"))

    if not url:
        updated_lead["live & error"] = "not live | invalid url"
        return updated_lead

    try:
        with requests.Session() as session:
            try:
                response = _fetch_with_retry(session, url)
            except requests.RequestException as primary_exc:
                # If HTTPS failed with SSL/connection error and original wasn't forced HTTP, try HTTP once
                if url.startswith("https://") and isinstance(
                    primary_exc, (requests.exceptions.SSLError, requests.exceptions.ConnectionError)
                ):
                    http_url = normalize_url(lead.get("website"), scheme_override="http")
                    if http_url and http_url != url:
                        response = _fetch_with_retry(session, http_url)
                    else:
                        raise
                else:
                    raise

            status = response.status_code
            had_redirects = len(response.history) > 0

            if 200 <= status < 300:
                if is_coming_soon_or_placeholder(response.text):
                    status_summary = "not live | coming soon / placeholder"
                else:
                    status_summary = (
                        "live (redirected) | no error" if had_redirects else "live | no error"
                    )
            elif status == 404:
                status_summary = "not live | http 404"
            elif 400 <= status < 500:
                status_summary = f"live with error | http {status}"
            elif 500 <= status < 600:
                status_summary = f"not live | http {status}"
            else:
                status_summary = f"live with error | http {status}"

    except requests.RequestException as exc:
        status_summary = classify_request_exception(exc)

    updated_lead["live & error"] = status_summary
    return updated_lead


def save_json(records: list[dict[str, Any]], output_path: Path = OUTPUT_JSON_PATH) -> None:
    """Persist results to JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def run_error_check(
    input_path: Path = INPUT_JSON_PATH,
    output_path: Path = OUTPUT_JSON_PATH,
) -> list[dict[str, Any]]:
    """Process one lead/URL at a time, store to JSON after each, then move to the next."""
    if not input_path.exists():
        raise FileNotFoundError(f"Input JSON file not found: {input_path}")

    with input_path.open("r", encoding="utf-8") as f:
        leads: list[dict[str, Any]] = json.load(f)

    results: list[dict[str, Any]] = []
    total = len(leads)

    for index, lead in enumerate(leads, start=1):
        processed_lead = check_single_lead(lead)
        results.append(processed_lead)
        save_json(results, output_path)

        print(
            f"[{index}/{total}] {lead.get('title', 'Unknown')} "
            f"({lead.get('website')}) -> {processed_lead['live & error']}"
        )

    return results


if __name__ == "__main__":
    run_error_check()
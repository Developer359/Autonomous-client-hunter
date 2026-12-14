import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

import requests

# Paths anchored cleanly to Tools/Web-scraper
WEB_SCRAPER_DIR = Path(__file__).resolve().parents[1]
DATA_STORE_DIR = WEB_SCRAPER_DIR / "Data-store"
INPUT_JSON_PATH = DATA_STORE_DIR / "lead-extract.json"
OUTPUT_JSON_PATH = DATA_STORE_DIR / "problem-finder-data.json"

REQUEST_TIMEOUT = 10
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


def normalize_url(raw_url: Any) -> str | None:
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

    path = parsed.path or "/"
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", "", ""))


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


def check_single_lead(lead: dict[str, Any]) -> dict[str, Any]:
    """Check a single lead's website for live status and errors, returning an updated copy."""
    updated_lead = dict(lead)
    url = normalize_url(lead.get("website"))

    if not url:
        updated_lead["live & error"] = "not live | invalid url"
        return updated_lead

    try:
        with requests.Session() as session:
            response = session.get(
                url,
                headers=HEADERS,
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True,
            )
            status = response.status_code
            had_redirects = len(response.history) > 0

            if 200 <= status < 300:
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
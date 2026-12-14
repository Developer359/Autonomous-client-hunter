import json
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

import requests

# Paths anchored cleanly to Tools/Web-scraper
WEB_SCRAPER_DIR = Path(__file__).resolve().parents[1]
DATA_STORE_DIR = WEB_SCRAPER_DIR / "Data-store"
TARGET_JSON_PATH = DATA_STORE_DIR / "problem-finder-data.json"

REQUEST_TIMEOUT = 15
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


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


def classify_speed(elapsed_seconds: float) -> str:
    """Classify response time into a clear speed rating."""
    rounded = round(elapsed_seconds, 2)
    if elapsed_seconds < 1.0:
        return f"fast ({rounded:.2f}s)"
    if elapsed_seconds < 3.0:
        return f"moderate ({rounded:.2f}s)"
    return f"slow ({rounded:.2f}s)"


def measure_website_speed(raw_url: Any) -> str:
    """Measure full HTTP request/response time for a live URL and return speed rating."""
    url = normalize_url(raw_url)
    if not url:
        return "error (invalid url)"

    try:
        start = time.perf_counter()
        with requests.Session() as session:
            response = session.get(
                url,
                headers=HEADERS,
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True,
            )
            # Consume body so download timing is included in elapsed measurement
            _ = response.content
        elapsed = time.perf_counter() - start
        return classify_speed(elapsed)
    except requests.exceptions.Timeout:
        return f"slow (timeout > {REQUEST_TIMEOUT}s)"
    except requests.exceptions.RequestException as exc:
        return f"error ({exc.__class__.__name__})"


def save_json(records: list[dict[str, Any]], output_path: Path = TARGET_JSON_PATH) -> None:
    """Write updated records back to problem-finder-data.json."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def run_speed_check(json_path: Path = TARGET_JSON_PATH) -> list[dict[str, Any]]:
    """Read problem-finder-data.json, speed-test live leads one by one, and update the file."""
    if not json_path.exists():
        raise FileNotFoundError(f"Target JSON file not found: {json_path}")

    with json_path.open("r", encoding="utf-8") as f:
        leads: list[dict[str, Any]] = json.load(f)

    updated_leads: list[dict[str, Any]] = []
    total = len(leads)

    for index, lead in enumerate(leads, start=1):
        current_lead = dict(lead)

        if not is_lead_live(current_lead):
            current_lead["speed test"] = None
            status_msg = f"skipped (not live: {current_lead.get('live & error')})"
        else:
            speed_result = measure_website_speed(current_lead.get("website"))
            current_lead["speed test"] = speed_result
            status_msg = f"speed test -> {speed_result}"

        updated_leads.append(current_lead)
        # Write progressively so non-live and tested leads are saved in order
        save_json(updated_leads + leads[index:], json_path)

        print(f"[{index}/{total}] {current_lead.get('title', 'Unknown')} -> {status_msg}")

    return updated_leads


if __name__ == "__main__":
    run_speed_check()
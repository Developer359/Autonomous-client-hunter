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

CONNECT_TIMEOUT = 5
READ_TIMEOUT = 15
REQUEST_TIMEOUT = (CONNECT_TIMEOUT, READ_TIMEOUT)
MEASURED_SAMPLES = 2
RETRY_PAUSE_SECONDS = 0.75

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Cache-Control": "no-cache",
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


def _single_request_time(session: requests.Session, url: str) -> float:
    """Execute one GET request and return total elapsed seconds including body download."""
    start = time.perf_counter()
    response = session.get(
        url,
        headers=HEADERS,
        timeout=REQUEST_TIMEOUT,
        allow_redirects=True,
    )
    _ = response.content
    return time.perf_counter() - start


def measure_website_speed(raw_url: Any) -> str:
    """
    Warm up connection/host, take multiple timed samples, and return the most
    consistent speed classification.
    """
    url = normalize_url(raw_url)
    if not url:
        return "error (invalid url)"

    timings: list[float] = []
    last_error: str | None = None

    try:
        with requests.Session() as session:
            # Warm-up hit helps wake sleeping/cold-start hosts before timing
            try:
                _ = _single_request_time(session, url)
                time.sleep(RETRY_PAUSE_SECONDS)
            except requests.exceptions.Timeout:
                last_error = f"slow (timeout > {READ_TIMEOUT}s)"
            except requests.RequestException as exc:
                last_error = f"error ({exc.__class__.__name__})"

            for attempt in range(MEASURED_SAMPLES):
                try:
                    elapsed = _single_request_time(session, url)
                    timings.append(elapsed)
                    if attempt < MEASURED_SAMPLES - 1:
                        time.sleep(RETRY_PAUSE_SECONDS)
                except requests.exceptions.Timeout:
                    last_error = f"slow (timeout > {READ_TIMEOUT}s)"
                except requests.RequestException as exc:
                    last_error = f"error ({exc.__class__.__name__})"

        if timings:
            # Use fastest measured sample to filter out single-request network spikes
            best_timing = min(timings)
            return classify_speed(best_timing)

        return last_error or "error (unknown)"

    except requests.RequestException as exc:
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
        save_json(updated_leads + leads[index:], json_path)

        print(f"[{index}/{total}] {current_lead.get('title', 'Unknown')} -> {status_msg}")

    return updated_leads


if __name__ == "__main__":
    run_speed_check()
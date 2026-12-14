import json
import re
from pathlib import Path
from typing import Any

WEB_SCRAPER_DIR = Path(__file__).resolve().parent
DATA_STORE_DIR = WEB_SCRAPER_DIR / "Data-store"

EMAIL_JSON_PATH = DATA_STORE_DIR / "email-validation-check.json"
PROBLEM_JSON_PATH = DATA_STORE_DIR / "problem-finder-data.json"
OUTPUT_JSON_PATH = DATA_STORE_DIR / "combine -date.json"


def get_lead_key(lead: dict[str, Any]) -> str | None:
    """Return a consistent unique identifier for matching records across both JSON files."""
    for key_name in ("id", "cid", "google_maps_url", "website"):
        value = lead.get(key_name)
        if value is not None and str(value).strip() != "":
            return f"{key_name}:{str(value).strip()}"
    return None


def build_problem_lookup(problem_records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Index problem-finder records by their unique ID/key for exact matching."""
    lookup: dict[str, dict[str, Any]] = {}
    for record in problem_records:
        lead_key = get_lead_key(record)
        if lead_key:
            lookup[lead_key] = record
    return lookup


def _fallback_health(record: dict[str, Any]) -> str | None:
    """Build combined health string if neither 'website Health' nor 'full problem combine' exists."""
    live_error = record.get("live & error")
    speed = record.get("speed test")
    outdated = record.get("outdated check")
    if not any(v is not None for v in (live_error, speed, outdated)):
        return None

    parts = [str(live_error).strip() if live_error else "unknown"]
    parts.append(f"speed: {str(speed).strip()}" if speed else "speed: skipped")
    parts.append(f"outdated: {str(outdated).strip()}" if outdated else "outdated: skipped")
    return " | ".join(parts)


def _fallback_summary(record: dict[str, Any]) -> str | None:
    """Build problem summary if neither 'Summary' nor 'problem summary' exists."""
    live_error = str(record.get("live & error") or "").strip()
    speed_test = str(record.get("speed test") or "").strip()
    outdated_check = str(record.get("outdated check") or "").strip()
    if not any((live_error, speed_test, outdated_check)):
        return None

    problems: list[str] = []
    lower_live = live_error.lower()
    if lower_live.startswith("not live"):
        reason = live_error.split("|", 1)[1].strip() if "|" in live_error else "not live"
        problems.append(f"not live ({reason})")
    elif "error" in lower_live and "no error" not in lower_live:
        problems.append(live_error.split("|", 1)[1].strip() if "|" in live_error else live_error)

    if speed_test.lower().startswith("slow"):
        match = re.search(r"\(([^)]+)\)", speed_test)
        timing = match.group(1) if match else ""
        problems.append(f"slow website ({timing})" if timing else "slow website")
    elif speed_test.lower().startswith("error"):
        problems.append(f"speed check {speed_test}")

    if outdated_check.lower().startswith("outdated"):
        details = outdated_check.split("|", 1)[1].strip() if "|" in outdated_check else "outdated website"
        problems.append(f"outdated ({details})")

    return " | ".join(problems) if problems else "no issues"


def extract_health_and_summary(record: dict[str, Any]) -> tuple[Any, Any]:
    """Read 'website Health'/'Summary' (or lowercase equivalents) cleanly from a problem record."""
    health = record.get("website Health")
    if health is None:
        health = record.get("full problem combine")
    if health is None:
        health = _fallback_health(record)

    summary = record.get("Summary")
    if summary is None:
        summary = record.get("problem summary")
    if summary is None:
        summary = _fallback_summary(record)

    return health, summary


def save_json(records: list[dict[str, Any]], output_path: Path = OUTPUT_JSON_PATH) -> None:
    """Persist combined records to JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def run_combine(
    email_path: Path = EMAIL_JSON_PATH,
    problem_path: Path = PROBLEM_JSON_PATH,
    output_path: Path = OUTPUT_JSON_PATH,
) -> list[dict[str, Any]]:
    """Merge email-validation-check.json with problem-finder-data.json matched by lead ID."""
    if not email_path.exists():
        raise FileNotFoundError(f"Email validation JSON not found: {email_path}")
    if not problem_path.exists():
        raise FileNotFoundError(f"Problem finder JSON not found: {problem_path}")

    with email_path.open("r", encoding="utf-8") as f:
        email_leads: list[dict[str, Any]] = json.load(f)

    with problem_path.open("r", encoding="utf-8") as f:
        problem_leads: list[dict[str, Any]] = json.load(f)

    problem_lookup = build_problem_lookup(problem_leads)
    combined_records: list[dict[str, Any]] = []
    matched_count = 0

    for index, lead in enumerate(email_leads, start=1):
        merged_lead = dict(lead)
        lead_key = get_lead_key(lead)
        matched_problem = problem_lookup.get(lead_key) if lead_key else None

        if matched_problem:
            matched_count += 1
            health, summary = extract_health_and_summary(matched_problem)
            merged_lead["website health"] = health
            merged_lead["problem summary"] = summary
        else:
            merged_lead["website health"] = None
            merged_lead["problem summary"] = None

        combined_records.append(merged_lead)
        save_json(combined_records, output_path)

        print(
            f"[{index}/{len(email_leads)}] {merged_lead.get('title', 'Unknown')} "
            f"-> matched: {bool(matched_problem)} | summary: {merged_lead['problem summary']}"
        )

    print(
        f"\nCombined {len(combined_records)} leads "
        f"({matched_count} matched by ID) -> {output_path}"
    )
    return combined_records


if __name__ == "__main__":
    run_combine()
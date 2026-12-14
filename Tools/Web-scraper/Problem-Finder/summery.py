import json
import re
from pathlib import Path
from typing import Any

# Paths anchored cleanly to Tools/Web-scraper
WEB_SCRAPER_DIR = Path(__file__).resolve().parents[1]
DATA_STORE_DIR = WEB_SCRAPER_DIR / "Data-store"
TARGET_JSON_PATH = DATA_STORE_DIR / "problem-finder-data.json"


def build_full_combine(lead: dict[str, Any]) -> str:
    """Combine 'live & error', 'speed test', and 'outdated check' into a single string."""
    live_error = str(lead.get("live & error") or "unknown").strip()
    speed_test = lead.get("speed test")
    outdated_check = lead.get("outdated check")

    speed_part = f"speed: {str(speed_test).strip()}" if speed_test else "speed: skipped"
    outdated_part = (
        f"outdated: {str(outdated_check).strip()}" if outdated_check else "outdated: skipped"
    )

    return f"{live_error} | {speed_part} | {outdated_part}"


def build_problem_summary(lead: dict[str, Any]) -> str:
    """Extract only actual errors/problems into a concise summary string."""
    live_error = str(lead.get("live & error") or "").strip()
    speed_test = str(lead.get("speed test") or "").strip()
    outdated_check = str(lead.get("outdated check") or "").strip()

    problems: list[str] = []

    # 1. Live / HTTP / network errors
    lower_live = live_error.lower()
    if lower_live.startswith("not live"):
        if "|" in live_error:
            reason = live_error.split("|", 1)[1].strip()
            problems.append(f"not live ({reason})")
        else:
            problems.append("not live")
    elif "error" in lower_live and "no error" not in lower_live:
        if "|" in live_error:
            reason = live_error.split("|", 1)[1].strip()
            problems.append(reason)
        else:
            problems.append(live_error)

    # 2. Speed issues (slow or error)
    lower_speed = speed_test.lower()
    if lower_speed.startswith("slow"):
        match = re.search(r"\(([^)]+)\)", speed_test)
        timing = match.group(1) if match else ""
        problems.append(f"slow website ({timing})" if timing else "slow website")
    elif lower_speed.startswith("error"):
        problems.append(f"speed check {speed_test}")

    # 3. Outdated website signals
    lower_outdated = outdated_check.lower()
    if lower_outdated.startswith("outdated"):
        if "|" in outdated_check:
            details = outdated_check.split("|", 1)[1].strip()
            problems.append(f"outdated ({details})")
        else:
            problems.append("outdated website")
    elif lower_outdated.startswith("not checked"):
        problems.append(outdated_check)

    return " | ".join(problems) if problems else "no issues"


def save_json(records: list[dict[str, Any]], output_path: Path = TARGET_JSON_PATH) -> None:
    """Write updated records back to problem-finder-data.json."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def run_summary_builder(json_path: Path = TARGET_JSON_PATH) -> list[dict[str, Any]]:
    """Read problem-finder-data.json one lead at a time, add combined + summary fields, and save."""
    if not json_path.exists():
        raise FileNotFoundError(f"Target JSON file not found: {json_path}")

    with json_path.open("r", encoding="utf-8") as f:
        leads: list[dict[str, Any]] = json.load(f)

    updated_leads: list[dict[str, Any]] = []
    total = len(leads)

    for index, lead in enumerate(leads, start=1):
        current_lead = dict(lead)
        current_lead["website Health"] = build_full_combine(current_lead)
        current_lead["Summary"] = build_problem_summary(current_lead)

        updated_leads.append(current_lead)
        save_json(updated_leads + leads[index:], json_path)

        print(
            f"[{index}/{total}] {current_lead.get('title', 'Unknown')} "
            f"-> summary: {current_lead['Summary']}"
        )

    return updated_leads


if __name__ == "__main__":
    run_summary_builder()
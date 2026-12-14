import json
from pathlib import Path
from typing import Any

# Paths anchored cleanly to Tools/Web-scraper
WEB_SCRAPER_DIR = Path(__file__).resolve().parents[1]
DATA_STORE_DIR = WEB_SCRAPER_DIR / "Data-store"

INPUT_JSON_PATH = DATA_STORE_DIR / "combine -date.json"
OUTPUT_JSON_PATH = DATA_STORE_DIR / "rerank.json"

MISSING_OR_INVALID_EMAIL_PENALTY = 5


def has_missing_or_invalid_email(email_value: Any) -> bool:
    """Return True if email is null/empty or marked as 'invalid email'."""
    if email_value is None:
        return True

    cleaned = str(email_value).strip().lower()
    if not cleaned or cleaned in {"null", "none", "n/a", "invalid email"}:
        return True

    return False


def _parse_numeric_score(raw_score: Any) -> int | float:
    """Safely convert total_score into a number, defaulting to 0 if missing/unparseable."""
    if raw_score is None or isinstance(raw_score, bool):
        return 0
    if isinstance(raw_score, (int, float)):
        return raw_score
    try:
        text = str(raw_score).strip()
        return int(text) if text.isdigit() else float(text)
    except ValueError:
        return 0


def rerank_single_lead(lead: dict[str, Any]) -> dict[str, Any]:
    """Apply email penalty to total_score and return an updated copy of the lead."""
    updated_lead = dict(lead)
    base_score = _parse_numeric_score(updated_lead.get("total_score"))

    if has_missing_or_invalid_email(updated_lead.get("email")):
        new_score = max(0, base_score - MISSING_OR_INVALID_EMAIL_PENALTY)
    else:
        new_score = base_score

    updated_lead["total_score"] = new_score
    return updated_lead


def save_json(records: list[dict[str, Any]], output_path: Path = OUTPUT_JSON_PATH) -> None:
    """Write reranked lead records to JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def run_rerank(
    input_path: Path = INPUT_JSON_PATH,
    output_path: Path = OUTPUT_JSON_PATH,
) -> list[dict[str, Any]]:
    """Read combine -date.json, update total_score based on email validity, sort, and save."""
    if not input_path.exists():
        raise FileNotFoundError(f"Combined JSON file not found: {input_path}")

    with input_path.open("r", encoding="utf-8") as f:
        leads: list[dict[str, Any]] = json.load(f)

    reranked_leads = [rerank_single_lead(lead) for lead in leads]
    reranked_leads.sort(key=lambda item: _parse_numeric_score(item.get("total_score")), reverse=True)

    save_json(reranked_leads, output_path)

    for rank, lead in enumerate(reranked_leads, start=1):
        print(
            f"#{rank} | {lead.get('title', 'Unknown')} | "
            f"email: {lead.get('email')} | total_score: {lead.get('total_score')}"
        )

    print(f"\nSaved {len(reranked_leads)} reranked leads -> {output_path}")
    return reranked_leads


if __name__ == "__main__":
    run_rerank()
import json
import math
from pathlib import Path
from typing import Any

# Paths anchored cleanly to Tools/Web-scraper
WEB_SCRAPER_DIR = Path(__file__).resolve().parents[1]
DATA_STORE_DIR = WEB_SCRAPER_DIR / "Data-store"
RERANK_JSON_PATH = DATA_STORE_DIR / "rerank.json"

MIN_SCORE_THRESHOLD = 70


def parse_score(raw_score: Any) -> float:
    """Safely parse total_score into a finite number; unparseable/missing values become 0.0."""
    if raw_score is None or isinstance(raw_score, bool):
        return 0.0

    if isinstance(raw_score, (int, float)):
        value = float(raw_score)
        return value if math.isfinite(value) else 0.0

    text = str(raw_score).strip()
    if not text:
        return 0.0

    try:
        value = float(text)
        return value if math.isfinite(value) else 0.0
    except ValueError:
        return 0.0


def should_keep_lead(lead: dict[str, Any], threshold: float = MIN_SCORE_THRESHOLD) -> bool:
    """Return True if the lead's total_score is greater than or equal to the threshold."""
    score = parse_score(lead.get("total_score"))
    return score >= threshold


def save_json(records: list[dict[str, Any]], output_path: Path = RERANK_JSON_PATH) -> None:
    """Write remaining leads back to rerank.json."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def run_eliminate(
    json_path: Path = RERANK_JSON_PATH,
    threshold: float = MIN_SCORE_THRESHOLD,
) -> list[dict[str, Any]]:
    """Read rerank.json, eliminate leads with total_score < threshold, and update rerank.json."""
    if not json_path.exists():
        raise FileNotFoundError(f"Rerank JSON file not found: {json_path}")

    with json_path.open("r", encoding="utf-8") as f:
        leads: list[dict[str, Any]] = json.load(f)

    if not isinstance(leads, list):
        raise ValueError(f"Expected a JSON list in {json_path}, got {type(leads).__name__}")

    kept_leads: list[dict[str, Any]] = []
    eliminated_count = 0

    for lead in leads:
        score = parse_score(lead.get("total_score"))
        title = lead.get("title", "Unknown")

        if score >= threshold:
            kept_leads.append(lead)
            print(f"[KEPT]       {title} | total_score: {score}")
        else:
            eliminated_count += 1
            print(f"[ELIMINATED] {title} | total_score: {score} (< {threshold})")

    save_json(kept_leads, json_path)

    print(
        f"\nElimination complete: kept {len(kept_leads)}, "
        f"eliminated {eliminated_count} -> updated {json_path}"
    )
    return kept_leads


if __name__ == "__main__":
    run_eliminate()
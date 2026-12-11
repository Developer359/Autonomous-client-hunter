import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = BASE_DIR / "Data-store" / "googlemap.json"
OUTPUT_FILE = BASE_DIR / "Data-store" / "review_scored_leads.json"


def score_review_count(reviews: int) -> int:
    if reviews < 50:
        return 0
    if 50 < reviews <= 100:
        return 20
    if 100 < reviews <= 200:
        return 30
    if 200 < reviews <= 300:
        return 40
    if 300 < reviews < 400:
        return 35
    if reviews > 400:
        return 50
    return 0


def run_review_check() -> None:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

    results = raw_data.get("results", [])
    scored_leads = []

    for lead in results:
        reviews = lead.get("rating_count") or 0
        review_score = score_review_count(reviews)

        scored_lead = {
            **lead,
            "review_score_50": review_score,
        }
        scored_leads.append(scored_lead)
        print(f"{lead.get('title')} | reviews: {reviews} | review_score: {review_score}/50")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(scored_leads, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(scored_leads)} leads to {OUTPUT_FILE}")


if __name__ == "__main__":
    run_review_check()
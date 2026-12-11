import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = BASE_DIR / "Data-store" / "review_scored_leads.json"
OUTPUT_FILE = BASE_DIR / "Data-store" / "rating_scored_leads.json"


def score_rating(rating: float) -> int:
    if rating >= 4.7:
        return 40
    if rating >= 4.5:
        return 35
    if rating >= 4.0:
        return 30
    if rating >= 3.5:
        return 15
    return 0


def run_rating_check() -> None:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        leads = json.load(f)

    scored_leads = []

    for lead in leads:
        rating = float(lead.get("rating") or 0.0)
        rating_score = score_rating(rating)

        scored_lead = {
            **lead,
            "rating_score_40": rating_score,
        }
        scored_leads.append(scored_lead)
        print(f"{lead.get('title')} | rating: {rating} | rating_score: {rating_score}/40")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(scored_leads, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(scored_leads)} leads to {OUTPUT_FILE}")


if __name__ == "__main__":
    run_rating_check()
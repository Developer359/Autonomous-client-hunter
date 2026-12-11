import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = BASE_DIR / "Data-store" / "profile_scored_leads.json"
OUTPUT_FILE = BASE_DIR / "Data-store" / "total_scored_leads.json"


def calculate_total_score(lead: dict) -> int:
    review_score = int(lead.get("review_score_50") or 0)
    rating_score = int(lead.get("rating_score_40") or 0)
    profile_score = int(lead.get("profile_score_10") or 0)
    return review_score + rating_score + profile_score


def run_combine_score() -> None:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        leads = json.load(f)

    combined_leads = []

    for lead in leads:
        total_score = calculate_total_score(lead)

        scored_lead = {
            **lead,
            "total_score_100": total_score,
        }
        combined_leads.append(scored_lead)
        print(
            f"{lead.get('title')} | total_score: {total_score}/100 "
            f"(rev:{lead.get('review_score_50', 0)} + rat:{lead.get('rating_score_40', 0)} + prof:{lead.get('profile_score_10', 0)})"
        )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(combined_leads, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(combined_leads)} leads to {OUTPUT_FILE}")


if __name__ == "__main__":
    run_combine_score()
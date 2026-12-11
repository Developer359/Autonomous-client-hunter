import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = BASE_DIR / "Data-store" / "total_scored_leads.json"
OUTPUT_FILE = BASE_DIR / "Data-store" / "qualified_leads.json"

MIN_TOTAL_SCORE = 70


def run_eliminate_leads() -> None:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        leads = json.load(f)

    qualified_leads = []
    eliminated_count = 0

    for lead in leads:
        total_score = float(lead.get("total_score_100") or 0)
        if total_score >= MIN_TOTAL_SCORE:
            qualified_leads.append(lead)
            print(f"KEPT       | {lead.get('title')} | total_score: {total_score}/100")
        else:
            eliminated_count += 1
            print(f"ELIMINATED | {lead.get('title')} | total_score: {total_score}/100")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(qualified_leads, f, indent=2, ensure_ascii=False)

    print(
        f"Total input: {len(leads)} | Kept (>= {MIN_TOTAL_SCORE}): {len(qualified_leads)} "
        f"| Eliminated: {eliminated_count} | Saved to {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    run_eliminate_leads()
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = BASE_DIR / "Data-store" / "rating_scored_leads.json"
OUTPUT_FILE = BASE_DIR / "Data-store" / "profile_scored_leads.json"


def has_value(val) -> bool:
    if val is None:
        return False
    return bool(str(val).strip())


def score_profile(lead: dict) -> int:
    phone = lead.get("phone_number") or lead.get("international_phone_number")
    website = lead.get("website")

    score = 0
    if has_value(phone):
        score += 5
    if has_value(website):
        score += 5
    return score


def run_profile_check() -> None:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        leads = json.load(f)

    scored_leads = []

    for lead in leads:
        profile_score = score_profile(lead)

        scored_lead = {
            **lead,
            "profile_score_10": profile_score,
        }
        scored_leads.append(scored_lead)
        print(
            f"{lead.get('title')} | phone: {'yes' if has_value(lead.get('phone_number') or lead.get('international_phone_number')) else 'no'} "
            f"| website: {'yes' if has_value(lead.get('website')) else 'no'} | profile_score: {profile_score}/10"
        )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(scored_leads, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(scored_leads)} leads to {OUTPUT_FILE}")


if __name__ == "__main__":
    run_profile_check()
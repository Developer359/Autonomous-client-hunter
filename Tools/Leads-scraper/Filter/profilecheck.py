import json
from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = BASE_DIR / "Data-store" / "rating_scored_leads.json"
OUTPUT_FILE = BASE_DIR / "Data-store" / "profile_scored_leads.json"

SOCIAL_DOMAINS = (
    "instagram.com",
    "facebook.com",
    "fb.com",
    "tiktok.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "youtube.com",
    "youtu.be",
    "snapchat.com",
    "threads.net",
    "pinterest.com",
)


def has_value(val) -> bool:
    if val is None:
        return False
    return bool(str(val).strip())


def is_social_media_url(url: str) -> bool:
    cleaned = url.strip().lower()
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"
    host = (urlparse(cleaned).hostname or "").removeprefix("www.")
    return any(host == domain or host.endswith(f".{domain}") for domain in SOCIAL_DOMAINS)


def clean_website(website) -> str | None:
    if not has_value(website):
        return None
    url_str = str(website).strip()
    if is_social_media_url(url_str):
        return None
    return url_str


def score_profile(lead: dict, cleaned_website: str | None) -> int:
    phone = lead.get("phone_number") or lead.get("international_phone_number")

    score = 0
    if has_value(phone):
        score += 5
    if cleaned_website is not None:
        score += 5
    return score


def run_profile_check() -> None:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        leads = json.load(f)

    scored_leads = []

    for lead in leads:
        raw_website = lead.get("website")
        cleaned_website = clean_website(raw_website)
        was_social = has_value(raw_website) and cleaned_website is None
        profile_score = score_profile(lead, cleaned_website)

        scored_lead = {
            **lead,
            "website": cleaned_website,
            "profile_score_10": profile_score,
        }
        scored_leads.append(scored_lead)

        phone_status = (
            "yes"
            if has_value(lead.get("phone_number") or lead.get("international_phone_number"))
            else "no"
        )
        site_status = (
            "social->null"
            if was_social
            else ("yes" if cleaned_website is not None else "no")
        )
        print(
            f"{lead.get('title')} | phone: {phone_status} "
            f"| website: {site_status} | profile_score: {profile_score}/10"
        )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(scored_leads, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(scored_leads)} leads to {OUTPUT_FILE}")


if __name__ == "__main__":
    run_profile_check()
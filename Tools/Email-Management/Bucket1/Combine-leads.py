import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "Data-store"
EMAIL_FILE = DATA_DIR / "Email-leads.json"
WHATSAPP_FILE = DATA_DIR / "whattsapp-leads.json"
OUTPUT_FILE = DATA_DIR / "Combine-leads.json"

REMOVE_KEYS = (
    "channel",
    "whatsapp_template",
    "whattsapp_template",
    "Whattsapp-Message",
    "email_template",
    "email_followup_template",
)


def load_leads(path: Path) -> list[dict]:
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict):
        for key in ("leads", "data", "items", "results"):
            if isinstance(raw.get(key), list):
                return [item for item in raw[key] if isinstance(item, dict)]
    return []


def lead_key(lead: dict) -> str:
    for field in ("cid", "google_maps_url", "email", "phone_number", "title"):
        val = lead.get(field)
        if isinstance(val, str) and val.strip():
            return f"{field}:{val.strip().lower()}"
    return json.dumps(lead, sort_keys=True)


def get_whatsapp_template(lead: dict) -> str | None:
    for key in ("Whatsapp-Message", "Whattsapp-Message", "whatsapp_template", "whattsapp_template"):
        val = lead.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def normalize_lead(lead: dict, source: str) -> dict:
    item = dict(lead)
    email_val = item.get("email")
    has_email = isinstance(email_val, str) and email_val.strip() != ""

    email_template = item.get("Email-Message") or item.get("email_template")
    followup_template = item.get("Followup-Message") or item.get("email_followup_template")
    whatsapp_template = get_whatsapp_template(lead)

    if source == "whatsapp" and not has_email:
        item["Email-Message"] = "No Email"
        item["Followup-Message"] = "No Email"
        item["Whatsapp-Message"] = whatsapp_template or "Whatsapp/Template-2"
    else:
        item["Email-Message"] = email_template or ("Email/Template-2" if has_email else None)
        item["Followup-Message"] = followup_template or ("Followup/Template-2" if has_email else None)
        if whatsapp_template:
            item["Whatsapp-Message"] = whatsapp_template

    for key in REMOVE_KEYS:
        item.pop(key, None)

    return item


def main() -> None:
    email_leads = load_leads(EMAIL_FILE)
    whatsapp_leads = load_leads(WHATSAPP_FILE)

    combined: dict[str, dict] = {}
    email_count = 0
    whatsapp_added = 0

    for lead in email_leads:
        norm = normalize_lead(lead, "email")
        combined[lead_key(norm)] = norm
        email_count += 1

    for lead in whatsapp_leads:
        norm = normalize_lead(lead, "whatsapp")
        key = lead_key(norm)
        if key in combined:
            existing = combined[key]
            if norm.get("Whatsapp-Message"):
                existing["Whatsapp-Message"] = norm["Whatsapp-Message"]
            for k, v in norm.items():
                if existing.get(k) in (None, "") and v not in (None, ""):
                    existing[k] = v
            for rk in REMOVE_KEYS:
                existing.pop(rk, None)
        else:
            combined[key] = norm
            whatsapp_added += 1

    result = list(combined.values())
    OUTPUT_FILE.write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(
        f"Combined {len(result)} leads -> "
        f"Email source: {email_count}, WhatsApp-only added: {whatsapp_added}"
    )


if __name__ == "__main__":
    main()

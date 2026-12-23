import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "Data-store"

INPUT_FILE = DATA_DIR / "bucket1-lead.json"
OUTPUT_FILE = DATA_DIR / "whattsapp-leads.json"

EMAIL_KEYS = ("email", "emails", "mail", "email_address")
PHONE_KEYS = ("whatsapp", "phone", "phone_number", "mobile", "contact", "number")


def has_email(lead: dict) -> bool:
    for key in EMAIL_KEYS:
        val = lead.get(key)
        if isinstance(val, list) and any(str(x).strip() for x in val):
            return True
        if isinstance(val, str) and val.strip():
            return True
    return False


def has_whatsapp_or_phone(lead: dict) -> bool:
    for key in PHONE_KEYS:
        val = lead.get(key)
        if isinstance(val, list) and any(str(x).strip() for x in val):
            return True
        if isinstance(val, str) and val.strip():
            return True
    return False


def extract_leads(data) -> list[dict]:
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for key in ("leads", "data", "items", "results"):
            if isinstance(data.get(key), list):
                return [x for x in data[key] if isinstance(x, dict)]
    return []


def main() -> None:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    raw = json.loads(INPUT_FILE.read_text(encoding="utf-8"))
    leads = extract_leads(raw)

    whatsapp_leads = [
        lead for lead in leads
        if not has_email(lead) and has_whatsapp_or_phone(lead)
    ]

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(
        json.dumps(whatsapp_leads, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"Total leads: {len(leads)} | WhatsApp-only saved: {len(whatsapp_leads)} -> {OUTPUT_FILE}")


if __name__ == "__main__":
    main()

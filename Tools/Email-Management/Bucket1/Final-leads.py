import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "Data-store"
INPUT_FILE = DATA_DIR / "Combine-leads.json"
OUTPUT_FILE = DATA_DIR / "Final-leads.json"

ALLOWED_STATUSES = {
    "pending",
    "email-sent",
    "followup-sent",
    "whatsapp-sent",
}


def load_leads(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict):
        for key in ("leads", "data", "items", "results"):
            if isinstance(raw.get(key), list):
                return [item for item in raw[key] if isinstance(item, dict)]
    raise ValueError("Unsupported JSON structure in Combine-leads.json")


def has_email(lead: dict) -> bool:
    val = lead.get("email")
    return isinstance(val, str) and val.strip() != ""


def has_phone(lead: dict) -> bool:
    val = lead.get("phone_number")
    return isinstance(val, str) and val.strip() != ""


def build_channels(lead: dict) -> list[str]:
    if has_email(lead):
        channels = ["Email", "Followup"]
        if has_phone(lead):
            channels.append("whatsapp")
        return channels
    return ["whatsapp_only"]


def resolve_status(lead: dict) -> str:
    existing = lead.get("status")
    if isinstance(existing, str):
        normalized = existing.strip().lower()
        if normalized in ALLOWED_STATUSES:
            return normalized
    return "pending"


def main() -> None:
    leads = load_leads(INPUT_FILE)
    final_leads = []

    counts = {
        "Email": 0,
        "Followup": 0,
        "whatsapp": 0,
        "whatsapp_only": 0,
    }

    for lead in leads:
        item = dict(lead)
        item.pop("id", None)

        channels = build_channels(item)
        item["channel"] = channels
        item["status"] = resolve_status(item)

        for ch in channels:
            counts[ch] += 1

        final_leads.append(item)

    OUTPUT_FILE.write_text(
        json.dumps(final_leads, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(
        f"Saved {len(final_leads)} final leads -> "
        f"Email: {counts['Email']}, Followup: {counts['Followup']}, "
        f"whatsapp: {counts['whatsapp']}, whatsapp_only: {counts['whatsapp_only']}"
    )


if __name__ == "__main__":
    main()

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "Data-store"
INPUT_FILE = DATA_DIR / "Combine-leads.json"
OUTPUT_FILE = DATA_DIR / "Final-leads.json"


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


def main() -> None:
    leads = load_leads(INPUT_FILE)
    final_leads = []

    email_count = 0
    whatsapp_only_count = 0

    for lead in leads:
        item = dict(lead)
        item.pop("id", None)

        if has_email(item):
            item["channel"] = "Email"
            email_count += 1
        else:
            item["channel"] = "whatsapp_only"
            whatsapp_only_count += 1

        item["status"] = "pending"
        final_leads.append(item)

    OUTPUT_FILE.write_text(
        json.dumps(final_leads, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(
        f"Saved {len(final_leads)} final leads -> "
        f"Email: {email_count}, whatsapp_only: {whatsapp_only_count}"
    )


if __name__ == "__main__":
    main()

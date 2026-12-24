import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "Data-store" / "bucket1-lead.json"
OUTPUT_FILE = BASE_DIR / "Data-store" / "whattsapp-leads.json"


def pick_template(lead: dict) -> str:
    text = str(lead.get("summery") or "").strip().lower()

    if "no website" in text:
        return "Whatsapp/Template-1"

    if any(k in text for k in ("slow", "outdated")):
        return "Whatsapp/Template-2"

    return "Whatsapp/Template-3"


def extract_leads(raw: object) -> tuple[list, str | None]:
    if isinstance(raw, list):
        return raw, None
    if isinstance(raw, dict):
        wrapper_key = next(
            (k for k in ("leads", "data", "items", "results") if isinstance(raw.get(k), list)),
            None,
        )
        if wrapper_key is not None:
            return raw[wrapper_key], wrapper_key
    raise ValueError("Unsupported JSON structure in bucket1-lead.json")


def main() -> None:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"File not found: {INPUT_FILE}")

    raw = json.loads(INPUT_FILE.read_text(encoding="utf-8"))
    leads, wrapper = extract_leads(raw)

    counts = {
        "Whatsapp/Template-1": 0,
        "Whatsapp/Template-2": 0,
        "Whatsapp/Template-3": 0,
    }

    tagged_leads = []
    for lead in leads:
        if not isinstance(lead, dict):
            continue
        updated = dict(lead)
        template = pick_template(updated)
        updated["whatsapp_template"] = template
        counts[template] += 1
        tagged_leads.append(updated)

    output = tagged_leads if wrapper is None else {**raw, wrapper: tagged_leads}
    OUTPUT_FILE.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(
        f"Saved {len(tagged_leads)} WhatsApp leads -> "
        f"W1: {counts['Whatsapp/Template-1']}, "
        f"W2: {counts['Whatsapp/Template-2']}, "
        f"W3: {counts['Whatsapp/Template-3']}"
    )


if __name__ == "__main__":
    main()

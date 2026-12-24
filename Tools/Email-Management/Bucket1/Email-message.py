import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "Data-store" / "Email-leads.json"


def pick_template(lead: dict) -> str:
    text = str(lead.get("summery") or "").strip().lower()

    if "no website" in text:
        return "Email/Template-1"

    if any(k in text for k in ("slow", "outdated")):
        return "Email/Template-2"

    return "Email/Template-3"


def main() -> None:
    if not DATA_FILE.exists():
        raise FileNotFoundError(f"File not found: {DATA_FILE}")

    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))

    if isinstance(raw, list):
        leads = raw
        wrapper = None
    elif isinstance(raw, dict):
        wrapper_key = next(
            (k for k in ("leads", "data", "items", "results") if isinstance(raw.get(k), list)),
            None,
        )
        if wrapper_key is None:
            raise ValueError("Unsupported JSON structure in Email-leads.json")
        leads = raw[wrapper_key]
        wrapper = wrapper_key
    else:
        raise ValueError("Unsupported JSON root type")

    counts = {"Email/Template-1": 0, "Email/Template-2": 0, "Email/Template-3": 0}

    for lead in leads:
        if not isinstance(lead, dict):
            continue
        template = pick_template(lead)
        lead["email_template"] = template
        counts[template] += 1

    output = raw if wrapper is None else {**raw, wrapper: leads}
    DATA_FILE.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(
        f"Updated {len(leads)} leads -> "
        f"T1: {counts['Email/Template-1']}, "
        f"T2: {counts['Email/Template-2']}, "
        f"T3: {counts['Email/Template-3']}"
    )


if __name__ == "__main__":
    main()

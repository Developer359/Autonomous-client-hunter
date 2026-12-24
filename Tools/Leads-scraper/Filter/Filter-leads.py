import json
import re
import unicodedata
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "Data-store"
QUALIFIED_FILE = DATA_DIR / "qualified_leads.json"
GOOGLEMAP_FILE = DATA_DIR / "googlemap.json"

CITY_SUFFIXES = (
    "islamabad",
    "karachi",
    "lahore",
    "faisalabad",
    "rawalpindi",
    "multan",
    "peshawar",
    "pakistan",
    "branch",
)


def load_leads(path: Path) -> tuple[list[dict], dict | None, str | None]:
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)], None, None

    if isinstance(raw, dict):
        for key in ("leads", "data", "items", "results"):
            if isinstance(raw.get(key), list):
                items = [item for item in raw[key] if isinstance(item, dict)]
                return items, raw, key

    raise ValueError("Unsupported JSON structure in qualified_leads.json")


def save_leads(
    path: Path,
    leads: list[dict],
    wrapper: dict | None,
    wrapper_key: str | None,
) -> None:
    if wrapper is not None and wrapper_key is not None:
        wrapper[wrapper_key] = leads
        payload = wrapper
    else:
        payload = leads

    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def load_googlemap_location(path: Path) -> str | None:
    if not path.exists():
        return None

    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        request_obj = raw.get("request")
        if isinstance(request_obj, dict):
            loc = request_obj.get("location")
            if isinstance(loc, str) and loc.strip():
                return loc.strip()
        loc = raw.get("location")
        if isinstance(loc, str) and loc.strip():
            return loc.strip()
    return None


def extract_business_name(title: str) -> str:
    if not title:
        return ""

    text = unicodedata.normalize("NFKC", title).strip()
    text = re.split(r"[|\-–—,•]|(?:\s+by\s+)", text, maxsplit=1, flags=re.I)[0]
    text = re.sub(r"[^\w\s&.'()/]", " ", text)
    text = re.sub(r"^\s*#\s*", "", text)
    text = re.sub(r"\s+", " ", text).strip()

    words = text.split()
    while words and words[-1].lower().strip(".,") in CITY_SUFFIXES:
        words.pop()

    return " ".join(words)


def main() -> None:
    leads, wrapper, wrapper_key = load_leads(QUALIFIED_FILE)
    map_location = load_googlemap_location(GOOGLEMAP_FILE)

    updated_leads = []
    for lead in leads:
        item = dict(lead)
        title = item.get("title", "")
        item["business_name"] = extract_business_name(title if isinstance(title, str) else "")
        if map_location is not None:
            item["location"] = map_location
        updated_leads.append(item)

    save_leads(QUALIFIED_FILE, updated_leads, wrapper, wrapper_key)
    print(
        f"Updated {len(updated_leads)} leads with business_name & location "
        f"({map_location or 'no googlemap location'}) -> {QUALIFIED_FILE}"
    )


if __name__ == "__main__":
    main()

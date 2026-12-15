import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
BUCKET_2_FILE = BASE_DIR.parent / "Data-store" / "Bukets" / "buket2.json"


def parse_score(value: object) -> float:
    """Safely parse total_score so top scores rank first."""
    if value is None or isinstance(value, bool):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def load_bucket_data(file_path: Path) -> tuple[dict | None, list[dict]]:
    """Load leads from buket2.json whether wrapped in an object or stored as a list."""
    if not file_path.exists():
        raise FileNotFoundError(f"Bucket file not found: {file_path}")

    with file_path.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    if isinstance(raw, list):
        return None, [row for row in raw if isinstance(row, dict)]

    if isinstance(raw, dict) and isinstance(raw.get("leads"), list):
        return raw, [row for row in raw["leads"] if isinstance(row, dict)]

    raise ValueError(f"Unsupported JSON structure in {file_path}")


def save_bucket_data(file_path: Path, wrapper: dict | None, leads: list[dict]) -> None:
    """Write ranked bucket 2 leads safely back to buket2.json."""
    file_path.parent.mkdir(parents=True, exist_ok=True)

    if wrapper is not None:
        payload = dict(wrapper)
        payload["updated_at"] = datetime.now(timezone.utc).isoformat()
        payload["total_leads"] = len(leads)
        payload["leads"] = leads
    else:
        payload = leads

    temp_path = file_path.with_suffix(".json.tmp")
    with temp_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    temp_path.replace(file_path)


def main() -> None:
    try:
        wrapper, leads = load_bucket_data(BUCKET_2_FILE)

        ranked_leads = sorted(
            [dict(lead) for lead in leads],
            key=lambda row: parse_score(row.get("total_score")),
            reverse=True,
        )

        save_bucket_data(BUCKET_2_FILE, wrapper, ranked_leads)
        print(f"Ranked {len(ranked_leads)} leads (top to low) and updated {BUCKET_2_FILE}")
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

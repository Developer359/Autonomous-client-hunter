import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
BUCKETS_DIR = BASE_DIR.parent / "Data-store" / "Bukets"
BUCKET_2_FILE = BUCKETS_DIR / "buket2.json"
BUCKET_3_FILE = BUCKETS_DIR / "buket3.json"
TOP_SCORE_THRESHOLD = 90.0


def parse_score(value: object) -> float:
    """Safely parse total_score so top scores rank first."""
    if value is None or isinstance(value, bool):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def load_bucket_data(file_path: Path) -> tuple[dict | None, list[dict]]:
    """Load leads from a bucket JSON file whether wrapped in an object or stored as a list."""
    if not file_path.exists():
        raise FileNotFoundError(f"Bucket file not found: {file_path}")

    with file_path.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    if isinstance(raw, list):
        return None, [row for row in raw if isinstance(row, dict)]

    if isinstance(raw, dict) and isinstance(raw.get("leads"), list):
        return raw, [row for row in raw["leads"] if isinstance(row, dict)]

    raise ValueError(f"Unsupported JSON structure in {file_path}")


def save_bucket_data(
    file_path: Path,
    wrapper: dict | None,
    leads: list[dict],
    extra_meta: dict | None = None,
) -> None:
    """Write bucket leads safely using an atomic temp-file swap."""
    file_path.parent.mkdir(parents=True, exist_ok=True)

    if wrapper is not None:
        payload = dict(wrapper)
        if extra_meta:
            payload.update(extra_meta)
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

        top_leads: list[dict] = []
        remaining_bucket_2: list[dict] = []

        for lead in leads:
            lead_copy = dict(lead)
            if parse_score(lead_copy.get("total_score")) >= TOP_SCORE_THRESHOLD:
                top_leads.append(lead_copy)
            else:
                remaining_bucket_2.append(lead_copy)

        top_leads_sorted = sorted(
            top_leads,
            key=lambda row: parse_score(row.get("total_score")),
            reverse=True,
        )
        bucket_2_sorted = sorted(
            remaining_bucket_2,
            key=lambda row: parse_score(row.get("total_score")),
            reverse=True,
        )

        bucket_3_wrapper = (
            dict(wrapper)
            if wrapper is not None
            else {
                "bucket": "bucket_3",
                "description": f"Top leads with total_score >= {TOP_SCORE_THRESHOLD}",
            }
        )
        bucket_3_wrapper["bucket"] = "bucket_3"
        bucket_3_wrapper["description"] = f"Top leads with total_score >= {TOP_SCORE_THRESHOLD}"

        save_bucket_data(BUCKET_3_FILE, bucket_3_wrapper, top_leads_sorted)
        save_bucket_data(BUCKET_2_FILE, wrapper, bucket_2_sorted)

        print(
            f"Split complete -> buket3.json (>= {TOP_SCORE_THRESHOLD}): {len(top_leads_sorted)} | "
            f"buket2.json (< {TOP_SCORE_THRESHOLD}): {len(bucket_2_sorted)}"
        )
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

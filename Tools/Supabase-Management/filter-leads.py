import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "Data-store" / "extract-lead.json"
BUCKETS_DIR = BASE_DIR / "Data-store" / "Bukets"
BUCKET_1_FILE = BUCKETS_DIR / "buket1.json"
BUCKET_2_FILE = BUCKETS_DIR / "buket2.json"

ISSUE_KEYWORDS = (
    "no website",
    "null",
    "none",
    "not live",
    "slow",
    "outdated",
    "error",
    "err_",
    "failed",
    "timeout",
    "timed out",
    "broken",
    "down",
    "unreachable",
    "dead",
    "coming soon",
    "under construction",
    "parked",
    "ssl",
    "403",
    "404",
    "500",
    "502",
    "503",
    "504",
)

NO_ISSUE_PHRASES = (
    "no issue",
    "no issues",
    "healthy",
    "working fine",
    "good",
)


def parse_score(value: object) -> float:
    """Safely convert total_score to float for top-rank sorting."""
    if value is None or isinstance(value, bool):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def load_leads(input_path: Path) -> list[dict]:
    """Load extracted leads from extract-lead.json (supports list or wrapped dict)."""
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    with input_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        return [row for row in data if isinstance(row, dict)]
    if isinstance(data, dict) and isinstance(data.get("leads"), list):
        return [row for row in data["leads"] if isinstance(row, dict)]

    raise ValueError(f"Unsupported JSON structure in {input_path}")


def classify_lead(lead: dict) -> tuple[str, str]:
    """
    Return ('bucket_1' | 'bucket_2', updated_summery).
    Bucket 1: null/empty summery, no website, not live, slow website, outdated, or any error.
    Bucket 2: healthy / no-issue website.
    """
    raw_summery = lead.get("summery")
    website = str(lead.get("website") or "").strip().lower()

    if raw_summery is None:
        return "bucket_1", "No website"

    summery_text = str(raw_summery).strip()
    summery_lower = summery_text.lower()

    if not summery_text or summery_lower in {"null", "none", "n/a", "na"}:
        return "bucket_1", "No website"

    if any(phrase in summery_lower for phrase in NO_ISSUE_PHRASES) and not any(
        kw in summery_lower for kw in ISSUE_KEYWORDS
    ):
        return "bucket_2", summery_text

    if any(kw in summery_lower for kw in ISSUE_KEYWORDS):
        if "no website" in summery_lower or not website:
            return "bucket_1", "No website"
        return "bucket_1", summery_text

    if not website or website in {"null", "none", "n/a"}:
        return "bucket_1", "No website"

    return "bucket_2", summery_text


def sort_top_rank_first(leads: list[dict]) -> list[dict]:
    """Sort leads from highest total_score to lowest."""
    return sorted(leads, key=lambda row: parse_score(row.get("total_score")), reverse=True)


def write_json_atomic(output_path: Path, payload: dict) -> None:
    """Write JSON safely using a temporary file replacement."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = output_path.with_suffix(".json.tmp")
    with temp_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    temp_path.replace(output_path)


def main() -> None:
    try:
        leads = load_leads(INPUT_FILE)

        bucket_1: list[dict] = []
        bucket_2: list[dict] = []

        for lead in leads:
            lead_copy = dict(lead)
            target_bucket, updated_summery = classify_lead(lead_copy)
            lead_copy["summery"] = updated_summery

            if target_bucket == "bucket_1":
                bucket_1.append(lead_copy)
            else:
                bucket_2.append(lead_copy)

        bucket_1_sorted = sort_top_rank_first(bucket_1)
        bucket_2_sorted = sort_top_rank_first(bucket_2)

        now_iso = datetime.now(timezone.utc).isoformat()

        write_json_atomic(
            BUCKET_1_FILE,
            {
                "bucket": "bucket_1",
                "description": "Missing/no website, not live, slow, outdated, or error in summery",
                "filtered_at": now_iso,
                "total_leads": len(bucket_1_sorted),
                "leads": bucket_1_sorted,
            },
        )

        write_json_atomic(
            BUCKET_2_FILE,
            {
                "bucket": "bucket_2",
                "description": "No-issue / healthy website leads",
                "filtered_at": now_iso,
                "total_leads": len(bucket_2_sorted),
                "leads": bucket_2_sorted,
            },
        )

        print(
            f"Filtered {len(leads)} total leads -> "
            f"buket1.json: {len(bucket_1_sorted)} | buket2.json: {len(bucket_2_sorted)}"
        )
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

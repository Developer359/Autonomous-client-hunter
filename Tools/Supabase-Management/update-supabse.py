import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent.parent
BUCKETS_DIR = BASE_DIR / "Data-store" / "Bukets"

ALLOWED_COLUMNS = {
    "id",
    "Business Name",
    "Location",
    "type",
    "address",
    "google_maps_url",
    "cid",
    "country",
    "phone_number",
    "website",
    "email",
    "website_health",
    "summery",
    "total_score",
}

BUCKET_SYNC_MAP: list[tuple[Path, str]] = [
    (BUCKETS_DIR / "buket1.json", "Autonomous-client-hunter"),
    (BUCKETS_DIR / "buket2.json", "bucket_1_standard_leads"),
    (BUCKETS_DIR / "buket3.json", "bucket_2_premium_leads"),
]


def get_supabase_config() -> tuple[str, str]:
    """Load and validate Supabase URL and key from .env."""
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    else:
        load_dotenv()

    supabase_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    supabase_key = (
        os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or os.getenv("SUPABASE_KEY")
        or os.getenv("SUPABASE_ANON_KEY")
        or ""
    ).strip()

    if not supabase_url or not supabase_key:
        raise ValueError("Missing SUPABASE_URL or SUPABASE_KEY in environment/.env.")

    return supabase_url, supabase_key


def parse_score(value: object) -> float:
    """Safely parse total_score so highest score always comes first."""
    if value is None or isinstance(value, bool):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def load_bucket_leads(json_path: Path) -> list[dict]:
    """Load leads, sort top score first, and assign sequential id starting from 1."""
    if not json_path.exists():
        raise FileNotFoundError(f"Bucket JSON not found: {json_path}")

    with json_path.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    if isinstance(raw, list):
        rows = [row for row in raw if isinstance(row, dict)]
    elif isinstance(raw, dict) and isinstance(raw.get("leads"), list):
        rows = [row for row in raw["leads"] if isinstance(row, dict)]
    else:
        raise ValueError(f"Unsupported JSON structure in {json_path}")

    sorted_rows = sorted(
        rows,
        key=lambda row: parse_score(row.get("total_score")),
        reverse=True,
    )

    cleaned: list[dict] = []
    for index, row in enumerate(sorted_rows, start=1):
        item = {k: v for k, v in row.items() if k in ALLOWED_COLUMNS}
        if not item.get("Business Name") and row.get("business_name"):
            item["Business Name"] = row["business_name"]
        if not item.get("Location") and (row.get("location") or row.get("country")):
            item["Location"] = row.get("location") or row.get("country")
        if not item.get("type") and row.get("category"):
            item["type"] = row["category"]
        item["id"] = index
        cleaned.append(item)

    return cleaned


def clear_table(supabase_url: str, headers: dict, table_name: str) -> None:
    """Delete all existing rows from a Supabase table before syncing fresh rows."""
    endpoint = f"{supabase_url}/rest/v1/{table_name}"
    response = requests.delete(
        endpoint,
        headers=headers,
        params={"id": "not.is.null"},
        timeout=30,
    )
    response.raise_for_status()


def insert_leads(supabase_url: str, headers: dict, table_name: str, rows: list[dict]) -> int:
    """Insert bucket rows into a Supabase table and return inserted count."""
    if not rows:
        return 0

    endpoint = f"{supabase_url}/rest/v1/{table_name}"
    insert_headers = {
        **headers,
        "Prefer": "return=representation",
    }
    response = requests.post(
        endpoint,
        headers=insert_headers,
        json=rows,
        timeout=30,
    )
    response.raise_for_status()
    inserted = response.json()
    return len(inserted) if isinstance(inserted, list) else len(rows)


def sync_all_buckets(supabase_url: str, supabase_key: str) -> None:
    """Sequentially sync buket1.json, buket2.json, and buket3.json to Supabase."""
    base_headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
    }

    for json_path, table_name in BUCKET_SYNC_MAP:
        leads = load_bucket_leads(json_path)
        clear_table(supabase_url, base_headers, table_name)
        count = insert_leads(supabase_url, base_headers, table_name, leads)
        print(f"Synced {count} leads (id 1..{count}, top score first) from '{json_path.name}' -> '{table_name}'")


def main() -> None:
    try:
        supabase_url, supabase_key = get_supabase_config()
        sync_all_buckets(supabase_url, supabase_key)
        print("All bucket JSON files synced to Supabase successfully.")
    except requests.HTTPError as exc:
        status_code = exc.response.status_code if exc.response is not None else "unknown"
        detail = exc.response.text if exc.response is not None else str(exc)
        print(f"[HTTP {status_code}] Supabase sync failed: {detail}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

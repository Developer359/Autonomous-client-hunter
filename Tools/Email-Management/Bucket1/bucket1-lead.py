import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent.parent.parent
OUTPUT_FILE = BASE_DIR / "Data-store" / "bucket1-lead.json"
TABLE_NAME = "Autonomous-client-hunter"
PAGE_SIZE = 1000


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


def has_valid_email(lead: dict) -> bool:
    """Return True if the lead has a non-empty email value."""
    email = str(lead.get("email") or "").strip()
    return bool(email) and email.lower() not in {"null", "none", "n/a", "na"}


def fetch_all_leads(supabase_url: str, supabase_key: str, table_name: str) -> list[dict]:
    """Fetch all rows from Autonomous-client-hunter in sequential id order."""
    endpoint = f"{supabase_url}/rest/v1/{table_name}"
    base_headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
    }

    all_rows: list[dict] = []
    offset = 0

    while True:
        headers = {
            **base_headers,
            "Range": f"{offset}-{offset + PAGE_SIZE - 1}",
        }
        response = requests.get(
            endpoint,
            headers=headers,
            params={"select": "*", "order": "id.asc"},
            timeout=30,
        )
        response.raise_for_status()

        batch = response.json()
        if not isinstance(batch, list):
            raise ValueError(f"Unexpected response format from Supabase: {type(batch)}")

        all_rows.extend(batch)

        if len(batch) < PAGE_SIZE:
            break

        offset += PAGE_SIZE

    return all_rows


def save_leads_to_json(leads: list[dict], output_path: Path) -> None:
    """Write all extracted leads to Bucket1/Data-store/bucket1-lead.json safely."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    leads_with_email = sum(1 for row in leads if has_valid_email(row))

    payload = {
        "table": TABLE_NAME,
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "total_leads": len(leads),
        "leads_with_email": leads_with_email,
        "leads_without_email": len(leads) - leads_with_email,
        "leads": leads,
    }

    temp_path = output_path.with_suffix(".json.tmp")
    with temp_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    temp_path.replace(output_path)


def main() -> None:
    try:
        supabase_url, supabase_key = get_supabase_config()
        leads = fetch_all_leads(supabase_url, supabase_key, TABLE_NAME)
        save_leads_to_json(leads, OUTPUT_FILE)

        with_email = sum(1 for row in leads if has_valid_email(row))
        print(
            f"Saved {len(leads)} leads ({with_email} with email) from '{TABLE_NAME}' -> {OUTPUT_FILE}"
        )
    except requests.HTTPError as exc:
        status_code = exc.response.status_code if exc.response is not None else "unknown"
        detail = exc.response.text if exc.response is not None else str(exc)
        print(f"[HTTP {status_code}] Failed to fetch leads from Supabase: {detail}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

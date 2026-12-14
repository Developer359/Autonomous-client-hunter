import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from supabase import Client, create_client

WEB_SCRAPER_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = WEB_SCRAPER_DIR.parents[1]
DATA_STORE_DIR = WEB_SCRAPER_DIR / "Data-store"

RERANK_JSON_PATH = DATA_STORE_DIR / "rerank.json"
LEAD_EXTRACT_JSON_PATH = DATA_STORE_DIR / "lead-extract.json"
TABLE_NAME = "Autonomous-client-hunter"


def get_supabase_client() -> Client:
    """Load credentials from .env and return a Supabase client."""
    load_dotenv(PROJECT_ROOT / ".env")
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise EnvironmentError("Missing SUPABASE_URL or SUPABASE_KEY in .env")
    return create_client(url, key)


def _extract_id(record: dict[str, Any]) -> int | str | None:
    """Return a clean lead ID if present."""
    raw_id = record.get("id")
    if raw_id is None or str(raw_id).strip() == "":
        return None
    try:
        return int(raw_id)
    except (ValueError, TypeError):
        return str(raw_id).strip()


def update_kept_leads(supabase: Client, kept_leads: list[dict[str, Any]]) -> set[str]:
    """Update surviving leads in Supabase with reranked fields and return their IDs."""
    kept_ids: set[str] = set()
    total = len(kept_leads)

    for index, lead in enumerate(kept_leads, start=1):
        lead_id = _extract_id(lead)
        if lead_id is None:
            print(f"[{index}/{total}] Skipped record with missing id: {lead.get('title', 'Unknown')}")
            continue

        kept_ids.add(str(lead_id))
        payload = {
            "email": lead.get("email"),
            "website_health": lead.get("website health"),
            "summery": lead.get("problem summary"),
            "total_score": lead.get("total_score"),
        }

        supabase.table(TABLE_NAME).update(payload).eq("id", lead_id).execute()
        print(
            f"[{index}/{total}] Updated ID {lead_id} ({lead.get('title', 'Unknown')}) "
            f"-> score: {payload['total_score']} | summery: {payload['summery']}"
        )

    return kept_ids


def delete_eliminated_leads(
    supabase: Client,
    kept_ids: set[str],
    extracted_path: Path = LEAD_EXTRACT_JSON_PATH,
) -> int:
    """Delete leads present in lead-extract.json that were eliminated (< 70 score)."""
    if not extracted_path.exists():
        return 0

    with extracted_path.open("r", encoding="utf-8") as f:
        extracted_leads: list[dict[str, Any]] = json.load(f)

    if not isinstance(extracted_leads, list):
        return 0

    deleted_count = 0
    for item in extracted_leads:
        lead_id = _extract_id(item)
        if lead_id is not None and str(lead_id) not in kept_ids:
            supabase.table(TABLE_NAME).delete().eq("id", lead_id).execute()
            deleted_count += 1
            print(f"[DELETED] Eliminated lead ID {lead_id} ({item.get('title', 'Unknown')})")

    return deleted_count


def run_supabase_sync(
    rerank_path: Path = RERANK_JSON_PATH,
    extracted_path: Path = LEAD_EXTRACT_JSON_PATH,
) -> None:
    """Sync rerank.json updates to Supabase and remove eliminated leads."""
    if not rerank_path.exists():
        raise FileNotFoundError(f"Rerank JSON file not found: {rerank_path}")

    with rerank_path.open("r", encoding="utf-8") as f:
        kept_leads: list[dict[str, Any]] = json.load(f)

    if not isinstance(kept_leads, list):
        raise ValueError(f"Expected a JSON list in {rerank_path}, got {type(kept_leads).__name__}")

    supabase = get_supabase_client()
    kept_ids = update_kept_leads(supabase, kept_leads)
    deleted_count = delete_eliminated_leads(supabase, kept_ids, extracted_path)

    print(
        f"\nSupabase sync finished: updated {len(kept_ids)} leads, "
        f"deleted {deleted_count} eliminated leads."
    )


if __name__ == "__main__":
    run_supabase_sync()
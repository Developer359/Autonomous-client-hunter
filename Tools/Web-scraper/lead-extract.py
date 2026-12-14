import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from supabase import Client, create_client

# Paths anchored to project root (D:\Autonomous-Client-Hunter)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = PROJECT_ROOT / ".env"
OUTPUT_JSON_PATH = Path(__file__).resolve().parent / "Data-store" / "lead-extract.json"

TABLE_NAME = "Autonomous-client-hunter"


def get_supabase_client(env_path: Path = ENV_PATH) -> Client:
    """Load environment variables from .env and initialize the Supabase client."""
    load_dotenv(dotenv_path=env_path)

    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    supabase_key = (
        os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or os.getenv("SUPABASE_KEY")
        or os.getenv("SUPABASE_ANON_KEY")
        or ""
    ).strip()

    if not supabase_url or not supabase_key:
        raise ValueError(
            "Missing SUPABASE_URL or Supabase API key in .env "
            "(expected SUPABASE_SERVICE_ROLE_KEY, SUPABASE_KEY, or SUPABASE_ANON_KEY)."
        )

    return create_client(supabase_url, supabase_key)


def has_valid_website(lead: dict[str, Any]) -> bool:
    """Return True only if 'website' is a non-empty string (not NULL/None/blank)."""
    raw_website = lead.get("website")
    if raw_website is None:
        return False

    cleaned = str(raw_website).strip()
    return cleaned != "" and cleaned.upper() != "NULL"


def fetch_leads_with_website(client: Client, table_name: str = TABLE_NAME) -> list[dict[str, Any]]:
    """Fetch leads from Supabase and filter to only records with a website link."""
    response = (
        client.table(table_name)
        .select("*")
        .not_.is_("website", "null")
        .execute()
    )

    rows: list[dict[str, Any]] = response.data or []
    filtered_leads: list[dict[str, Any]] = []

    for row in rows:
        if has_valid_website(row):
            normalized_row = dict(row)
            normalized_row["website"] = str(row["website"]).strip()
            filtered_leads.append(normalized_row)

    return filtered_leads


def save_leads_to_json(leads: list[dict[str, Any]], output_path: Path = OUTPUT_JSON_PATH) -> None:
    """Write extracted leads cleanly to the target JSON file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(leads, f, indent=2, ensure_ascii=False)


def run_extraction() -> list[dict[str, Any]]:
    """Execute the lead-with-website extraction step."""
    client = get_supabase_client()
    leads = fetch_leads_with_website(client)
    save_leads_to_json(leads)
    print(f"Extracted {len(leads)} leads with website links -> {OUTPUT_JSON_PATH}")
    return leads


if __name__ == "__main__":
    run_extraction()
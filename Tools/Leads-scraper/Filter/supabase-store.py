import json
import os
from pathlib import Path
import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent.parent

load_dotenv(ROOT_DIR / ".env")

SUPABASE_URL = (os.getenv("SUPABASE_URL") or "").rstrip("/")
SUPABASE_KEY = (
    os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    or os.getenv("SUPABASE_KEY")
    or ""
)
TABLE_NAME = "Autonomous-client-hunter"

INPUT_FILE = BASE_DIR / "Data-store" / "qualified_leads.json"


def resolve_business_name(lead: dict) -> str | None:
    for key in ("business_name", "Business Name", "title"):
        val = lead.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def resolve_location(lead: dict) -> str | None:
    for key in ("location", "Location", "country"):
        val = lead.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def resolve_type(lead: dict) -> str | None:
    for key in ("type", "category", "business_type"):
        val = lead.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def extract_relevant_fields(lead: dict) -> dict:
    phone = lead.get("phone_number") or lead.get("international_phone_number")
    business_name = resolve_business_name(lead)
    location = resolve_location(lead)
    lead_type = resolve_type(lead)

    return {
        "Business Name": business_name,
        "Location": location,
        "type": lead_type,
        "address": lead.get("address"),
        "google_maps_url": lead.get("google_maps_url"),
        "cid": str(lead.get("cid")) if lead.get("cid") is not None else None,
        "website": lead.get("website"),
        "phone_number": phone,
        "total_score": lead.get("total_score_100"),
    }


def run_supabase_store() -> None:
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise ValueError("SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY/SUPABASE_KEY not found in .env")

    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        leads = json.load(f)

    sorted_leads = sorted(
        leads,
        key=lambda item: float(item.get("total_score_100") or 0),
        reverse=True,
    )

    payload = [extract_relevant_fields(lead) for lead in sorted_leads]

    endpoint = f"{SUPABASE_URL}/rest/v1/{TABLE_NAME}"
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }

    response = requests.post(endpoint, headers=headers, json=payload, timeout=30)
    if not response.ok:
        raise requests.HTTPError(f"{response.status_code} {response.reason}: {response.text}", response=response)

    inserted = response.json()
    print(f"Uploaded {len(inserted)} leads (sorted top score first) to '{TABLE_NAME}'.")
    for row in payload:
        print(
            f"- [{row.get('total_score')}] "
            f"{row.get('Business Name')} | "
            f"{row.get('Location')} | "
            f"{row.get('type')} | "
            f"{row.get('phone_number')}"
        )


if __name__ == "__main__":
    run_supabase_store()

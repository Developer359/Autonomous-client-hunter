import os
import json
from pathlib import Path
import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent.parent

load_dotenv(ROOT_DIR / ".env")

API_KEY = os.getenv("Serpkite-API_KEY")
API_URL = "https://api.serpkite.com/v1/maps"
OUTPUT_FILE = BASE_DIR / "Data-store" / "googlemap.json"


def fetch_and_save_leads(query: str, location: str) -> None:
    if not API_KEY:
        raise ValueError("Serpkite-API_KEY not found in .env")

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "q": query,
        "location": location,
    }

    response = requests.post(API_URL, headers=headers, json=payload, timeout=30)
    response.raise_for_status()
    data = response.json()

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(data.get('places', []))} places to {OUTPUT_FILE}")


if __name__ == "__main__":
    fetch_and_save_leads(
        query="top dental implant clinic",
        location="Rawalpindi, Pakistan",
    )
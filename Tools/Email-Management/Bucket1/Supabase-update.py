import json
import os
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "Data-store"
INPUT_FILE = DATA_DIR / "Final-leads.json"
ENV_FILE = BASE_DIR.parents[2] / ".env"

TABLE_NAME = "Autonomous-client-hunter"


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def load_leads(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict):
        for key in ("leads", "data", "items", "results"):
            if isinstance(raw.get(key), list):
                return [item for item in raw[key] if isinstance(item, dict)]
    raise ValueError("Unsupported JSON structure in Final-leads.json")


def patch_lead(base_url: str, api_key: str, match_col: str, match_val: str, payload: dict) -> bool:
    url = (
        f"{base_url}/rest/v1/{quote(TABLE_NAME)}"
        f"?{quote(match_col)}=eq.{quote(str(match_val))}"
    )
    req = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="PATCH",
        headers={
            "apikey": api_key,
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        },
    )
    with urlopen(req, timeout=30) as resp:
        rows = json.loads(resp.read().decode("utf-8"))
        return len(rows) > 0


def main() -> None:
    load_env(ENV_FILE)

    supabase_url = (os.getenv("SUPABASE_URL") or "").rstrip("/")
    api_key = (
        os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or os.getenv("SUPABASE_KEY")
        or os.getenv("SUPABASE_ANON_KEY")
        or ""
    )

    if not supabase_url or not api_key:
        raise RuntimeError("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY/SUPABASE_KEY in .env")

    leads = load_leads(INPUT_FILE)
    updated = 0
    unmatched = 0

    for lead in leads:
        payload = {
            "Email-Message": lead.get("Email-Message"),
            "Followup-Message": lead.get("Followup-Message"),
            "Whatsapp-Message": lead.get("Whatsapp-Message"),
            "channel": lead.get("channel"),
            "status": lead.get("status", "pending"),
        }

        matched = False
        for col in ("cid", "google_maps_url", "email", "title"):
            val = lead.get(col)
            if isinstance(val, str) and val.strip():
                if patch_lead(supabase_url, api_key, col, val.strip(), payload):
                    matched = True
                    break

        if matched:
            updated += 1
        else:
            unmatched += 1

    print(f"Supabase update finished -> Updated: {updated}, Unmatched: {unmatched}")


if __name__ == "__main__":
    main()

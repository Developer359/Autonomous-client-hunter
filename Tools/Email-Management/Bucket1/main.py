import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

PIPELINE_STEPS = [
    ("Fetch Bucket 1 Leads", BASE_DIR / "bucket1-lead.py"),
    ("Filter Email Leads", BASE_DIR / "Filter-Messages" / "Email-leads.py"),
    ("Assign Email Templates", BASE_DIR / "Email-message.py"),
    ("Assign Follow-up Templates", BASE_DIR / "Email-Followup-message.py"),
    ("Assign WhatsApp Templates", BASE_DIR / "Whattsapp-message.py"),
    ("Combine Leads", BASE_DIR / "Combine-leads.py"),
    ("Build Final Leads", BASE_DIR / "Final-leads.py"),
    ("Sync to Supabase", BASE_DIR / "Supabase-update.py"),
]


def run_step(name: str, script: Path) -> None:
    if not script.exists():
        raise FileNotFoundError(f"[{name}] Missing script: {script}")

    print(f"\n==> {name} ({script.relative_to(BASE_DIR)})")
    start = time.perf_counter()
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=str(BASE_DIR),
        check=False,
    )
    elapsed = time.perf_counter() - start

    if result.returncode != 0:
        raise RuntimeError(f"[{name}] Failed with exit code {result.returncode}")

    print(f"<== {name} completed in {elapsed:.2f}s")


def main() -> None:
    skip_supabase = "--no-supabase" in sys.argv
    steps = [
        (name, script)
        for name, script in PIPELINE_STEPS
        if not (skip_supabase and script.name == "Supabase-update.py")
    ]

    total_start = time.perf_counter()
    for name, script in steps:
        run_step(name, script)

    total_elapsed = time.perf_counter() - total_start
    print(f"\nBucket1 pipeline finished in {total_elapsed:.2f}s")


if __name__ == "__main__":
    main()

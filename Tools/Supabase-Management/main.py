import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

PIPELINE_STEPS: list[tuple[str, Path]] = [
    ("1. Extract Leads from Supabase", BASE_DIR / "extract-lead.py"),
    ("2. Filter Leads into Initial Buckets", BASE_DIR / "filter-leads.py"),
    ("3. Rank & Normalize Bucket 1", BASE_DIR / "Bukets-leads" / "Buket1.py"),
    ("4. Rank Bucket 2", BASE_DIR / "Bukets-leads" / "Buket2.py"),
    ("5. Split Top Leads (>= 90) to Bucket 3", BASE_DIR / "Bukets-leads" / "Buket3.py"),
    ("6. Sync All Buckets to Supabase", BASE_DIR / "update-supabse.py"),
]


def run_step(step_name: str, script_path: Path) -> None:
    """Run a single pipeline script sequentially and abort if it exits non-zero."""
    if not script_path.exists():
        raise FileNotFoundError(f"Script not found: {script_path}")

    print(f"\n[{step_name}] Running {script_path.name}...")
    start_time = time.perf_counter()

    result = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(BASE_DIR),
        check=False,
    )

    elapsed = time.perf_counter() - start_time
    if result.returncode != 0:
        raise RuntimeError(
            f"Step '{step_name}' failed with exit code {result.returncode} ({elapsed:.2f}s)."
        )

    print(f"[{step_name}] Done ({elapsed:.2f}s)")


def main() -> None:
    pipeline_start = time.perf_counter()
    print("=== Starting Supabase Management Pipeline ===")

    try:
        for step_name, script_path in PIPELINE_STEPS:
            run_step(step_name, script_path)

        total_elapsed = time.perf_counter() - pipeline_start
        print(f"\n=== Pipeline Completed Successfully in {total_elapsed:.2f}s ===")
    except Exception as exc:
        print(f"\n[PIPELINE STOPPED] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

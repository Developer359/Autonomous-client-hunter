import subprocess
import sys
import time
from pathlib import Path

WEB_SCRAPER_DIR = Path(__file__).resolve().parent

PIPELINE_STEPS: list[tuple[str, Path]] = [
    ("Lead Extract", WEB_SCRAPER_DIR / "lead-extract.py"),
    ("Scrape Email", WEB_SCRAPER_DIR / "scrape-email.py"),
    ("Email Validation Check", WEB_SCRAPER_DIR / "email-validation-check.py"),
    ("Problem-Finder", WEB_SCRAPER_DIR / "Problem-Finder" / "main.py"),
    ("Combine Data", WEB_SCRAPER_DIR / "combine.py"),
    ("Rerank and Eliminate", WEB_SCRAPER_DIR / "Rerank-and-Eliminate" / "main.py"),
    ("Update Supabase", WEB_SCRAPER_DIR / "update-supabase.py"),
]


def run_single_script(script_path: Path, label: str, step_num: int, total_steps: int) -> None:
    """Execute a single Python script sequentially and stop immediately on failure."""
    if not script_path.exists():
        raise FileNotFoundError(f"Required script not found: {script_path}")

    rel_name = script_path.relative_to(WEB_SCRAPER_DIR)
    print(f"\n=== [{step_num}/{total_steps}] Running {label} ({rel_name}) ===")
    start = time.perf_counter()

    result = subprocess.run([sys.executable, str(script_path)], check=False)
    elapsed = time.perf_counter() - start

    if result.returncode != 0:
        raise RuntimeError(
            f"{label} ({rel_name}) failed with exit code {result.returncode} after {elapsed:.2f}s"
        )

    print(f"=== [{step_num}/{total_steps}] Completed {label} in {elapsed:.2f}s ===")


def main() -> None:
    """Run all Web-scraper pipeline scripts strictly one by one."""
    pipeline_start = time.perf_counter()
    total_steps = len(PIPELINE_STEPS)

    try:
        for index, (label, script_path) in enumerate(PIPELINE_STEPS, start=1):
            run_single_script(script_path, label, index, total_steps)
    except Exception as exc:
        print(f"\n[PIPELINE STOPPED] {exc}")
        sys.exit(1)

    total_elapsed = time.perf_counter() - pipeline_start
    print(f"\nAll {total_steps} Web-scraper steps finished in {total_elapsed:.2f}s.")


if __name__ == "__main__":
    main()

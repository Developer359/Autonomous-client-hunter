import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WEB_SCRAPER_DIR = Path(__file__).resolve().parent

LEAD_EXTRACT_SCRIPT = WEB_SCRAPER_DIR / "lead-extract.py"
SCRAPE_EMAIL_SCRIPT = WEB_SCRAPER_DIR / "scrape-email.py"
EMAIL_VALIDATION_SCRIPT = WEB_SCRAPER_DIR / "email-validation-check.py"
PROBLEM_FINDER_MAIN = WEB_SCRAPER_DIR / "Problem-Finder" / "main.py"
COMBINE_SCRIPT = WEB_SCRAPER_DIR / "combine.py"
RERANK_ELIMINATE_MAIN = WEB_SCRAPER_DIR / "Rerank-and-Eliminate" / "main.py"
UPDATE_SUPABASE_SCRIPT = WEB_SCRAPER_DIR / "update-supabase.py"


def run_single_script(script_path: Path, label: str) -> None:
    """Execute a Python script in its own subprocess and raise if it fails."""
    if not script_path.exists():
        raise FileNotFoundError(f"Required script not found: {script_path}")

    rel_name = script_path.relative_to(WEB_SCRAPER_DIR)
    print(f"[START] {label} ({rel_name})")
    start = time.perf_counter()

    result = subprocess.run([sys.executable, str(script_path)], check=False)
    elapsed = time.perf_counter() - start

    if result.returncode != 0:
        raise RuntimeError(
            f"{label} ({rel_name}) failed with exit code {result.returncode} after {elapsed:.2f}s"
        )

    print(f"[DONE]  {label} ({rel_name}) in {elapsed:.2f}s")


def run_email_branch() -> None:
    """Run scrape-email.py, then immediately run email-validation-check.py when done."""
    run_single_script(SCRAPE_EMAIL_SCRIPT, "Email Scrape")
    run_single_script(EMAIL_VALIDATION_SCRIPT, "Email Validation")


def run_problem_combine_branch() -> None:
    """Run Problem-Finder/main.py, then immediately run combine.py when done."""
    run_single_script(PROBLEM_FINDER_MAIN, "Problem-Finder")
    run_single_script(COMBINE_SCRIPT, "Combine Problem & Email Data")


def main() -> None:
    """Orchestrate the full Web-scraper pipeline in the exact required sequence."""
    pipeline_start = time.perf_counter()

    try:
        # Step 1: Extract leads from Supabase
        print("\n=== Step 1: Lead Extraction ===")
        run_single_script(LEAD_EXTRACT_SCRIPT, "Lead Extract")

        # Step 2: Run Email branch and Problem-Finder -> Combine branch at the same time
        print("\n=== Step 2: Parallel Email Scrape/Validate & Problem-Finder/Combine ===")
        with ThreadPoolExecutor(max_workers=2) as executor:
            email_future = executor.submit(run_email_branch)
            problem_combine_future = executor.submit(run_problem_combine_branch)

            # Wait for both parallel chains to complete before moving on
            email_future.result()
            problem_combine_future.result()

        # Step 3: Rerank and eliminate leads
        print("\n=== Step 3: Rerank and Eliminate ===")
        run_single_script(RERANK_ELIMINATE_MAIN, "Rerank-and-Eliminate")

        # Step 4: Sync final leads to Supabase
        print("\n=== Step 4: Update Supabase ===")
        run_single_script(UPDATE_SUPABASE_SCRIPT, "Update Supabase")

    except Exception as exc:
        print(f"\n[PIPELINE STOPPED] {exc}")
        sys.exit(1)

    total_elapsed = time.perf_counter() - pipeline_start
    print(f"\nFull Web-scraper pipeline completed in {total_elapsed:.2f}s.")


if __name__ == "__main__":
    main()

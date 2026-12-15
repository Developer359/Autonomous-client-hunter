import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

SCRIPTS = [
    BASE_DIR / "google-map.py",
    BASE_DIR / "Filter" / "filter-main.py",
]


def run_script(script_path: Path, step_num: int, total_steps: int) -> None:
    """Run a pipeline script as a subprocess and stop immediately on failure."""
    if not script_path.exists():
        print(f"Stopped: required file not found -> {script_path}")
        sys.exit(1)

    display_name = script_path.relative_to(BASE_DIR)
    print(f"\n=== [{step_num}/{total_steps}] Running {display_name} ===")
    start = time.perf_counter()

    result = subprocess.run([sys.executable, str(script_path)], check=False)

    elapsed = time.perf_counter() - start
    if result.returncode != 0:
        print(
            f"Stopped: {display_name} failed with exit code {result.returncode} "
            f"(after {elapsed:.2f}s)"
        )
        sys.exit(result.returncode)

    print(f"=== [{step_num}/{total_steps}] Finished {display_name} in {elapsed:.2f}s ===")


def main() -> None:
    """Run google-map.py first, then Filter/filter-main.py sequentially."""
    pipeline_start = time.perf_counter()
    total_steps = len(SCRIPTS)

    for index, script_path in enumerate(SCRIPTS, start=1):
        run_script(script_path, index, total_steps)

    total_elapsed = time.perf_counter() - pipeline_start
    print(f"\nLead-scraper pipeline finished successfully in {total_elapsed:.2f}s!")


if __name__ == "__main__":
    main()

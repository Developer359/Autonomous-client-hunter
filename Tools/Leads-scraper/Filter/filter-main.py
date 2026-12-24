import sys
import time
from pathlib import Path
import subprocess

FILTER_DIR = Path(__file__).resolve().parent

PIPELINE_SCRIPTS = [
    "reviewcheck.py",
    "ratingcheck.py",
    "profilecheck.py",
    "combinescore.py",
    "eliminate-lead.py",
    "Filter-leads.py",
    "supabase-store.py",
]


def run_step(script_name: str, step_num: int, total_steps: int) -> None:
    script_path = FILTER_DIR / script_name
    if not script_path.exists():
        raise FileNotFoundError(f"Missing pipeline script: {script_path}")

    print(f"\n[{step_num}/{total_steps}] Running {script_name}...")
    start = time.perf_counter()

    subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(FILTER_DIR),
        check=True,
    )

    elapsed = time.perf_counter() - start
    print(f"[{step_num}/{total_steps}] Completed {script_name} in {elapsed:.2f}s")


def main() -> None:
    total_steps = len(PIPELINE_SCRIPTS)
    pipeline_start = time.perf_counter()

    try:
        for idx, script_name in enumerate(PIPELINE_SCRIPTS, start=1):
            run_step(script_name, idx, total_steps)
    except subprocess.CalledProcessError as exc:
        print(f"\nPipeline stopped: {exc.cmd} failed with exit code {exc.returncode}.")
        sys.exit(exc.returncode)
    except Exception as exc:
        print(f"\nPipeline stopped due to error: {exc}")
        sys.exit(1)

    total_elapsed = time.perf_counter() - pipeline_start
    print(f"\nFilter pipeline finished successfully in {total_elapsed:.2f}s.")


if __name__ == "__main__":
    main()

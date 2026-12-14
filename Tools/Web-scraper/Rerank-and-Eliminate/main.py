import importlib.util
import sys
import time
from pathlib import Path
from typing import Callable

RERANK_ELIMINATE_DIR = Path(__file__).resolve().parent


def load_module_from_file(module_name: str, file_path: Path):
    """Dynamically load a Python module from a file path."""
    if not file_path.exists():
        raise FileNotFoundError(f"Required module file not found: {file_path}")

    spec = importlib.util.spec_from_file_location(module_name, str(file_path))
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for: {file_path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def run_step(step_number: int, total_steps: int, label: str, func: Callable) -> None:
    """Execute a single pipeline step completely before moving to the next."""
    print(f"\n=== [{step_number}/{total_steps}] Starting {label} ===")
    start = time.perf_counter()
    func()
    elapsed = time.perf_counter() - start
    print(f"=== [{step_number}/{total_steps}] Completed {label} in {elapsed:.2f}s ===")


def run_rerank_eliminate_pipeline() -> None:
    """Run rerank.py first, then eliminate.py sequentially."""
    rerank_mod = load_module_from_file("rerank", RERANK_ELIMINATE_DIR / "rerank.py")
    eliminate_mod = load_module_from_file("eliminate", RERANK_ELIMINATE_DIR / "eliminate.py")

    steps: list[tuple[str, Callable]] = [
        ("rerank.py (Email Penalty & Score Rerank)", rerank_mod.run_rerank),
        ("eliminate.py (Filter Score < 70)", eliminate_mod.run_eliminate),
    ]

    pipeline_start = time.perf_counter()
    total_steps = len(steps)

    for idx, (label, step_func) in enumerate(steps, start=1):
        run_step(idx, total_steps, label, step_func)

    total_elapsed = time.perf_counter() - pipeline_start
    print(f"\nAll {total_steps} Rerank-and-Eliminate steps finished in {total_elapsed:.2f}s.")


if __name__ == "__main__":
    run_rerank_eliminate_pipeline()
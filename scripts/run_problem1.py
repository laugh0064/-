"""Run the deterministic full-load baseline model for problem one."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from electrician_cup.models.baseline import run_problem1


def main() -> int:
    """Execute problem one and print the daily summary and green metrics."""
    outputs = run_problem1()
    summary = outputs["daily_summary"].iloc[0].to_dict()
    metrics = outputs["green_metrics"].iloc[0].to_dict()
    print(
        json.dumps(
            {"daily_summary": summary, "green_metrics": metrics},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

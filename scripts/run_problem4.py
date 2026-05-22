"""Run the off-grid and storage configuration model for problem four."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from electrician_cup.models.offgrid_storage import run_problem4


def main() -> int:
    """Execute problem four and print an annual aggregate summary."""
    outputs = run_problem4()
    without_storage = outputs["without_storage"]
    with_storage = outputs["with_storage"]
    representative_days = 15
    summary = {
        "annual_ammonia_without_storage_t": float(without_storage["daily_ammonia_t"].sum() * representative_days),
        "annual_ammonia_with_storage_t": float(with_storage["daily_ammonia_t"].sum() * representative_days),
        "weighted_cost_per_ton_without_storage": float(
            (without_storage["total_cost_yuan"].sum() * representative_days)
            / (without_storage["daily_ammonia_t"].sum() * representative_days)
        ),
        "weighted_cost_per_ton_with_storage": float(
            (with_storage["total_cost_yuan"].sum() * representative_days)
            / (with_storage["daily_ammonia_t"].sum() * representative_days)
        ),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

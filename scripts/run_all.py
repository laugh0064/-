"""Run the full reproducible workflow for problems one to four."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from electrician_cup.models.baseline import run_problem1
from electrician_cup.models.continuous_dispatch import run_problem3
from electrician_cup.models.discrete_dispatch import run_problem2
from electrician_cup.models.offgrid_storage import run_problem4
from make_report_assets import build_report_assets


def main() -> int:
    """Run all modeling scripts sequentially and export comparison assets."""
    problem1 = run_problem1()
    problem2 = run_problem2()
    problem3 = run_problem3()
    problem4 = run_problem4()
    report_assets = build_report_assets()

    payload = {
        "problem1_cost_per_ton_yuan_per_t": float(
            problem1["daily_summary"]["cost_per_ton_yuan_per_t"].iloc[0]
        ),
        "problem2_typical_best_compliant_target_tpd": float(
            report_assets["overall_summary"]
            .loc[
                report_assets["overall_summary"]["case_id"] == "problem2_typical_best_compliant",
                "target_ammonia_tpd",
            ]
            .iloc[0]
        ),
        "problem2_annual_min_cost_target_tpd": float(
            report_assets["overall_summary"]
            .loc[
                report_assets["overall_summary"]["case_id"] == "problem2_annual_min_cost",
                "target_ammonia_tpd",
            ]
            .iloc[0]
        ),
        "problem3_annual_min_cost_target_tpd": float(
            report_assets["overall_summary"]
            .loc[
                report_assets["overall_summary"]["case_id"] == "problem3_annual_min_cost",
                "target_ammonia_tpd",
            ]
            .iloc[0]
        ),
        "problem4_annual_ammonia_with_storage_t": float(
            problem4["with_storage"]["annual_ammonia_t"].sum()
        ),
        "problem2_case_count": int(len(problem2["summary"])),
        "problem3_case_count": int(len(problem3["summary"])),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

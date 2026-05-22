"""Build comparison tables and report-ready summary assets."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from electrician_cup.constants import BASE_PARAMETERS, REPORTS_DIR, RESULTS_DIR
from electrician_cup.models.optimization_utils import (
    annualize_daily_value,
    select_min_cost_feasible_case,
    weighted_average,
)


EXCEL_EXPORT_CREATED_AT = datetime(2026, 1, 1, 0, 0, 0)


def load_required_csv(path: Path) -> pd.DataFrame:
    """Load a CSV file and raise a clear error when it is missing."""
    if not path.exists():
        raise FileNotFoundError(f"Required result file is missing: {path}")
    return pd.read_csv(path)


def build_problem23_comparison() -> pd.DataFrame:
    """Build a side-by-side comparison table for problems two and three."""
    problem2 = load_required_csv(RESULTS_DIR / "problem2" / "summary.csv")
    problem3 = load_required_csv(RESULTS_DIR / "problem3" / "summary.csv")
    columns_problem2 = [
        "target_ammonia_tpd",
        "cost_per_ton_yuan_per_t",
        "buy_energy_mwh",
        "sell_energy_mwh",
        "self_use_ratio",
        "green_power_ratio",
        "sell_ratio",
    ]
    columns_problem3 = [
        "target_ammonia_tpd",
        "cost_per_ton_yuan_per_t",
        "buy_energy_mwh",
        "sell_energy_mwh",
        "self_use_ratio",
        "green_power_ratio",
        "sell_ratio",
        "delta_cost_vs_problem2_yuan_per_t",
        "delta_self_use_ratio_vs_problem2",
        "delta_green_power_ratio_vs_problem2",
        "delta_sell_ratio_vs_problem2",
    ]
    return problem2[columns_problem2].merge(
        problem3[columns_problem3],
        on="target_ammonia_tpd",
        suffixes=("_problem2", "_problem3"),
    )


def summarize_problem4_mode(frame: pd.DataFrame, label: str) -> dict[str, float | str]:
    """Aggregate one problem-four mode into annualized metrics."""
    representative_days = int(BASE_PARAMETERS["representative_days_per_scene"])
    annual_days = int(BASE_PARAMETERS["representative_year_days"])
    annual_ammonia_t = annualize_daily_value(frame["daily_ammonia_t"], representative_days)
    annual_re_mwh = annualize_daily_value(frame["re_energy_mwh"], representative_days)
    annual_curtail_mwh = annualize_daily_value(frame["curtail_energy_mwh"], representative_days)
    annual_shortage_mwh = annualize_daily_value(frame["shortage_energy_mwh"], representative_days)
    annual_cost_yuan = annualize_daily_value(frame["total_cost_yuan"], representative_days)
    annual_load_served_ratio = weighted_average(
        frame["load_served_ratio"],
        frame["re_energy_mwh"].replace(0.0, np.nan).fillna(1.0),
    )
    return {
        "mode": label,
        "battery_capacity_mwh": float(frame["battery_capacity_mwh"].max()),
        "annual_ammonia_t": annual_ammonia_t,
        "annual_cost_yuan": annual_cost_yuan,
        "cost_per_ton_yuan_per_t": annual_cost_yuan / annual_ammonia_t if annual_ammonia_t > 0 else np.nan,
        "annual_re_energy_mwh": annual_re_mwh,
        "annual_curtail_energy_mwh": annual_curtail_mwh,
        "annual_shortage_energy_mwh": annual_shortage_mwh,
        "annual_shortage_hours": int(frame["shortage_hours"].sum()),
        "weighted_re_utilization_ratio": (annual_re_mwh - annual_curtail_mwh) / annual_re_mwh
        if annual_re_mwh > 0
        else np.nan,
        "avg_capacity_utilization_ratio": annual_ammonia_t
        / (BASE_PARAMETERS["ammonia_capacity_expanded_tpd"] * annual_days),
        "weighted_load_served_ratio": annual_load_served_ratio,
    }


def build_problem4_annual_summary() -> pd.DataFrame:
    """Build annualized comparison records for problem four."""
    representative_days = int(BASE_PARAMETERS["representative_days_per_scene"])
    without_storage = load_required_csv(RESULTS_DIR / "problem4" / "offgrid_without_storage.csv")
    with_storage = load_required_csv(RESULTS_DIR / "problem4" / "offgrid_with_storage.csv")
    rows = [
        summarize_problem4_mode(without_storage, "离网无储能"),
        summarize_problem4_mode(with_storage, "离网有储能"),
    ]

    annual_grid_ammonia_t = annualize_daily_value(with_storage["daily_ammonia_t"], representative_days)
    annual_grid_cost_yuan = float(
        (
            with_storage["grid_connected_cost_per_ton_yuan_per_t"]
            * with_storage["daily_ammonia_t"]
            * representative_days
        ).sum()
    )
    rows.append(
        {
            "mode": "并网等产量参考",
            "battery_capacity_mwh": 0.0,
            "annual_ammonia_t": annual_grid_ammonia_t,
            "annual_cost_yuan": annual_grid_cost_yuan,
            "cost_per_ton_yuan_per_t": annual_grid_cost_yuan / annual_grid_ammonia_t
            if annual_grid_ammonia_t > 0
            else np.nan,
            "annual_re_energy_mwh": np.nan,
            "annual_curtail_energy_mwh": np.nan,
            "annual_shortage_energy_mwh": 0.0,
            "annual_shortage_hours": 0,
            "weighted_re_utilization_ratio": np.nan,
            "avg_capacity_utilization_ratio": rows[1]["avg_capacity_utilization_ratio"],
            "weighted_load_served_ratio": 1.0,
        }
    )
    return pd.DataFrame(rows)


def build_overall_summary() -> pd.DataFrame:
    """Build a compact multi-problem summary table for the README and paper."""
    problem1_summary = load_required_csv(RESULTS_DIR / "problem1" / "daily_summary.csv").iloc[0]
    problem1_metrics = load_required_csv(RESULTS_DIR / "problem1" / "green_metrics.csv").iloc[0]
    problem2_summary = load_required_csv(RESULTS_DIR / "problem2" / "summary.csv")
    problem3_summary = load_required_csv(RESULTS_DIR / "problem3" / "summary.csv")
    problem4_annual = build_problem4_annual_summary()

    problem2_best = select_min_cost_feasible_case(
        problem2_summary,
        ["self_use_ratio_pass", "green_power_ratio_pass", "sell_ratio_pass"],
    )
    problem3_best = select_min_cost_feasible_case(
        problem3_summary,
        ["self_use_ratio_pass", "green_power_ratio_pass", "sell_ratio_pass"],
    )
    problem4_without = problem4_annual.loc[problem4_annual["mode"] == "离网无储能"].iloc[0]
    problem4_with = problem4_annual.loc[problem4_annual["mode"] == "离网有储能"].iloc[0]
    problem4_grid = problem4_annual.loc[problem4_annual["mode"] == "并网等产量参考"].iloc[0]

    rows = [
        {
            "case_id": "problem1_baseline",
            "problem": "问题一",
            "time_scope": "典型日",
            "operation_mode": "并网满负荷",
            "production_t": float(problem1_summary["ammonia_output_t"]),
            "cost_per_ton_yuan_per_t": float(problem1_summary["cost_per_ton_yuan_per_t"]),
            "self_use_ratio": float(problem1_metrics["self_use_ratio"]),
            "green_power_ratio": float(problem1_metrics["green_power_ratio"]),
            "sell_ratio": float(problem1_metrics["sell_ratio"]),
            "policy_compliant": bool(
                problem1_metrics["self_use_ratio_pass"]
                and problem1_metrics["green_power_ratio_pass"]
                and problem1_metrics["sell_ratio_pass"]
            ),
            "note": "36 t/day 满负荷基准工况",
        },
        {
            "case_id": "problem2_best_compliant",
            "problem": "问题二",
            "time_scope": "典型日",
            "operation_mode": "并网离散启停",
            "production_t": float(problem2_best["target_ammonia_tpd"]),
            "cost_per_ton_yuan_per_t": float(problem2_best["cost_per_ton_yuan_per_t"]),
            "self_use_ratio": float(problem2_best["self_use_ratio"]),
            "green_power_ratio": float(problem2_best["green_power_ratio"]),
            "sell_ratio": float(problem2_best["sell_ratio"]),
            "policy_compliant": True,
            "note": "满足三项绿电指标的最低吨氨成本方案",
        },
        {
            "case_id": "problem3_best_compliant",
            "problem": "问题三",
            "time_scope": "典型日",
            "operation_mode": "并网连续调节",
            "production_t": float(problem3_best["target_ammonia_tpd"]),
            "cost_per_ton_yuan_per_t": float(problem3_best["cost_per_ton_yuan_per_t"]),
            "self_use_ratio": float(problem3_best["self_use_ratio"]),
            "green_power_ratio": float(problem3_best["green_power_ratio"]),
            "sell_ratio": float(problem3_best["sell_ratio"]),
            "policy_compliant": True,
            "note": "满足三项绿电指标的最低吨氨成本方案",
        },
        {
            "case_id": "problem4_without_storage",
            "problem": "问题四",
            "time_scope": "代表年",
            "operation_mode": "离网无储能",
            "production_t": float(problem4_without["annual_ammonia_t"]),
            "cost_per_ton_yuan_per_t": float(problem4_without["cost_per_ton_yuan_per_t"]),
            "self_use_ratio": np.nan,
            "green_power_ratio": np.nan,
            "sell_ratio": np.nan,
            "policy_compliant": np.nan,
            "note": "24 场景加权代表年结果",
        },
        {
            "case_id": "problem4_with_storage",
            "problem": "问题四",
            "time_scope": "代表年",
            "operation_mode": "离网 160 MWh 储能",
            "production_t": float(problem4_with["annual_ammonia_t"]),
            "cost_per_ton_yuan_per_t": float(problem4_with["cost_per_ton_yuan_per_t"]),
            "self_use_ratio": np.nan,
            "green_power_ratio": np.nan,
            "sell_ratio": np.nan,
            "policy_compliant": np.nan,
            "note": "24 场景加权代表年结果",
        },
        {
            "case_id": "problem4_grid_reference",
            "problem": "问题四",
            "time_scope": "代表年",
            "operation_mode": "并网等产量参考",
            "production_t": float(problem4_grid["annual_ammonia_t"]),
            "cost_per_ton_yuan_per_t": float(problem4_grid["cost_per_ton_yuan_per_t"]),
            "self_use_ratio": np.nan,
            "green_power_ratio": np.nan,
            "sell_ratio": np.nan,
            "policy_compliant": np.nan,
            "note": "与离网有储能相同年产量下的并网参考成本",
        },
    ]
    return pd.DataFrame(rows)


def dataframe_to_markdown_table(frame: pd.DataFrame) -> str:
    """Convert a small dataframe to a Markdown table without optional deps."""
    printable = frame.copy()
    for column in printable.columns:
        if pd.api.types.is_float_dtype(printable[column]):
            printable[column] = printable[column].map(
                lambda value: ""
                if pd.isna(value)
                else f"{value:.6f}".rstrip("0").rstrip(".")
            )
    columns = printable.columns.tolist()
    header = "| " + " | ".join(columns) + " |"
    separator = "| " + " | ".join(["---"] * len(columns)) + " |"
    rows = [
        "| " + " | ".join(str(row[column]) for column in columns) + " |"
        for _, row in printable.iterrows()
    ]
    return "\n".join([header, separator, *rows])


def build_report_assets(
    comparison_dir: Path = RESULTS_DIR / "comparisons",
    reports_dir: Path = REPORTS_DIR,
) -> dict[str, pd.DataFrame]:
    """Generate report-ready comparison CSV, Excel, and Markdown outputs."""
    comparison_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "tables").mkdir(parents=True, exist_ok=True)

    problem23_comparison = build_problem23_comparison()
    problem4_annual_summary = build_problem4_annual_summary()
    overall_summary = build_overall_summary()

    problem23_comparison.to_csv(
        comparison_dir / "problem2_problem3_comparison.csv",
        index=False,
        encoding="utf-8-sig",
    )
    problem4_annual_summary.to_csv(
        comparison_dir / "problem4_annual_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )
    overall_summary.to_csv(
        comparison_dir / "overall_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )

    with pd.ExcelWriter(
        reports_dir / "tables" / "overall_comparison.xlsx",
        engine="xlsxwriter",
    ) as writer:
        writer.book.set_properties({"created": EXCEL_EXPORT_CREATED_AT})
        overall_summary.to_excel(writer, sheet_name="overall_summary", index=False)
        problem23_comparison.to_excel(writer, sheet_name="problem2_vs_problem3", index=False)
        problem4_annual_summary.to_excel(writer, sheet_name="problem4_annual", index=False)

    (reports_dir / "tables" / "overall_summary.md").write_text(
        dataframe_to_markdown_table(overall_summary),
        encoding="utf-8",
    )

    return {
        "overall_summary": overall_summary,
        "problem2_problem3_comparison": problem23_comparison,
        "problem4_annual_summary": problem4_annual_summary,
    }


def main() -> int:
    """Build report assets and print a compact JSON summary."""
    outputs = build_report_assets()
    overall = outputs["overall_summary"]
    payload = {
        "cases": int(len(overall)),
        "best_problem2_compliant_tpd": float(
            overall.loc[overall["case_id"] == "problem2_best_compliant", "production_t"].iloc[0]
        ),
        "best_problem3_compliant_tpd": float(
            overall.loc[overall["case_id"] == "problem3_best_compliant", "production_t"].iloc[0]
        ),
        "problem4_storage_mode": str(
            overall.loc[overall["case_id"] == "problem4_with_storage", "operation_mode"].iloc[0]
        ),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

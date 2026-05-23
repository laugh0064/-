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
)


EXCEL_EXPORT_CREATED_AT = datetime(2026, 1, 1, 0, 0, 0)
REPRESENTATIVE_DAYS = int(BASE_PARAMETERS["representative_days_per_scene"])
REPRESENTATIVE_YEAR_DAYS = int(BASE_PARAMETERS["representative_year_days"])
STORAGE_SELECTION_RULE = "正储能容量中吨氨成本最低的容量（经济最优正容量）"


def load_required_csv(path: Path) -> pd.DataFrame:
    """Load a CSV file and raise a clear error when it is missing."""
    if not path.exists():
        raise FileNotFoundError(f"Required result file is missing: {path}")
    return pd.read_csv(path)


def select_annual_min_cost_case(summary: pd.DataFrame) -> pd.Series:
    """Select the lowest annual weighted cost case."""
    return summary.sort_values(
        ["annual_cost_per_ton_yuan_per_t", "target_ammonia_tpd"],
        ascending=[True, False],
    ).iloc[0]


def select_annual_most_compliant_case(summary: pd.DataFrame) -> pd.Series:
    """Select the annual case with the best policy-status profile."""
    return summary.sort_values(
        [
            "all_satisfied_days",
            "none_satisfied_days",
            "annual_cost_per_ton_yuan_per_t",
            "target_ammonia_tpd",
        ],
        ascending=[False, True, True, False],
    ).iloc[0]


def build_problem23_comparison() -> pd.DataFrame:
    """Build the annual comparison table for problems two and three."""
    problem2 = load_required_csv(RESULTS_DIR / "problem2" / "summary.csv")
    problem3 = load_required_csv(RESULTS_DIR / "problem3" / "summary.csv")
    merged = problem2.merge(
        problem3,
        on="target_ammonia_tpd",
        suffixes=("_problem2", "_problem3"),
    )
    merged["delta_annual_cost_problem3_minus_problem2_yuan_per_t"] = (
        merged["annual_cost_per_ton_yuan_per_t_problem3"]
        - merged["annual_cost_per_ton_yuan_per_t_problem2"]
    )
    merged["delta_all_satisfied_days_problem3_minus_problem2"] = (
        merged["all_satisfied_days_problem3"] - merged["all_satisfied_days_problem2"]
    )
    merged["delta_weighted_self_use_ratio_problem3_minus_problem2"] = (
        merged["weighted_self_use_ratio_problem3"] - merged["weighted_self_use_ratio_problem2"]
    )
    merged["delta_weighted_green_power_ratio_problem3_minus_problem2"] = (
        merged["weighted_green_power_ratio_problem3"]
        - merged["weighted_green_power_ratio_problem2"]
    )
    merged["delta_weighted_sell_ratio_problem3_minus_problem2"] = (
        merged["weighted_sell_ratio_problem3"] - merged["weighted_sell_ratio_problem2"]
    )
    return merged.sort_values("target_ammonia_tpd", ascending=False).reset_index(drop=True)


def summarize_problem4_mode(
    frame: pd.DataFrame,
    label: str,
    storage_selection_rule: str,
    reference_scenario_id: str,
) -> dict[str, float | int | str]:
    """Aggregate one problem-four operating mode into annualized metrics."""
    annual_ammonia_t = annualize_daily_value(frame["daily_ammonia_t"], REPRESENTATIVE_DAYS)
    annual_re_mwh = annualize_daily_value(frame["re_energy_mwh"], REPRESENTATIVE_DAYS)
    annual_load_mwh = annualize_daily_value(frame["load_energy_mwh"], REPRESENTATIVE_DAYS)
    annual_curtail_mwh = annualize_daily_value(frame["curtail_energy_mwh"], REPRESENTATIVE_DAYS)
    annual_shortage_mwh = annualize_daily_value(frame["shortage_energy_mwh"], REPRESENTATIVE_DAYS)
    annual_storage_throughput_mwh = annualize_daily_value(
        frame["storage_throughput_mwh"],
        REPRESENTATIVE_DAYS,
    )
    annual_cost_yuan = annualize_daily_value(frame["total_cost_yuan"], REPRESENTATIVE_DAYS)
    annual_shortage_hours = int(frame["shortage_hours"].sum() * REPRESENTATIVE_DAYS)
    return {
        "mode": label,
        "battery_capacity_mwh": float(frame["battery_capacity_mwh"].max()),
        "reference_scenario_id": reference_scenario_id,
        "storage_selection_rule": storage_selection_rule,
        "annual_ammonia_t": annual_ammonia_t,
        "annual_cost_yuan": annual_cost_yuan,
        "cost_per_ton_yuan_per_t": annual_cost_yuan / annual_ammonia_t if annual_ammonia_t > 0 else np.nan,
        "annual_re_energy_mwh": annual_re_mwh,
        "annual_load_energy_mwh": annual_load_mwh,
        "annual_curtail_energy_mwh": annual_curtail_mwh,
        "annual_shortage_energy_mwh": annual_shortage_mwh,
        "annual_shortage_hours": annual_shortage_hours,
        "annual_storage_throughput_mwh": annual_storage_throughput_mwh,
        "weighted_re_utilization_ratio": (annual_re_mwh - annual_curtail_mwh) / annual_re_mwh
        if annual_re_mwh > 0
        else np.nan,
        "avg_capacity_utilization_ratio": annual_ammonia_t
        / (BASE_PARAMETERS["ammonia_capacity_expanded_tpd"] * REPRESENTATIVE_YEAR_DAYS),
        "weighted_load_served_ratio": (annual_load_mwh - annual_shortage_mwh) / annual_load_mwh
        if annual_load_mwh > 0
        else np.nan,
    }


def build_problem4_annual_summary() -> pd.DataFrame:
    """Build annualized comparison records for problem four."""
    without_storage = load_required_csv(RESULTS_DIR / "problem4" / "offgrid_without_storage.csv")
    with_storage = load_required_csv(RESULTS_DIR / "problem4" / "offgrid_with_storage.csv")
    grid_reference = load_required_csv(RESULTS_DIR / "problem4" / "offgrid_grid_reference_economic.csv")
    annual_mode_summary = load_required_csv(RESULTS_DIR / "problem4" / "annual_mode_summary.csv")
    max_curtail_scenario_id = str(
        without_storage.loc[without_storage["curtail_energy_mwh"].idxmax(), "scenario_id"]
    )

    frame_by_mode = {
        "离网无储能": without_storage,
        "离网有储能（经济最优）": with_storage,
        "联网运行（同产量参考）": grid_reference,
    }
    selections = [
        ("离网无储能", "离网无储能", "不适用"),
        ("离网有储能（经济最优）", "离网有储能", STORAGE_SELECTION_RULE),
        ("联网运行（同产量参考）", "并网同产量参考", "与离网有储能（经济最优）相同年产量下的并网参考成本"),
    ]
    rows = []
    for source_mode, target_mode, selection_rule in selections:
        source_row = annual_mode_summary.loc[annual_mode_summary["mode"] == source_mode].iloc[0]
        source_frame = frame_by_mode[source_mode]
        rows.append(
            {
                "mode": target_mode,
                "battery_capacity_mwh": float(source_row["battery_capacity_mwh"]),
                "reference_scenario_id": max_curtail_scenario_id,
                "storage_selection_rule": selection_rule,
                "annual_ammonia_t": float(source_row["annual_ammonia_t"]),
                "annual_cost_yuan": float(source_row["annual_cost_yuan"]),
                "cost_per_ton_yuan_per_t": float(source_row["cost_per_ton_yuan_per_t"]),
                "annual_re_energy_mwh": float(source_row["annual_re_energy_mwh"]),
                "annual_load_energy_mwh": annualize_daily_value(source_frame["load_energy_mwh"], REPRESENTATIVE_DAYS),
                "annual_curtail_energy_mwh": float(source_row["annual_curtail_energy_mwh"]),
                "annual_shortage_energy_mwh": float(source_row["annual_shortage_energy_mwh"]),
                "annual_shortage_hours": int(source_row["annual_shortage_hours"]),
                "annual_storage_throughput_mwh": float(source_row["annual_storage_throughput_mwh"]),
                "weighted_re_utilization_ratio": float(source_row["annual_re_utilization_ratio"]),
                "avg_capacity_utilization_ratio": float(source_row["annual_capacity_utilization_ratio"]),
                "weighted_load_served_ratio": float(source_row["annual_load_served_ratio"]),
            }
        )
    return pd.DataFrame(rows)


def build_overall_summary() -> pd.DataFrame:
    """Build a compact multi-problem summary table for the README and paper."""
    problem1_summary = load_required_csv(RESULTS_DIR / "problem1" / "daily_summary.csv").iloc[0]
    problem1_metrics = load_required_csv(RESULTS_DIR / "problem1" / "green_metrics.csv").iloc[0]
    problem2_typical = load_required_csv(RESULTS_DIR / "problem2" / "typical_summary.csv")
    problem2_annual = load_required_csv(RESULTS_DIR / "problem2" / "summary.csv")
    problem3_annual = load_required_csv(RESULTS_DIR / "problem3" / "summary.csv")
    problem4_annual = build_problem4_annual_summary()

    problem2_typical_best = select_min_cost_feasible_case(
        problem2_typical,
        ["self_use_ratio_pass", "green_power_ratio_pass", "sell_ratio_pass"],
    )
    problem2_annual_min_cost = select_annual_min_cost_case(problem2_annual)
    problem2_annual_most_compliant = select_annual_most_compliant_case(problem2_annual)
    problem3_annual_min_cost = select_annual_min_cost_case(problem3_annual)
    problem3_annual_most_compliant = select_annual_most_compliant_case(problem3_annual)
    problem4_without = problem4_annual.loc[problem4_annual["mode"] == "离网无储能"].iloc[0]
    problem4_with = problem4_annual.loc[problem4_annual["mode"] == "离网有储能"].iloc[0]
    problem4_grid = problem4_annual.loc[problem4_annual["mode"] == "并网同产量参考"].iloc[0]

    rows = [
        {
            "case_id": "problem1_baseline",
            "problem": "问题一",
            "time_scope": "典型日",
            "operation_mode": "并网满负荷",
            "target_ammonia_tpd": float(problem1_summary["ammonia_output_t"]),
            "annual_ammonia_t": np.nan,
            "cost_per_ton_yuan_per_t": float(problem1_summary["cost_per_ton_yuan_per_t"]),
            "self_use_ratio": float(problem1_metrics["self_use_ratio"]),
            "green_power_ratio": float(problem1_metrics["green_power_ratio"]),
            "sell_ratio": float(problem1_metrics["sell_ratio"]),
            "all_satisfied_days": np.nan,
            "partial_satisfied_days": np.nan,
            "none_satisfied_days": np.nan,
            "battery_capacity_mwh": 0.0,
            "policy_status": "典型日仅绿电比例达标",
            "note": "36 t/day 满负荷基准工况",
        },
        {
            "case_id": "problem2_typical_best_compliant",
            "problem": "问题二",
            "time_scope": "典型日",
            "operation_mode": "并网离散启停",
            "target_ammonia_tpd": float(problem2_typical_best["target_ammonia_tpd"]),
            "annual_ammonia_t": np.nan,
            "cost_per_ton_yuan_per_t": float(problem2_typical_best["cost_per_ton_yuan_per_t"]),
            "self_use_ratio": float(problem2_typical_best["self_use_ratio"]),
            "green_power_ratio": float(problem2_typical_best["green_power_ratio"]),
            "sell_ratio": float(problem2_typical_best["sell_ratio"]),
            "all_satisfied_days": np.nan,
            "partial_satisfied_days": np.nan,
            "none_satisfied_days": np.nan,
            "battery_capacity_mwh": 0.0,
            "policy_status": "三项指标全部满足",
            "note": "问题二（1）典型场景下的最低吨氨成本达标方案",
        },
        {
            "case_id": "problem2_annual_min_cost",
            "problem": "问题二",
            "time_scope": "全年 24 场景",
            "operation_mode": "并网离散启停",
            "target_ammonia_tpd": float(problem2_annual_min_cost["target_ammonia_tpd"]),
            "annual_ammonia_t": float(problem2_annual_min_cost["annual_total_ammonia_t"]),
            "cost_per_ton_yuan_per_t": float(problem2_annual_min_cost["annual_cost_per_ton_yuan_per_t"]),
            "self_use_ratio": float(problem2_annual_min_cost["weighted_self_use_ratio"]),
            "green_power_ratio": float(problem2_annual_min_cost["weighted_green_power_ratio"]),
            "sell_ratio": float(problem2_annual_min_cost["weighted_sell_ratio"]),
            "all_satisfied_days": int(problem2_annual_min_cost["all_satisfied_days"]),
            "partial_satisfied_days": int(problem2_annual_min_cost["partial_satisfied_days"]),
            "none_satisfied_days": int(problem2_annual_min_cost["none_satisfied_days"]),
            "battery_capacity_mwh": 0.0,
            "policy_status": "全年场景统计口径",
            "note": "问题二（2）全年 24 场景下年加权吨氨成本最低",
        },
        {
            "case_id": "problem2_annual_most_compliant",
            "problem": "问题二",
            "time_scope": "全年 24 场景",
            "operation_mode": "并网离散启停",
            "target_ammonia_tpd": float(problem2_annual_most_compliant["target_ammonia_tpd"]),
            "annual_ammonia_t": float(problem2_annual_most_compliant["annual_total_ammonia_t"]),
            "cost_per_ton_yuan_per_t": float(problem2_annual_most_compliant["annual_cost_per_ton_yuan_per_t"]),
            "self_use_ratio": float(problem2_annual_most_compliant["weighted_self_use_ratio"]),
            "green_power_ratio": float(problem2_annual_most_compliant["weighted_green_power_ratio"]),
            "sell_ratio": float(problem2_annual_most_compliant["weighted_sell_ratio"]),
            "all_satisfied_days": int(problem2_annual_most_compliant["all_satisfied_days"]),
            "partial_satisfied_days": int(problem2_annual_most_compliant["partial_satisfied_days"]),
            "none_satisfied_days": int(problem2_annual_most_compliant["none_satisfied_days"]),
            "battery_capacity_mwh": 0.0,
            "policy_status": "全年场景统计口径",
            "note": "问题二（2）全年三项指标全达标天数最多",
        },
        {
            "case_id": "problem3_annual_min_cost",
            "problem": "问题三",
            "time_scope": "全年 24 场景",
            "operation_mode": "并网连续调节",
            "target_ammonia_tpd": float(problem3_annual_min_cost["target_ammonia_tpd"]),
            "annual_ammonia_t": float(problem3_annual_min_cost["annual_total_ammonia_t"]),
            "cost_per_ton_yuan_per_t": float(problem3_annual_min_cost["annual_cost_per_ton_yuan_per_t"]),
            "self_use_ratio": float(problem3_annual_min_cost["weighted_self_use_ratio"]),
            "green_power_ratio": float(problem3_annual_min_cost["weighted_green_power_ratio"]),
            "sell_ratio": float(problem3_annual_min_cost["weighted_sell_ratio"]),
            "all_satisfied_days": int(problem3_annual_min_cost["all_satisfied_days"]),
            "partial_satisfied_days": int(problem3_annual_min_cost["partial_satisfied_days"]),
            "none_satisfied_days": int(problem3_annual_min_cost["none_satisfied_days"]),
            "battery_capacity_mwh": 0.0,
            "policy_status": "全年场景统计口径",
            "note": "问题三全年 24 场景下年加权吨氨成本最低",
        },
        {
            "case_id": "problem3_annual_most_compliant",
            "problem": "问题三",
            "time_scope": "全年 24 场景",
            "operation_mode": "并网连续调节",
            "target_ammonia_tpd": float(problem3_annual_most_compliant["target_ammonia_tpd"]),
            "annual_ammonia_t": float(problem3_annual_most_compliant["annual_total_ammonia_t"]),
            "cost_per_ton_yuan_per_t": float(problem3_annual_most_compliant["annual_cost_per_ton_yuan_per_t"]),
            "self_use_ratio": float(problem3_annual_most_compliant["weighted_self_use_ratio"]),
            "green_power_ratio": float(problem3_annual_most_compliant["weighted_green_power_ratio"]),
            "sell_ratio": float(problem3_annual_most_compliant["weighted_sell_ratio"]),
            "all_satisfied_days": int(problem3_annual_most_compliant["all_satisfied_days"]),
            "partial_satisfied_days": int(problem3_annual_most_compliant["partial_satisfied_days"]),
            "none_satisfied_days": int(problem3_annual_most_compliant["none_satisfied_days"]),
            "battery_capacity_mwh": 0.0,
            "policy_status": "全年场景统计口径",
            "note": "问题三全年三项指标全达标天数最多",
        },
        {
            "case_id": "problem4_without_storage",
            "problem": "问题四",
            "time_scope": "全年 24 场景",
            "operation_mode": "离网无储能",
            "target_ammonia_tpd": np.nan,
            "annual_ammonia_t": float(problem4_without["annual_ammonia_t"]),
            "cost_per_ton_yuan_per_t": float(problem4_without["cost_per_ton_yuan_per_t"]),
            "self_use_ratio": np.nan,
            "green_power_ratio": np.nan,
            "sell_ratio": np.nan,
            "all_satisfied_days": np.nan,
            "partial_satisfied_days": np.nan,
            "none_satisfied_days": np.nan,
            "battery_capacity_mwh": float(problem4_without["battery_capacity_mwh"]),
            "policy_status": "离网情形不适用",
            "note": "24 场景代表年的离网无储能结果",
        },
        {
            "case_id": "problem4_with_storage",
            "problem": "问题四",
            "time_scope": "全年 24 场景",
            "operation_mode": "离网有储能",
            "target_ammonia_tpd": np.nan,
            "annual_ammonia_t": float(problem4_with["annual_ammonia_t"]),
            "cost_per_ton_yuan_per_t": float(problem4_with["cost_per_ton_yuan_per_t"]),
            "self_use_ratio": np.nan,
            "green_power_ratio": np.nan,
            "sell_ratio": np.nan,
            "all_satisfied_days": np.nan,
            "partial_satisfied_days": np.nan,
            "none_satisfied_days": np.nan,
            "battery_capacity_mwh": float(problem4_with["battery_capacity_mwh"]),
            "policy_status": "离网情形不适用",
            "note": f"{STORAGE_SELECTION_RULE}，选取场景 {problem4_with['reference_scenario_id']}",
        },
        {
            "case_id": "problem4_grid_reference",
            "problem": "问题四",
            "time_scope": "全年 24 场景",
            "operation_mode": "并网同产量参考",
            "target_ammonia_tpd": np.nan,
            "annual_ammonia_t": float(problem4_grid["annual_ammonia_t"]),
            "cost_per_ton_yuan_per_t": float(problem4_grid["cost_per_ton_yuan_per_t"]),
            "self_use_ratio": np.nan,
            "green_power_ratio": np.nan,
            "sell_ratio": np.nan,
            "all_satisfied_days": np.nan,
            "partial_satisfied_days": np.nan,
            "none_satisfied_days": np.nan,
            "battery_capacity_mwh": 0.0,
            "policy_status": "并网参考",
            "note": "与离网有储能相同年产量下的并网成本参照",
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
    problem4_annual = outputs["problem4_annual_summary"]
    payload = {
        "cases": int(len(overall)),
        "problem2_typical_best_compliant_tpd": float(
            overall.loc[
                overall["case_id"] == "problem2_typical_best_compliant",
                "target_ammonia_tpd",
            ].iloc[0]
        ),
        "problem2_annual_min_cost_tpd": float(
            overall.loc[overall["case_id"] == "problem2_annual_min_cost", "target_ammonia_tpd"].iloc[0]
        ),
        "problem3_annual_min_cost_tpd": float(
            overall.loc[overall["case_id"] == "problem3_annual_min_cost", "target_ammonia_tpd"].iloc[0]
        ),
        "problem4_selected_storage_capacity_mwh": float(
            problem4_annual.loc[
                problem4_annual["mode"] == "离网有储能",
                "battery_capacity_mwh",
            ].iloc[0]
        ),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

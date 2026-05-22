"""Stage 02: generate final paper tables in multiple export formats."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from electrician_cup.paper_support import (
    TABLE_SPECS,
    ensure_report_directories,
    export_table_bundle,
    fmt,
    load_pipeline_context,
    mode_row,
    pct,
)


def build_table4_1() -> pd.DataFrame:
    """Build the symbol-definition table."""

    return pd.DataFrame(
        [
            ["t", "小时索引，t=0,1,…,23", "h"],
            ["Pwind(t)", "风电功率", "MW"],
            ["Ppv(t)", "光伏功率", "MW"],
            ["PRE(t)", "新能源总出力", "MW"],
            ["Pload(t)", "常规电负荷", "MW"],
            ["Ptotal_rated", "扩容后电氢氨工艺额定总功率", "MW"],
            ["Pbuy(t)", "购电功率", "MW"],
            ["Psell(t)", "上网功率", "MW"],
            ["u(t)", "离散启停决策变量", "-"],
            ["alpha(t)", "连续调节负荷率", "-"],
            ["Wtotal", "日总用电量", "MWh"],
            ["WRE", "日新能源发电量", "MWh"],
            ["Wbuy", "日购电量", "MWh"],
            ["Wsell", "日上网电量", "MWh"],
            ["R1", "新能源自发自用比例", "-"],
            ["R2", "总用电量绿电比例", "-"],
            ["R3", "新能源上网比例", "-"],
            ["QNH3", "日产氨量", "t"],
            ["Cton", "吨氨成本", "元/t"],
            ["Cbat", "储能投资与运维成本", "元"],
            ["E(t)", "储能荷电状态", "MWh"],
            ["c(t)", "时段购电价格", "元/kWh"],
        ],
        columns=["符号", "含义", "单位"],
    )


def build_table5_2(context: dict[str, object]) -> pd.DataFrame:
    """Build the problem-one indicator table."""

    daily = context["problem1_daily"].iloc[0]
    metrics = context["problem1_metrics"].iloc[0]
    return pd.DataFrame(
        [
            ["总用电量 / MWh", fmt(daily["total_energy_mwh"]), "-", "-"],
            ["新能源发电量 / MWh", fmt(daily["re_energy_mwh"], 3), "-", "-"],
            ["网购电量 / MWh", fmt(daily["buy_energy_mwh"], 4), "-", "-"],
            ["上网电量 / MWh", fmt(daily["sell_energy_mwh"], 4), "-", "-"],
            ["R1 自发自用比例", pct(metrics["self_use_ratio"]), ">60%", "否" if not metrics["self_use_ratio_pass"] else "是"],
            ["R2 总用电量绿电比例", pct(metrics["green_power_ratio"]), ">30%", "是" if metrics["green_power_ratio_pass"] else "否"],
            ["R3 新能源上网比例", pct(metrics["sell_ratio"]), "<20%", "否" if not metrics["sell_ratio_pass"] else "是"],
            ["吨氨成本 / (元/t)", fmt(daily["cost_per_ton_yuan_per_t"]), "-", "-"],
        ],
        columns=["指标名称", "计算值", "阈值要求", "是否满足"],
    )


def build_table6_3(context: dict[str, object]) -> pd.DataFrame:
    """Build the problem-two typical-day summary table."""

    df = context["problem2_typical"].copy().sort_values("target_ammonia_tpd", ascending=False)
    return pd.DataFrame(
        {
            "日产量 / (t/d)": df["target_ammonia_tpd"].astype(int),
            "开机时长 / h": df["on_hours"].astype(int),
            "吨氨成本 / (元/t)": df["cost_per_ton_yuan_per_t"].map(lambda v: fmt(v)),
            "R1": df["self_use_ratio"].map(pct),
            "R2": df["green_power_ratio"].map(pct),
            "R3": df["sell_ratio"].map(pct),
            "全部达标": df["green_status"].map(lambda v: "是" if v == "全满足" else "否"),
        }
    )


def build_table6_4(context: dict[str, object]) -> pd.DataFrame:
    """Build the problem-two annual summary table."""

    df = context["problem2_annual"].copy().sort_values("target_ammonia_tpd", ascending=False)
    return pd.DataFrame(
        {
            "日产量 / (t/d)": df["target_ammonia_tpd"].astype(int),
            "全年吨氨成本 / (元/t)": df["annual_cost_per_ton_yuan_per_t"].map(lambda v: fmt(v)),
            "全满足场景": df["all_satisfied_scenarios"].astype(int),
            "部分满足场景": df["partial_satisfied_scenarios"].astype(int),
            "全不满足场景": df["none_satisfied_scenarios"].astype(int),
        }
    )


def build_table7_5(context: dict[str, object]) -> pd.DataFrame:
    """Build the problem-three annual summary table."""

    df = context["problem3_annual"].copy().sort_values("target_ammonia_tpd", ascending=False)
    return pd.DataFrame(
        {
            "日产量 / (t/d)": df["target_ammonia_tpd"].astype(int),
            "年均吨氨成本 / (元/t)": df["annual_cost_per_ton_yuan_per_t"].map(lambda v: fmt(v)),
            "全满足场景": df["all_satisfied_scenarios"].astype(int),
            "部分满足场景": df["partial_satisfied_scenarios"].astype(int),
            "全不满足场景": df["none_satisfied_scenarios"].astype(int),
        }
    )


def build_table7_6(context: dict[str, object]) -> pd.DataFrame:
    """Build the problem-two versus problem-three comparison table."""

    p2 = context["problem2_annual"].set_index("target_ammonia_tpd")
    p3 = context["problem3_annual"].set_index("target_ammonia_tpd")
    targets = sorted(p2.index.tolist(), reverse=True)
    rows = []
    for target in targets:
        q2 = float(p2.loc[target, "annual_cost_per_ton_yuan_per_t"])
        q3 = float(p3.loc[target, "annual_cost_per_ton_yuan_per_t"])
        delta = q2 - q3
        rows.append(
            {
                "日产量 / (t/d)": int(target),
                "Q2成本 / (元/t)": fmt(q2),
                "Q3成本 / (元/t)": fmt(q3),
                "成本降低 / (元/t)": fmt(delta),
                "降幅": pct(delta / q2 if q2 > 0 else 0.0),
            }
        )
    return pd.DataFrame(rows)


def build_table8_7(context: dict[str, object]) -> pd.DataFrame:
    """Build the grid/off-grid economic comparison table."""

    mode_summary = context["problem4_mode_summary"]
    grid = mode_row(mode_summary, "联网运行（同产量参考）")
    offgrid_no = mode_row(mode_summary, "离网无储能")
    offgrid_yes = mode_row(mode_summary, "离网有储能（经济最优）")
    return pd.DataFrame(
        {
            "指标": ["吨氨成本 / (元/t)", "年产氨总量 / t", "年均产能利用率", "储能容量 / MWh"],
            "联网运行": [
                fmt(grid["cost_per_ton_yuan_per_t"]),
                fmt(grid["annual_ammonia_t"]),
                pct(grid["annual_capacity_utilization_ratio"]),
                fmt(grid["battery_capacity_mwh"]),
            ],
            "离网无储能": [
                fmt(offgrid_no["cost_per_ton_yuan_per_t"]),
                fmt(offgrid_no["annual_ammonia_t"]),
                pct(offgrid_no["annual_capacity_utilization_ratio"]),
                fmt(offgrid_no["battery_capacity_mwh"]),
            ],
            "离网有储能": [
                fmt(offgrid_yes["cost_per_ton_yuan_per_t"]),
                fmt(offgrid_yes["annual_ammonia_t"]),
                pct(offgrid_yes["annual_capacity_utilization_ratio"]),
                fmt(offgrid_yes["battery_capacity_mwh"]),
            ],
        }
    )


def main() -> int:
    """Generate all required core paper tables."""

    ensure_report_directories()
    context = load_pipeline_context()
    tables = {
        "table4_1_symbols": build_table4_1(),
        "table5_2_problem1_indicators": build_table5_2(context),
        "table6_3_problem2_typical_day": build_table6_3(context),
        "table6_4_problem2_annual": build_table6_4(context),
        "table7_5_problem3_annual": build_table7_5(context),
        "table7_6_problem2_vs_problem3": build_table7_6(context),
        "table8_7_grid_offgrid_comparison": build_table8_7(context),
    }

    outputs = {}
    for stem, frame in tables.items():
        outputs[stem] = {key: str(path) for key, path in export_table_bundle(frame, stem).items()}

    print(json.dumps(outputs, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

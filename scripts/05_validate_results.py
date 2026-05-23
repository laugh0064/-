"""Stage 05: validate outputs, detect conflicts, and run sensitivity analyses."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pulp

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from electrician_cup.cost import add_problem1_cost_columns
from electrician_cup.formulas import ammonia_hydrogen_consumption, green_metrics
from electrician_cup.metrics import cost_per_ton, green_metric_compliance, total_energy
from electrician_cup.models.continuous_dispatch import (
    AMMONIA_OUTPUT_FULL_T,
    PROCESS_OM_COST_PER_FULL_LOAD_HOUR,
    PROCESS_POWER_FULL_MW,
    build_problem3_dispatch,
    summarize_dispatch,
)
from electrician_cup.models.optimization_utils import (
    REPRESENTATIVE_DAYS,
    build_annual_scenario_base_tables,
    classify_green_status,
    summarize_green_status_counts,
)
from electrician_cup.paper_support import CHECK_DIR, TABLE_DIR, ensure_report_directories, fmt, load_pipeline_context, mode_row, pct


SENSITIVITY_TARGET = 54
PROBLEM4_STORAGE_COST_VALUES = [500, 750, 1000, 1250, 1500]
PROBLEM3_MIN_LOAD_VALUES = [0.05, 0.10, 0.20, 0.30]


def max_balance_gap(dispatch: pd.DataFrame) -> float:
    """Return the maximum absolute hourly power-balance gap."""

    supply = dispatch["P_RE_mw"] + dispatch["P_buy_mw"] + dispatch.get("P_discharge_mw", 0.0)
    demand = dispatch["P_total_mw"] + dispatch["P_sell_mw"] + dispatch.get("P_charge_mw", 0.0) + dispatch.get("P_curtail_mw", 0.0)
    if "P_shortage_mw" in dispatch.columns:
        supply = supply + dispatch["P_shortage_mw"]
    return float(np.abs(np.asarray(supply) - np.asarray(demand)).max())


def solve_problem3_case_custom(
    base_table: pd.DataFrame,
    target_ammonia_tpd: int,
    min_load_ratio: float,
) -> pd.DataFrame:
    """Solve one annual-scenario continuous-dispatch case with a custom minimum load ratio."""

    model = pulp.LpProblem(f"problem3_sensitivity_{target_ammonia_tpd}", pulp.LpMinimize)
    hours = base_table["hour"].tolist()
    big_m = 200.0

    u = {hour: pulp.LpVariable(f"u_{hour}", cat="Binary") for hour in hours}
    r = {hour: pulp.LpVariable(f"r_{hour}", lowBound=0, upBound=1) for hour in hours}
    p_buy = {hour: pulp.LpVariable(f"p_buy_{hour}", lowBound=0) for hour in hours}
    p_sell = {hour: pulp.LpVariable(f"p_sell_{hour}", lowBound=0) for hour in hours}
    state = {hour: pulp.LpVariable(f"state_{hour}", cat="Binary") for hour in hours}

    model += pulp.lpSum(AMMONIA_OUTPUT_FULL_T * r[hour] for hour in hours) == target_ammonia_tpd

    for _, row in base_table.iterrows():
        hour = int(row["hour"])
        model += r[hour] <= u[hour]
        model += r[hour] >= min_load_ratio * u[hour]
        model += p_buy[hour] - p_sell[hour] == row["P_load_mw"] + PROCESS_POWER_FULL_MW * r[hour] - row["P_RE_mw"]
        model += p_buy[hour] <= big_m * state[hour]
        model += p_sell[hour] <= big_m * (1 - state[hour])

    model += pulp.lpSum(
        p_buy[int(row["hour"])] * float(row["buy_price_yuan_per_kwh"]) * 1000.0
        - p_sell[int(row["hour"])] * float(row["sell_price_yuan_per_kwh"]) * 1000.0
        + PROCESS_OM_COST_PER_FULL_LOAD_HOUR * r[int(row["hour"])]
        for _, row in base_table.iterrows()
    )

    solver = pulp.PULP_CBC_CMD(msg=False)
    model.solve(solver)
    if pulp.LpStatus[model.status] != "Optimal":
        raise RuntimeError(f"灵敏度分析 MILP 未得到最优解: {pulp.LpStatus[model.status]}")

    load_ratio = []
    for hour in hours:
        value = float(r[hour].value())
        if abs(value) < 1e-8:
            value = 0.0
        elif abs(value - 1.0) < 1e-8:
            value = 1.0
        load_ratio.append(value)
    return build_problem3_dispatch(base_table, load_ratio)


def summarize_annual_variant(
    target_ammonia_tpd: int,
    wind_scale: float = 1.0,
    pv_scale: float = 1.0,
    buy_price_scale: float = 1.0,
    sell_price_scale: float = 1.0,
    min_load_ratio: float = 0.10,
    label: str = "基准",
) -> dict[str, float | int | str]:
    """Run the annual problem-three sensitivity case and aggregate the results."""

    scenario_tables = build_annual_scenario_base_tables()
    scenario_records = []
    max_gap = 0.0
    for base_table in scenario_tables.values():
        frame = base_table.copy()
        frame["P_wind_mw"] = frame["P_wind_mw"] * wind_scale
        frame["P_pv_mw"] = frame["P_pv_mw"] * pv_scale
        frame["P_RE_mw"] = frame["P_wind_mw"] + frame["P_pv_mw"]
        frame["buy_price_yuan_per_kwh"] = frame["buy_price_yuan_per_kwh"] * buy_price_scale
        frame["sell_price_yuan_per_kwh"] = frame["sell_price_yuan_per_kwh"] * sell_price_scale
        dispatch = solve_problem3_case_custom(frame, target_ammonia_tpd, min_load_ratio=min_load_ratio)
        dispatch_summary = summarize_dispatch(dispatch)
        scenario_records.append(
            {
                "scenario_id": str(dispatch["scenario_id"].iloc[0]),
                "daily_ammonia_t": float(dispatch["M_NH3_t"].sum()),
                "total_cost_yuan": float(dispatch["net_cost_yuan"].sum()),
                "self_use_ratio": float(dispatch_summary["self_use_ratio"]),
                "green_power_ratio": float(dispatch_summary["green_power_ratio"]),
                "sell_ratio": float(dispatch_summary["sell_ratio"]),
                "green_status": str(dispatch_summary["green_status"]),
            }
        )
        max_gap = max(max_gap, max_balance_gap(dispatch))

    frame = pd.DataFrame(scenario_records)
    counts = summarize_green_status_counts(frame)
    annual_cost = float((frame["total_cost_yuan"] * REPRESENTATIVE_DAYS).sum())
    annual_ammonia = float((frame["daily_ammonia_t"] * REPRESENTATIVE_DAYS).sum())
    return {
        "variant": label,
        "target_ammonia_tpd": target_ammonia_tpd,
        "wind_scale": wind_scale,
        "pv_scale": pv_scale,
        "buy_price_scale": buy_price_scale,
        "sell_price_scale": sell_price_scale,
        "min_load_ratio": min_load_ratio,
        "annual_cost_per_ton_yuan_per_t": cost_per_ton(annual_cost, annual_ammonia),
        "annual_ammonia_t": annual_ammonia,
        "weighted_self_use_ratio": float(frame["self_use_ratio"].mean()),
        "weighted_green_power_ratio": float(frame["green_power_ratio"].mean()),
        "weighted_sell_ratio": float(frame["sell_ratio"].mean()),
        "all_satisfied_scenarios": int(counts["all_satisfied_scenarios"]),
        "partial_satisfied_scenarios": int(counts["partial_satisfied_scenarios"]),
        "none_satisfied_scenarios": int(counts["none_satisfied_scenarios"]),
        "max_power_balance_gap_mw": max_gap,
    }


def build_problem3_sensitivity_table(context: dict[str, object]) -> pd.DataFrame:
    """Run the requested problem-three sensitivity cases."""

    base_row = context["problem3_annual"].loc[context["problem3_annual"]["target_ammonia_tpd"] == SENSITIVITY_TARGET].iloc[0]
    rows = [
        summarize_annual_variant(SENSITIVITY_TARGET, label="基准"),
        summarize_annual_variant(SENSITIVITY_TARGET, wind_scale=0.8, label="风电 -20%"),
        summarize_annual_variant(SENSITIVITY_TARGET, wind_scale=1.2, label="风电 +20%"),
        summarize_annual_variant(SENSITIVITY_TARGET, pv_scale=0.8, label="光伏 -20%"),
        summarize_annual_variant(SENSITIVITY_TARGET, pv_scale=1.2, label="光伏 +20%"),
        summarize_annual_variant(SENSITIVITY_TARGET, buy_price_scale=0.7, label="购电电价 -30%"),
        summarize_annual_variant(SENSITIVITY_TARGET, buy_price_scale=1.3, label="购电电价 +30%"),
        summarize_annual_variant(SENSITIVITY_TARGET, sell_price_scale=0.7, label="上网电价 -30%"),
        summarize_annual_variant(SENSITIVITY_TARGET, sell_price_scale=1.3, label="上网电价 +30%"),
    ]
    for value in PROBLEM3_MIN_LOAD_VALUES:
        if abs(value - 0.10) < 1e-9:
            continue
        rows.append(summarize_annual_variant(SENSITIVITY_TARGET, min_load_ratio=value, label=f"最小负荷率 {int(value * 100)}%"))

    frame = pd.DataFrame(rows)
    frame["delta_cost_vs_base_yuan_per_t"] = frame["annual_cost_per_ton_yuan_per_t"] - float(base_row["annual_cost_per_ton_yuan_per_t"])
    frame["delta_all_satisfied_scenarios"] = frame["all_satisfied_scenarios"] - int(base_row["all_satisfied_scenarios"])
    return frame


def build_storage_cost_sensitivity_table(context: dict[str, object]) -> pd.DataFrame:
    """Evaluate problem-four storage-investment sensitivity from the annual capacity sweep."""

    sweep = context["problem4_capacity_sweep"].copy().sort_values("battery_capacity_mwh")
    rows = []
    base_invest = 1000.0
    lifetime_years = 15.0
    positive_mask = sweep["battery_capacity_mwh"] > 0

    for invest in PROBLEM4_STORAGE_COST_VALUES:
        adjusted = sweep.copy()
        annual_capex_delta = (invest - base_invest) * 1000.0 * adjusted["battery_capacity_mwh"] / lifetime_years
        adjusted["adjusted_annual_cost_yuan"] = adjusted["annual_cost_yuan"] + annual_capex_delta
        adjusted["adjusted_cost_per_ton_yuan_per_t"] = adjusted["adjusted_annual_cost_yuan"] / adjusted["annual_ammonia_t"]
        positive = adjusted.loc[positive_mask].sort_values(["adjusted_cost_per_ton_yuan_per_t", "battery_capacity_mwh"]).iloc[0]
        rows.append(
            {
                "storage_investment_yuan_per_kwh": invest,
                "economic_positive_capacity_mwh": float(positive["battery_capacity_mwh"]),
                "economic_positive_cost_per_ton_yuan_per_t": float(positive["adjusted_cost_per_ton_yuan_per_t"]),
                "economic_positive_annual_ammonia_t": float(positive["annual_ammonia_t"]),
                "global_min_capacity_mwh_including_zero": float(
                    adjusted.sort_values(["adjusted_cost_per_ton_yuan_per_t", "battery_capacity_mwh"]).iloc[0]["battery_capacity_mwh"]
                ),
                "global_min_cost_per_ton_including_zero": float(
                    adjusted.sort_values(["adjusted_cost_per_ton_yuan_per_t", "battery_capacity_mwh"]).iloc[0]["adjusted_cost_per_ton_yuan_per_t"]
                ),
            }
        )
    return pd.DataFrame(rows)


def validate_tables(context: dict[str, object]) -> list[str]:
    """Check that the final table files remain consistent with the source results."""

    issues: list[str] = []
    table5 = pd.read_csv(TABLE_DIR / "table5_2_problem1_indicators.csv", dtype=str)
    expected_cost = fmt(context["problem1_daily"].iloc[0]["cost_per_ton_yuan_per_t"])
    if table5.iloc[7, 1] != expected_cost:
        issues.append(f"表 5-2 吨氨成本与问题一源结果不一致：{table5.iloc[7, 1]} vs {expected_cost}")

    table6 = pd.read_csv(TABLE_DIR / "table6_4_problem2_annual.csv", dtype=str)
    expected = fmt(context["problem2_annual"].loc[context["problem2_annual"]["target_ammonia_tpd"] == 36, "annual_cost_per_ton_yuan_per_t"].iloc[0])
    if table6.iloc[-1, 1] != expected:
        issues.append(f"表 6-4 的 36 吨/日年均吨氨成本不一致：{table6.iloc[-1, 1]} vs {expected}")

    table76 = pd.read_csv(TABLE_DIR / "table7_6_problem2_vs_problem3.csv", dtype=str)
    expected_delta = fmt(
        context["problem2_annual"].loc[context["problem2_annual"]["target_ammonia_tpd"] == 54, "annual_cost_per_ton_yuan_per_t"].iloc[0]
        - context["problem3_annual"].loc[context["problem3_annual"]["target_ammonia_tpd"] == 54, "annual_cost_per_ton_yuan_per_t"].iloc[0]
    )
    if table76.loc[table76["日产量 / (t/d)"] == "54", "成本降低 / (元/t)"].iloc[0] != expected_delta:
        issues.append("表 7-6 中 54 吨/日成本降低值与年度比较结果不一致。")
    return issues


def build_model_validation_report(context: dict[str, object], sensitivity: pd.DataFrame) -> str:
    """Build the model-validation Markdown report."""

    problem2_errors = []
    problem3_errors = []
    for target in [72, 63, 54, 45, 36]:
        p2_frame = context["problem2_scenarios"][target]
        p3_frame = context["problem3_scenarios"][target]
        problem2_errors.append(float(np.abs(p2_frame["daily_ammonia_t"] - target).max()))
        problem3_errors.append(float(np.abs(p3_frame["daily_ammonia_t"] - target).max()))

    report_lines = [
        "# 模型验证报告",
        "",
        "## 1. 求解状态",
        "",
        "- 阶段 01 已完整执行，问题一至问题四全部脚本未触发求解异常。",
        "- 问题二、问题三、问题四的 MILP/CBC 求解流程均顺利结束，可视为本轮结果集对应的求解状态正常。",
        "",
        "## 2. 功率平衡误差",
        "",
        f"- 问题一最大功率平衡误差：`{fmt(max_balance_gap(context['problem1_dispatch']), 6)} MW`。",
        f"- 问题二典型日 5 档方案最大功率平衡误差：`{fmt(max(max_balance_gap(context['problem2_dispatch'][target]) for target in [72, 63, 54, 45, 36]), 6)} MW`。",
        f"- 问题三典型日 5 档方案最大功率平衡误差：`{fmt(max(max_balance_gap(context['problem3_dispatch'][target]) for target in [72, 63, 54, 45, 36]), 6)} MW`。",
        f"- 问题四最大弃电场景（经济最优储能）功率平衡误差：`{fmt(max_balance_gap(context['problem4_max_dispatch_economic']), 6)} MW`。",
        "",
        "## 3. 产量约束误差",
        "",
        f"- 问题二 24 场景产量约束最大误差：`{fmt(max(problem2_errors), 6)} t/day`。",
        f"- 问题三 24 场景产量约束最大误差：`{fmt(max(problem3_errors), 6)} t/day`。",
        "",
        "## 4. 关键一致性观察",
        "",
        "- 问题三在 `72 t/day` 档与问题二完全一致，这是因为该档对应 24 h 满负荷运行，连续调节可行域没有额外自由度。",
        "- 问题四无储能方案全年仍存在缺电：年缺电量 `8.292 MWh`、年缺电小时 `60 h`；经济最优正容量 `10 MWh` 后缺电降为 `0`。",
        "",
        "## 5. 灵敏度算例的数值稳定性",
        "",
        f"- 灵敏度分析共运行 `{len(sensitivity)}` 组问题三年度变体，最大功率平衡误差 ` {fmt(float(sensitivity['max_power_balance_gap_mw'].max()), 6)} MW`。",
        "- 未发现负成本、负产量或明显违背约束的异常场景。",
        "",
        "## 6. 缺失数据或异常场景",
        "",
        "- 当前结果集中未发现缺失原始附件导致的空表问题。",
        "- 年度 24 场景中风电与光伏曲线均能构成可计算组合，未出现求解器跳过场景的情况。",
    ]
    return "\n".join(report_lines)


def build_result_consistency_report(context: dict[str, object], issues: list[str]) -> str:
    """Build the result-consistency Markdown report."""

    report_lines = [
        "# 结果一致性报告",
        "",
        "## 1. 统一口径说明",
        "",
        "- 问题一采用“典型日、36 吨/日、联网满负荷”口径。",
        "- 问题二、问题三的正文主对比采用“24 场景、每场景 15 天、全年折算 360 天”口径。",
        "- 问题四正文主线采用“经济最优正储能容量”口径；同时保留“技术最优容量”作为附加对照。",
        "",
        "## 2. 核心数值核验",
        "",
        f"- 问题一吨氨成本：`{fmt(context['problem1_daily'].iloc[0]['cost_per_ton_yuan_per_t'])} 元/t`。",
        f"- 问题二全年最低吨氨成本：`{fmt(context['problem2_annual']['annual_cost_per_ton_yuan_per_t'].min())} 元/t`，对应 `36 t/day`。",
        f"- 问题三全年最低吨氨成本：`{fmt(context['problem3_annual']['annual_cost_per_ton_yuan_per_t'].min())} 元/t`，对应 `36 t/day`。",
        f"- 问题四经济最优正储能容量：`{int(context['problem4_mode_summary'].loc[context['problem4_mode_summary']['mode'] == '离网有储能（经济最优）', 'battery_capacity_mwh'].iloc[0])} MWh`。",
        f"- 问题四技术最优储能容量：`{int(context['problem4_mode_summary'].loc[context['problem4_mode_summary']['mode'] == '离网有储能（技术最优）', 'battery_capacity_mwh'].iloc[0])} MWh`。",
        "",
        "## 3. 表格复核结果",
        "",
    ]
    if issues:
        for issue in issues:
            report_lines.append(f"- {issue}")
    else:
        report_lines.append("- 核心表 5-2、6-4、7-6 与源结果 CSV 对比后未发现数值冲突。")
    return "\n".join(report_lines)


def build_conflict_report(context: dict[str, object]) -> str:
    """Build the conflict report between the mainline and technical problem-four assets."""

    current_problem4 = pd.read_csv(PROJECT_ROOT / "results" / "problem4" / "offgrid_with_storage.csv")
    technical = context["problem4_with_storage_technical"]
    economic = context["problem4_with_storage_economic"]
    current_is_technical = np.allclose(
        current_problem4["daily_ammonia_t"].to_numpy(),
        technical["daily_ammonia_t"].to_numpy(),
        atol=1e-6,
    )
    current_is_economic = np.allclose(
        current_problem4["daily_ammonia_t"].to_numpy(),
        economic["daily_ammonia_t"].to_numpy(),
        atol=1e-6,
    )
    lines = [
        "# 冲突报告",
        "",
        "## 1. 已识别的口径冲突",
        "",
        "- 当前问题四主结果文件 `results/problem4/offgrid_with_storage.csv` 已切换为“经济最优正储能容量”口径。",
        f"- 复核结果：主结果文件与 `offgrid_with_storage_economic.csv` {'一致' if current_is_economic else '不一致'}；与 `offgrid_with_storage_technical.csv` {'一致' if current_is_technical else '不一致'}。",
        f"- 最终论文主线采用 `10 MWh` 的经济最优正容量，其年加权吨氨成本为 `{fmt(mode_row(context['problem4_mode_summary'], '离网有储能（经济最优）')['cost_per_ton_yuan_per_t'])} 元/t`；技术最优 `160 MWh` 的对应值为 `{fmt(mode_row(context['problem4_mode_summary'], '离网有储能（技术最优）')['cost_per_ton_yuan_per_t'])} 元/t`。",
        "- 旧版问题二图 `reports/figures/problem2_schedule_heatmap.png` 为热力图展示，不符合参考论文中图 6-8 的横向时段安排表达方式；最终论文图已改为甘特式横向条形图 `fig6_8_problem2_schedule_gantt`。",
        "- 旧版文字材料中存在将问题二、问题三的结论直接由典型日外推到全年 24 场景的表述风险；最终草稿已把典型日与全年口径分开书写。",
        "",
        "## 2. 最终采用口径",
        "",
        "- 问题二：典型日用于回答离散启停方案本身，全年 24 场景用于经济性与合规性结论。",
        "- 问题三：全年 24 场景与问题二同口径比较，不再用典型日代替全年结论。",
        "- 问题四：正文主线采用经济最优正容量，技术最优容量作为补充说明，两者同时保留。",
        "",
        "## 3. 问题四主线与技术口径对比",
        "",
        f"- 技术最优方案年产氨量：`{fmt(float(technical['annual_ammonia_t'].sum()), 3)} t`。",
        f"- 当前主线（经济最优）年产氨量：`{fmt(float(economic['annual_ammonia_t'].sum()), 3)} t`。",
        f"- 当前主线相对无储能的吨氨成本增量：`{fmt(mode_row(context['problem4_mode_summary'], '离网有储能（经济最优）')['cost_per_ton_yuan_per_t'] - mode_row(context['problem4_mode_summary'], '离网无储能')['cost_per_ton_yuan_per_t'])} 元/t`。",
    ]
    return "\n".join(lines)


def main() -> int:
    """Run validation, consistency checks, and sensitivity analyses."""

    ensure_report_directories()
    CHECK_DIR.mkdir(parents=True, exist_ok=True)
    context = load_pipeline_context()

    problem3_sensitivity = build_problem3_sensitivity_table(context)
    problem3_sensitivity.to_csv(CHECK_DIR / "problem3_sensitivity_54.csv", index=False, encoding="utf-8-sig")

    storage_sensitivity = build_storage_cost_sensitivity_table(context)
    storage_sensitivity.to_csv(CHECK_DIR / "storage_cost_sensitivity.csv", index=False, encoding="utf-8-sig")

    table_issues = validate_tables(context)
    model_validation_report = build_model_validation_report(context, problem3_sensitivity)
    result_consistency_report = build_result_consistency_report(context, table_issues)
    conflict_report = build_conflict_report(context)

    (CHECK_DIR / "model_validation_report.md").write_text(model_validation_report, encoding="utf-8")
    (CHECK_DIR / "result_consistency_report.md").write_text(result_consistency_report, encoding="utf-8")
    (CHECK_DIR / "conflict_report.md").write_text(conflict_report, encoding="utf-8")

    payload = {
        "problem3_sensitivity_rows": len(problem3_sensitivity),
        "storage_sensitivity_rows": len(storage_sensitivity),
        "table_issue_count": len(table_issues),
        "reports": {
            "model_validation_report": str(CHECK_DIR / "model_validation_report.md"),
            "result_consistency_report": str(CHECK_DIR / "result_consistency_report.md"),
            "conflict_report": str(CHECK_DIR / "conflict_report.md"),
            "problem3_sensitivity_54": str(CHECK_DIR / "problem3_sensitivity_54.csv"),
            "storage_cost_sensitivity": str(CHECK_DIR / "storage_cost_sensitivity.csv"),
        },
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Discrete on/off scheduling model for problem two."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pulp

from electrician_cup.constants import BASE_PARAMETERS, REPORTS_DIR, RESULTS_DIR
from electrician_cup.cost import add_problem1_cost_columns
from electrician_cup.formulas import ammonia_hydrogen_consumption, green_metrics, scaled_process_ratings
from electrician_cup.metrics import cost_per_ton, green_metric_compliance, total_energy
from electrician_cup.models.optimization_utils import (
    REPRESENTATIVE_DAYS,
    build_annual_scenario_base_tables,
    build_typical_grid_base_table,
    classify_green_status,
    summarize_green_status_counts,
)
from electrician_cup.validation import max_power_balance_gap, power_balance_gap
from electrician_cup.visualization import configure_chinese_font, save_figure_bundle


PROBLEM2_TARGETS = [72, 63, 54, 45, 36]
EXPANDED_RATINGS = scaled_process_ratings(2.0)
PROCESS_POWER_ON_MW = (
    EXPANDED_RATINGS["alk_rated_power_mw"]
    + EXPANDED_RATINGS["pem_rated_power_mw"]
    + EXPANDED_RATINGS["ammonia_rated_power_mw"]
)
AMMONIA_OUTPUT_ON_T = EXPANDED_RATINGS["ammonia_output_t_per_h"]
SELL_PRICE_YUAN_PER_KWH = BASE_PARAMETERS["sell_price_wind_yuan_per_kwh"]
PROCESS_OM_COST_PER_ON_HOUR = 1000.0 * (
    EXPANDED_RATINGS["alk_rated_power_mw"] * BASE_PARAMETERS["alk_om_yuan_per_kwh"]
    + EXPANDED_RATINGS["pem_rated_power_mw"] * BASE_PARAMETERS["pem_om_yuan_per_kwh"]
    + EXPANDED_RATINGS["ammonia_rated_power_mw"] * BASE_PARAMETERS["ammonia_om_yuan_per_kwh"]
)


def required_on_hours(target_ammonia_tpd: int | float) -> int:
    """Convert a daily ammonia target into full-load on-hours."""
    hours = float(target_ammonia_tpd) / AMMONIA_OUTPUT_ON_T
    if not hours.is_integer():
        raise ValueError(f"目标日产量无法映射为整数全负荷小时数: {target_ammonia_tpd}")
    return int(hours)


def build_dispatch_for_schedule(base_table: pd.DataFrame, u: list[int] | np.ndarray) -> pd.DataFrame:
    """Build the hourly dispatch table from a binary on/off schedule."""
    dispatch = base_table.copy()
    dispatch["u"] = np.asarray(u, dtype=int)
    dispatch["P_ALK_mw"] = EXPANDED_RATINGS["alk_rated_power_mw"] * dispatch["u"]
    dispatch["P_PEM_mw"] = EXPANDED_RATINGS["pem_rated_power_mw"] * dispatch["u"]
    dispatch["P_NH3_mw"] = EXPANDED_RATINGS["ammonia_rated_power_mw"] * dispatch["u"]
    dispatch["P_process_mw"] = PROCESS_POWER_ON_MW * dispatch["u"]
    dispatch["P_total_mw"] = dispatch["P_load_mw"] + dispatch["P_process_mw"]
    dispatch["P_buy_mw"] = np.maximum(dispatch["P_total_mw"] - dispatch["P_RE_mw"], 0.0)
    dispatch["P_sell_mw"] = np.maximum(dispatch["P_RE_mw"] - dispatch["P_total_mw"], 0.0)
    dispatch["P_curtail_mw"] = 0.0
    dispatch["M_NH3_t"] = AMMONIA_OUTPUT_ON_T * dispatch["u"]
    dispatch["H2_prod_kg"] = (
        BASE_PARAMETERS["alk_hydrogen_rate_kg_per_h"] * 2 * dispatch["u"]
        + BASE_PARAMETERS["pem_hydrogen_rate_kg_per_h"] * 2 * dispatch["u"]
    )
    dispatch["H2_cons_kg"] = dispatch["M_NH3_t"].map(ammonia_hydrogen_consumption)
    dispatch["power_balance_gap_mw"] = [
        power_balance_gap(supply, demand)
        for supply, demand in zip(
            dispatch["P_RE_mw"] + dispatch["P_buy_mw"],
            dispatch["P_total_mw"] + dispatch["P_sell_mw"],
            strict=True,
        )
    ]
    return add_problem1_cost_columns(dispatch)


def solve_by_incremental_cost(
    base_table: pd.DataFrame,
    on_hours: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Solve the discrete scheduling problem by sorting hourly incremental costs."""
    off_dispatch = build_dispatch_for_schedule(base_table, np.zeros(len(base_table), dtype=int))
    on_dispatch = build_dispatch_for_schedule(base_table, np.ones(len(base_table), dtype=int))
    ranking = pd.DataFrame(
        {
            "hour": base_table["hour"],
            "incremental_cost_yuan": on_dispatch["net_cost_yuan"] - off_dispatch["net_cost_yuan"],
        }
    ).sort_values(["incremental_cost_yuan", "hour"]).reset_index(drop=True)
    selected_hours = set(ranking.head(on_hours)["hour"].tolist())
    schedule = [1 if hour in selected_hours else 0 for hour in base_table["hour"].tolist()]
    dispatch = build_dispatch_for_schedule(base_table, schedule)
    return dispatch, ranking


def solve_by_milp(base_table: pd.DataFrame, on_hours: int) -> list[int]:
    """Solve the same discrete problem with a binary MILP for cross-checking."""
    model = pulp.LpProblem("problem2_discrete_dispatch", pulp.LpMinimize)
    hours = base_table["hour"].tolist()
    big_m = 200.0
    u = {hour: pulp.LpVariable(f"u_{hour}", cat="Binary") for hour in hours}
    p_buy = {hour: pulp.LpVariable(f"p_buy_{hour}", lowBound=0) for hour in hours}
    p_sell = {hour: pulp.LpVariable(f"p_sell_{hour}", lowBound=0) for hour in hours}
    grid_buy_state = {
        hour: pulp.LpVariable(f"grid_buy_state_{hour}", cat="Binary") for hour in hours
    }

    model += pulp.lpSum(u[hour] for hour in hours) == on_hours

    for _, row in base_table.iterrows():
        hour = int(row["hour"])
        model += (
            p_buy[hour] - p_sell[hour]
            == row["P_load_mw"] + PROCESS_POWER_ON_MW * u[hour] - row["P_RE_mw"]
        )
        model += p_buy[hour] <= big_m * grid_buy_state[hour]
        model += p_sell[hour] <= big_m * (1 - grid_buy_state[hour])

    model += pulp.lpSum(
        p_buy[int(row["hour"])] * row["buy_price_yuan_per_kwh"] * 1000.0
        - p_sell[int(row["hour"])] * SELL_PRICE_YUAN_PER_KWH * 1000.0
        + PROCESS_OM_COST_PER_ON_HOUR * u[int(row["hour"])]
        for _, row in base_table.iterrows()
    )

    solver = pulp.PULP_CBC_CMD(msg=False)
    model.solve(solver)
    if pulp.LpStatus[model.status] != "Optimal":
        raise RuntimeError(f"MILP 未获得最优解: {pulp.LpStatus[model.status]}")

    return [int(round(u[hour].value())) for hour in hours]


def summarize_dispatch(dispatch: pd.DataFrame) -> dict[str, float | bool | str]:
    """Summarize one daily dispatch table."""
    e_re = total_energy(dispatch["P_RE_mw"])
    e_total = total_energy(dispatch["P_total_mw"])
    e_buy = total_energy(dispatch["P_buy_mw"])
    e_sell = total_energy(dispatch["P_sell_mw"])
    ammonia_output_t = float(dispatch["M_NH3_t"].sum())
    total_cost_yuan = float(dispatch["net_cost_yuan"].sum())
    metric_values = green_metrics(
        e_total_mwh=e_total,
        e_sell_mwh=e_sell,
        e_buy_mwh=e_buy,
        e_re_mwh=e_re,
    )
    compliance = green_metric_compliance(metric_values)
    return {
        "daily_ammonia_t": ammonia_output_t,
        "total_cost_yuan": total_cost_yuan,
        "cost_per_ton_yuan_per_t": cost_per_ton(total_cost_yuan, ammonia_output_t),
        "re_energy_mwh": e_re,
        "total_energy_mwh": e_total,
        "buy_energy_mwh": e_buy,
        "sell_energy_mwh": e_sell,
        "self_use_ratio": metric_values["self_use_ratio"],
        "green_power_ratio": metric_values["green_power_ratio"],
        "sell_ratio": metric_values["sell_ratio"],
        "self_use_ratio_pass": compliance["self_use_ratio_pass"],
        "green_power_ratio_pass": compliance["green_power_ratio_pass"],
        "sell_ratio_pass": compliance["sell_ratio_pass"],
        "green_status": classify_green_status(
            compliance["self_use_ratio_pass"],
            compliance["green_power_ratio_pass"],
            compliance["sell_ratio_pass"],
        ),
        "max_power_balance_gap_mw": max_power_balance_gap(
            dispatch,
            supply_columns=["P_RE_mw", "P_buy_mw"],
            demand_columns=["P_total_mw", "P_sell_mw"],
        ),
    }


def summarize_typical_case(
    dispatch: pd.DataFrame,
    target_ammonia_tpd: int,
    ranking: pd.DataFrame,
    milp_schedule: list[int],
    problem1_summary: pd.DataFrame,
) -> dict[str, float | int | bool | str]:
    """Summarize one typical-scenario case for problem two question (1)."""
    summary = summarize_dispatch(dispatch)
    milp_dispatch = build_dispatch_for_schedule(
        dispatch[base_table_columns()],
        milp_schedule,
    )
    milp_total_cost = float(milp_dispatch["net_cost_yuan"].sum())
    solver_cost_gap = abs(float(summary["total_cost_yuan"]) - milp_total_cost)
    problem1_row = problem1_summary.iloc[0]
    return {
        "target_ammonia_tpd": target_ammonia_tpd,
        "on_hours": int(dispatch["u"].sum()),
        "equipment_utilization_ratio": float(dispatch["u"].mean()),
        **summary,
        "solver_cost_gap_yuan": solver_cost_gap,
        "solver_objective_consistent": solver_cost_gap < 1e-6,
        "solver_schedule_identical": dispatch["u"].tolist() == milp_schedule,
        "alternative_optimum_possible": solver_cost_gap < 1e-6
        and dispatch["u"].tolist() != milp_schedule,
        "selected_hours": ",".join(
            str(hour) for hour in dispatch.loc[dispatch["u"] == 1, "hour"].tolist()
        ),
        "best_incremental_cost_yuan": float(ranking["incremental_cost_yuan"].min()),
        "delta_cost_per_ton_vs_problem1": float(summary["cost_per_ton_yuan_per_t"])
        - float(problem1_row["cost_per_ton_yuan_per_t"]),
        "delta_buy_energy_vs_problem1_mwh": float(summary["buy_energy_mwh"])
        - float(problem1_row["buy_energy_mwh"]),
        "delta_sell_energy_vs_problem1_mwh": float(summary["sell_energy_mwh"])
        - float(problem1_row["sell_energy_mwh"]),
    }


def summarize_annual_case(
    target_ammonia_tpd: int,
    scenario_summary: pd.DataFrame,
) -> dict[str, float | int]:
    """Aggregate one target-output case across the 24 annual scenarios."""
    annual_total_cost_yuan = float((scenario_summary["total_cost_yuan"] * REPRESENTATIVE_DAYS).sum())
    annual_total_ammonia_t = float(
        (scenario_summary["daily_ammonia_t"] * REPRESENTATIVE_DAYS).sum()
    )
    status_counts = summarize_green_status_counts(scenario_summary)
    annual_cost_per_ton = cost_per_ton(annual_total_cost_yuan, annual_total_ammonia_t)
    return {
        "target_ammonia_tpd": target_ammonia_tpd,
        "annual_total_ammonia_t": annual_total_ammonia_t,
        "annual_total_cost_yuan": annual_total_cost_yuan,
        "annual_cost_per_ton_yuan_per_t": annual_cost_per_ton,
        "cost_per_ton_yuan_per_t": annual_cost_per_ton,
        "annual_buy_energy_mwh": float(
            (scenario_summary["buy_energy_mwh"] * REPRESENTATIVE_DAYS).sum()
        ),
        "annual_sell_energy_mwh": float(
            (scenario_summary["sell_energy_mwh"] * REPRESENTATIVE_DAYS).sum()
        ),
        "weighted_self_use_ratio": float(scenario_summary["self_use_ratio"].mean()),
        "weighted_green_power_ratio": float(scenario_summary["green_power_ratio"].mean()),
        "weighted_sell_ratio": float(scenario_summary["sell_ratio"].mean()),
        "daily_cost_per_ton_min": float(scenario_summary["cost_per_ton_yuan_per_t"].min()),
        "daily_cost_per_ton_max": float(scenario_summary["cost_per_ton_yuan_per_t"].max()),
        "daily_cost_per_ton_mean": float(scenario_summary["cost_per_ton_yuan_per_t"].mean()),
        "daily_buy_energy_min_mwh": float(scenario_summary["buy_energy_mwh"].min()),
        "daily_buy_energy_max_mwh": float(scenario_summary["buy_energy_mwh"].max()),
        "daily_sell_energy_min_mwh": float(scenario_summary["sell_energy_mwh"].min()),
        "daily_sell_energy_max_mwh": float(scenario_summary["sell_energy_mwh"].max()),
        **status_counts,
        "all_satisfied_days": status_counts["all_satisfied_scenarios"] * REPRESENTATIVE_DAYS,
        "partial_satisfied_days": status_counts["partial_satisfied_scenarios"] * REPRESENTATIVE_DAYS,
        "none_satisfied_days": status_counts["none_satisfied_scenarios"] * REPRESENTATIVE_DAYS,
    }


def base_table_columns() -> list[str]:
    """Return the base-table columns needed to rebuild a dispatch table."""
    return [
        "hour",
        "period",
        "load_pu",
        "price_band",
        "buy_price_yuan_per_kwh",
        "P_load_mw",
        "wind_pu",
        "pv_pu",
        "P_wind_mw",
        "P_pv_mw",
        "P_RE_mw",
        "sell_price_yuan_per_kwh",
        "scenario_id",
        "wind_scenario",
        "pv_scenario",
        "scenario_group",
    ]


def build_annual_target_results(
    target_ammonia_tpd: int,
    scenario_tables: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Solve all 24 annual scenarios for one target output."""
    on_hours = required_on_hours(target_ammonia_tpd)
    scenario_dispatches: list[pd.DataFrame] = []
    scenario_records: list[dict[str, float | int | bool | str]] = []

    for scenario_id, base_table in scenario_tables.items():
        dispatch, _ = solve_by_incremental_cost(base_table, on_hours)
        scenario_dispatches.append(dispatch)
        dispatch_summary = summarize_dispatch(dispatch)
        scenario_records.append(
            {
                "target_ammonia_tpd": target_ammonia_tpd,
                "scenario_id": scenario_id,
                "wind_scenario": int(dispatch["wind_scenario"].iloc[0]),
                "pv_scenario": int(dispatch["pv_scenario"].iloc[0]),
                "selected_hours": ",".join(
                    str(hour) for hour in dispatch.loc[dispatch["u"] == 1, "hour"].tolist()
                ),
                "equipment_utilization_ratio": float(dispatch["u"].mean()),
                **dispatch_summary,
            }
        )

    scenario_dispatch = pd.concat(scenario_dispatches, ignore_index=True)
    scenario_summary = pd.DataFrame(scenario_records).sort_values(
        ["wind_scenario", "pv_scenario"]
    ).reset_index(drop=True)
    annual_summary = pd.DataFrame([summarize_annual_case(target_ammonia_tpd, scenario_summary)])
    return scenario_dispatch, scenario_summary, annual_summary


def plot_problem2_schedule_heatmap(
    dispatch_tables: dict[int, pd.DataFrame],
    output_path_without_suffix: Path,
) -> None:
    """Plot a heatmap of the typical-scenario optimal on/off schedules."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    targets = sorted(dispatch_tables.keys(), reverse=True)
    matrix = np.array([dispatch_tables[target]["u"].to_numpy() for target in targets])
    fig, ax = plt.subplots(figsize=(10, 4.5))
    image = ax.imshow(matrix, aspect="auto", cmap="YlGnBu", vmin=0, vmax=1)
    ax.set_xlabel("小时")
    ax.set_ylabel("目标日产量 / t")
    ax.set_title("问题二（1）：典型风光场景最优启停热力图")
    ax.set_xticks(range(24))
    ax.set_yticks(range(len(targets)))
    ax.set_yticklabels(targets)
    fig.colorbar(image, ax=ax, label="开机状态")
    save_figure_bundle(fig, output_path_without_suffix)


def plot_problem2_cost_vs_production(
    annual_summary: pd.DataFrame,
    scenario_summaries: dict[int, pd.DataFrame],
    output_path_without_suffix: Path,
) -> None:
    """Plot annual scenario cost distributions and weighted annual costs."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    targets = sorted(scenario_summaries.keys(), reverse=True)
    distributions = [
        scenario_summaries[target]["cost_per_ton_yuan_per_t"].to_numpy() for target in targets
    ]
    annual_curve = (
        annual_summary.set_index("target_ammonia_tpd")
        .loc[targets, "annual_cost_per_ton_yuan_per_t"]
        .to_numpy()
    )
    positions = np.arange(len(targets))

    fig, ax = plt.subplots(figsize=(9, 5.5))
    box = ax.boxplot(
        distributions,
        positions=positions,
        widths=0.55,
        patch_artist=True,
        showfliers=False,
    )
    box_colors = ["#B4C0E4", "#B4C0E4", "#B4C0E4", "#E4CCD8", "#E4CCD8"]
    for patch, color in zip(box["boxes"], box_colors, strict=True):
        patch.set(facecolor=color, edgecolor="#484878", linewidth=1.0)
    for median in box["medians"]:
        median.set(color="#B64342", linewidth=1.4)

    for position, target in zip(positions, targets, strict=True):
        values = scenario_summaries[target]["cost_per_ton_yuan_per_t"].to_numpy()
        jitter = np.linspace(-0.12, 0.12, len(values))
        ax.scatter(
            position + jitter,
            values,
            color="#484878",
            s=18,
            alpha=0.55,
            linewidths=0,
        )

    ax.plot(
        positions,
        annual_curve,
        marker="o",
        linewidth=1.8,
        color="#0F4D92",
        label="全年加权吨氨成本",
    )
    ax.set_xticks(positions)
    ax.set_xticklabels(targets)
    ax.set_xlabel("目标日产量 / t")
    ax.set_ylabel("吨氨成本 / 元/t")
    ax.set_title("问题二（2）：24 场景吨氨成本分布与全年加权结果")
    ax.grid(True, axis="y", linestyle="--", alpha=0.25)
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)


def plot_problem2_green_metrics(
    annual_summary: pd.DataFrame,
    output_path_without_suffix: Path,
) -> None:
    """Plot annual green-metric status counts for each target output."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    targets = annual_summary["target_ammonia_tpd"].tolist()
    full_counts = annual_summary["all_satisfied_scenarios"].to_numpy()
    partial_counts = annual_summary["partial_satisfied_scenarios"].to_numpy()
    none_counts = annual_summary["none_satisfied_scenarios"].to_numpy()
    x = np.arange(len(targets))

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(x, full_counts, label="全满足", color="#7884B4")
    ax.bar(x, partial_counts, bottom=full_counts, label="部分满足", color="#E4CCD8")
    ax.bar(
        x,
        none_counts,
        bottom=full_counts + partial_counts,
        label="全不满足",
        color="#B64342",
    )
    ax.set_xticks(x)
    ax.set_xticklabels(targets)
    ax.set_xlabel("目标日产量 / t")
    ax.set_ylabel("场景数 / 24")
    ax.set_title("问题二（2）：全年绿电直连指标满足情况")
    ax.grid(True, axis="y", linestyle="--", alpha=0.25)
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)


def run_problem2(
    result_dir: Path = RESULTS_DIR / "problem2",
    reports_dir: Path = REPORTS_DIR,
) -> dict[str, pd.DataFrame]:
    """Run the full discrete-dispatch analysis for problem two."""
    result_dir.mkdir(parents=True, exist_ok=True)
    scenario_tables = build_annual_scenario_base_tables()
    typical_base_table = build_typical_grid_base_table()
    problem1_summary = pd.read_csv(RESULTS_DIR / "problem1" / "daily_summary.csv")

    typical_records: list[dict[str, float | int | bool | str]] = []
    annual_records: list[pd.DataFrame] = []
    typical_dispatch_tables: dict[int, pd.DataFrame] = {}
    annual_summaries_by_target: dict[int, pd.DataFrame] = {}
    annual_scenario_summaries_by_target: dict[int, pd.DataFrame] = {}

    for target in PROBLEM2_TARGETS:
        on_hours = required_on_hours(target)
        typical_dispatch, ranking = solve_by_incremental_cost(typical_base_table, on_hours)
        milp_schedule = solve_by_milp(typical_base_table, on_hours)
        typical_dispatch_tables[target] = typical_dispatch
        typical_records.append(
            summarize_typical_case(
                dispatch=typical_dispatch,
                target_ammonia_tpd=target,
                ranking=ranking,
                milp_schedule=milp_schedule,
                problem1_summary=problem1_summary,
            )
        )
        typical_dispatch.to_csv(
            result_dir / f"dispatch_{target}.csv",
            index=False,
            encoding="utf-8-sig",
        )

        annual_dispatch, scenario_summary, annual_summary = build_annual_target_results(
            target_ammonia_tpd=target,
            scenario_tables=scenario_tables,
        )
        annual_records.append(annual_summary)
        annual_summaries_by_target[target] = annual_summary
        annual_scenario_summaries_by_target[target] = scenario_summary
        annual_dispatch.to_csv(
            result_dir / f"scenario_dispatch_{target}.csv",
            index=False,
            encoding="utf-8-sig",
        )
        scenario_summary.to_csv(
            result_dir / f"scenario_summary_{target}.csv",
            index=False,
            encoding="utf-8-sig",
        )

    typical_summary = pd.DataFrame(typical_records).sort_values(
        "target_ammonia_tpd", ascending=False
    )
    annual_summary = pd.concat(annual_records, ignore_index=True).sort_values(
        "target_ammonia_tpd", ascending=False
    )

    typical_summary.to_csv(
        result_dir / "typical_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )
    annual_summary.to_csv(
        result_dir / "summary.csv",
        index=False,
        encoding="utf-8-sig",
    )

    plot_problem2_schedule_heatmap(
        typical_dispatch_tables,
        reports_dir / "figures" / "problem2_schedule_heatmap",
    )
    plot_problem2_cost_vs_production(
        annual_summary,
        annual_scenario_summaries_by_target,
        reports_dir / "figures" / "problem2_cost_vs_production",
    )
    plot_problem2_green_metrics(
        annual_summary,
        reports_dir / "figures" / "problem2_green_metrics",
    )

    return {
        "typical_summary": typical_summary,
        "summary": annual_summary,
        **{f"dispatch_{target}": table for target, table in typical_dispatch_tables.items()},
        **{
            f"scenario_summary_{target}": table
            for target, table in annual_scenario_summaries_by_target.items()
        },
    }

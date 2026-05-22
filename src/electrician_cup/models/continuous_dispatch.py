"""Continuous load-ratio scheduling model for problem three."""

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


PROBLEM3_TARGETS = [72, 63, 54, 45, 36]
EXPANDED_RATINGS = scaled_process_ratings(2.0)
PROCESS_POWER_FULL_MW = (
    EXPANDED_RATINGS["alk_rated_power_mw"]
    + EXPANDED_RATINGS["pem_rated_power_mw"]
    + EXPANDED_RATINGS["ammonia_rated_power_mw"]
)
AMMONIA_OUTPUT_FULL_T = EXPANDED_RATINGS["ammonia_output_t_per_h"]
SELL_PRICE_YUAN_PER_KWH = BASE_PARAMETERS["sell_price_wind_yuan_per_kwh"]
PROCESS_OM_COST_PER_FULL_LOAD_HOUR = 1000.0 * (
    EXPANDED_RATINGS["alk_rated_power_mw"] * BASE_PARAMETERS["alk_om_yuan_per_kwh"]
    + EXPANDED_RATINGS["pem_rated_power_mw"] * BASE_PARAMETERS["pem_om_yuan_per_kwh"]
    + EXPANDED_RATINGS["ammonia_rated_power_mw"] * BASE_PARAMETERS["ammonia_om_yuan_per_kwh"]
)


def solve_problem3_case(base_table: pd.DataFrame, target_ammonia_tpd: int) -> pd.DataFrame:
    """Solve one continuous-dispatch case using a MILP with minimum load constraints."""
    model = pulp.LpProblem(f"problem3_{target_ammonia_tpd}", pulp.LpMinimize)
    hours = base_table["hour"].tolist()
    big_m = 200.0

    u = {hour: pulp.LpVariable(f"u_{hour}", cat="Binary") for hour in hours}
    r = {
        hour: pulp.LpVariable(f"r_{hour}", lowBound=0, upBound=1, cat="Continuous")
        for hour in hours
    }
    p_buy = {hour: pulp.LpVariable(f"p_buy_{hour}", lowBound=0) for hour in hours}
    p_sell = {hour: pulp.LpVariable(f"p_sell_{hour}", lowBound=0) for hour in hours}
    grid_buy_state = {
        hour: pulp.LpVariable(f"grid_buy_state_{hour}", cat="Binary") for hour in hours
    }

    model += pulp.lpSum(AMMONIA_OUTPUT_FULL_T * r[hour] for hour in hours) == target_ammonia_tpd

    for _, row in base_table.iterrows():
        hour = int(row["hour"])
        model += r[hour] <= u[hour]
        model += r[hour] >= 0.1 * u[hour]
        model += (
            p_buy[hour] - p_sell[hour]
            == row["P_load_mw"] + PROCESS_POWER_FULL_MW * r[hour] - row["P_RE_mw"]
        )
        model += p_buy[hour] <= big_m * grid_buy_state[hour]
        model += p_sell[hour] <= big_m * (1 - grid_buy_state[hour])

    model += pulp.lpSum(
        p_buy[int(row["hour"])] * row["buy_price_yuan_per_kwh"] * 1000.0
        - p_sell[int(row["hour"])] * SELL_PRICE_YUAN_PER_KWH * 1000.0
        + PROCESS_OM_COST_PER_FULL_LOAD_HOUR * r[int(row["hour"])]
        for _, row in base_table.iterrows()
    )

    solver = pulp.PULP_CBC_CMD(msg=False)
    model.solve(solver)
    if pulp.LpStatus[model.status] != "Optimal":
        raise RuntimeError(f"问题三未获得最优解: {pulp.LpStatus[model.status]}")

    load_ratio = []
    for hour in hours:
        value = float(r[hour].value())
        if abs(value) < 1e-8:
            value = 0.0
        elif abs(value - 1.0) < 1e-8:
            value = 1.0
        load_ratio.append(value)

    return build_problem3_dispatch(base_table, load_ratio)


def build_problem3_dispatch(base_table: pd.DataFrame, load_ratio: list[float]) -> pd.DataFrame:
    """Build a dispatch table from a solved hourly load-ratio profile."""
    dispatch = base_table.copy()
    dispatch["r"] = np.asarray(load_ratio, dtype=float)
    dispatch["u"] = (dispatch["r"] > 0).astype(int)
    dispatch["P_ALK_mw"] = EXPANDED_RATINGS["alk_rated_power_mw"] * dispatch["r"]
    dispatch["P_PEM_mw"] = EXPANDED_RATINGS["pem_rated_power_mw"] * dispatch["r"]
    dispatch["P_NH3_mw"] = EXPANDED_RATINGS["ammonia_rated_power_mw"] * dispatch["r"]
    dispatch["P_process_mw"] = PROCESS_POWER_FULL_MW * dispatch["r"]
    dispatch["P_total_mw"] = dispatch["P_load_mw"] + dispatch["P_process_mw"]
    dispatch["P_buy_mw"] = np.maximum(dispatch["P_total_mw"] - dispatch["P_RE_mw"], 0.0)
    dispatch["P_sell_mw"] = np.maximum(dispatch["P_RE_mw"] - dispatch["P_total_mw"], 0.0)
    dispatch["P_curtail_mw"] = 0.0
    dispatch["M_NH3_t"] = AMMONIA_OUTPUT_FULL_T * dispatch["r"]
    dispatch["H2_prod_kg"] = (
        BASE_PARAMETERS["alk_hydrogen_rate_kg_per_h"] * 2 * dispatch["r"]
        + BASE_PARAMETERS["pem_hydrogen_rate_kg_per_h"] * 2 * dispatch["r"]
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


def summarize_dispatch(dispatch: pd.DataFrame) -> dict[str, float | bool | str]:
    """Summarize one continuous-dispatch daily result."""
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


def summarize_representative_case(
    dispatch: pd.DataFrame,
    target_ammonia_tpd: int,
    problem2_typical_summary: pd.DataFrame,
) -> dict[str, float | int | bool | str]:
    """Summarize one representative typical-scenario case for plotting and interpretation."""
    summary = summarize_dispatch(dispatch)
    problem2_row = problem2_typical_summary.loc[
        problem2_typical_summary["target_ammonia_tpd"] == target_ammonia_tpd
    ].iloc[0]
    active_hours = int((dispatch["r"] > 0).sum())
    return {
        "target_ammonia_tpd": target_ammonia_tpd,
        "equivalent_full_load_hours": float(dispatch["r"].sum()),
        "active_hours": active_hours,
        "average_load_ratio_when_online": float(
            dispatch.loc[dispatch["r"] > 0, "r"].mean() if active_hours > 0 else 0.0
        ),
        **summary,
        "delta_cost_vs_problem2_yuan_per_t": float(summary["cost_per_ton_yuan_per_t"])
        - float(problem2_row["cost_per_ton_yuan_per_t"]),
        "delta_buy_energy_vs_problem2_mwh": float(summary["buy_energy_mwh"])
        - float(problem2_row["buy_energy_mwh"]),
        "delta_sell_energy_vs_problem2_mwh": float(summary["sell_energy_mwh"])
        - float(problem2_row["sell_energy_mwh"]),
        "delta_self_use_ratio_vs_problem2": float(summary["self_use_ratio"])
        - float(problem2_row["self_use_ratio"]),
        "delta_green_power_ratio_vs_problem2": float(summary["green_power_ratio"])
        - float(problem2_row["green_power_ratio"]),
        "delta_sell_ratio_vs_problem2": float(summary["sell_ratio"])
        - float(problem2_row["sell_ratio"]),
    }


def summarize_annual_case(
    target_ammonia_tpd: int,
    scenario_summary: pd.DataFrame,
    problem2_annual_summary: pd.DataFrame,
) -> dict[str, float | int]:
    """Aggregate one target-output case across the 24 annual scenarios."""
    annual_total_cost_yuan = float((scenario_summary["total_cost_yuan"] * REPRESENTATIVE_DAYS).sum())
    annual_total_ammonia_t = float(
        (scenario_summary["daily_ammonia_t"] * REPRESENTATIVE_DAYS).sum()
    )
    status_counts = summarize_green_status_counts(scenario_summary)
    annual_cost_per_ton = cost_per_ton(annual_total_cost_yuan, annual_total_ammonia_t)
    problem2_row = problem2_annual_summary.loc[
        problem2_annual_summary["target_ammonia_tpd"] == target_ammonia_tpd
    ].iloc[0]
    weighted_self_use_ratio = float(scenario_summary["self_use_ratio"].mean())
    weighted_green_power_ratio = float(scenario_summary["green_power_ratio"].mean())
    weighted_sell_ratio = float(scenario_summary["sell_ratio"].mean())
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
        "weighted_self_use_ratio": weighted_self_use_ratio,
        "weighted_green_power_ratio": weighted_green_power_ratio,
        "weighted_sell_ratio": weighted_sell_ratio,
        "daily_cost_per_ton_min": float(scenario_summary["cost_per_ton_yuan_per_t"].min()),
        "daily_cost_per_ton_max": float(scenario_summary["cost_per_ton_yuan_per_t"].max()),
        "daily_cost_per_ton_mean": float(scenario_summary["cost_per_ton_yuan_per_t"].mean()),
        **status_counts,
        "all_satisfied_days": status_counts["all_satisfied_scenarios"] * REPRESENTATIVE_DAYS,
        "partial_satisfied_days": status_counts["partial_satisfied_scenarios"] * REPRESENTATIVE_DAYS,
        "none_satisfied_days": status_counts["none_satisfied_scenarios"] * REPRESENTATIVE_DAYS,
        "delta_cost_vs_problem2_yuan_per_t": annual_cost_per_ton
        - float(problem2_row["annual_cost_per_ton_yuan_per_t"]),
        "delta_all_satisfied_scenarios_vs_problem2": status_counts["all_satisfied_scenarios"]
        - int(problem2_row["all_satisfied_scenarios"]),
        "delta_partial_satisfied_scenarios_vs_problem2": status_counts["partial_satisfied_scenarios"]
        - int(problem2_row["partial_satisfied_scenarios"]),
        "delta_none_satisfied_scenarios_vs_problem2": status_counts["none_satisfied_scenarios"]
        - int(problem2_row["none_satisfied_scenarios"]),
        "delta_self_use_ratio_vs_problem2": weighted_self_use_ratio
        - float(problem2_row["weighted_self_use_ratio"]),
        "delta_green_power_ratio_vs_problem2": weighted_green_power_ratio
        - float(problem2_row["weighted_green_power_ratio"]),
        "delta_sell_ratio_vs_problem2": weighted_sell_ratio
        - float(problem2_row["weighted_sell_ratio"]),
    }


def build_annual_target_results(
    target_ammonia_tpd: int,
    scenario_tables: dict[str, pd.DataFrame],
    problem2_annual_summary: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Solve all 24 annual scenarios for one target output."""
    scenario_dispatches: list[pd.DataFrame] = []
    scenario_records: list[dict[str, float | int | bool | str]] = []

    for scenario_id, base_table in scenario_tables.items():
        dispatch = solve_problem3_case(base_table, target_ammonia_tpd)
        scenario_dispatches.append(dispatch)
        dispatch_summary = summarize_dispatch(dispatch)
        scenario_records.append(
            {
                "target_ammonia_tpd": target_ammonia_tpd,
                "scenario_id": scenario_id,
                "wind_scenario": int(dispatch["wind_scenario"].iloc[0]),
                "pv_scenario": int(dispatch["pv_scenario"].iloc[0]),
                "equivalent_full_load_hours": float(dispatch["r"].sum()),
                "active_hours": int((dispatch["r"] > 0).sum()),
                "average_load_ratio_when_online": float(
                    dispatch.loc[dispatch["r"] > 0, "r"].mean()
                    if (dispatch["r"] > 0).any()
                    else 0.0
                ),
                **dispatch_summary,
            }
        )

    scenario_dispatch = pd.concat(scenario_dispatches, ignore_index=True)
    scenario_summary = pd.DataFrame(scenario_records).sort_values(
        ["wind_scenario", "pv_scenario"]
    ).reset_index(drop=True)
    annual_summary = pd.DataFrame(
        [summarize_annual_case(target_ammonia_tpd, scenario_summary, problem2_annual_summary)]
    )
    return scenario_dispatch, scenario_summary, annual_summary


def plot_problem3_load_rate_curves(
    dispatch_tables: dict[int, pd.DataFrame],
    output_path_without_suffix: Path,
) -> None:
    """Plot representative hourly load-ratio curves in a multi-panel layout."""
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    configure_chinese_font()
    targets = sorted(dispatch_tables.keys(), reverse=True)
    panel_colors = ["#0F4D92", "#3775BA", "#7884B4", "#B64342", "#E4CCD8"]
    fig, axes = plt.subplots(3, 2, figsize=(13.6, 9.2), sharex=True, sharey=True)
    axes_flat = axes.flatten()

    for idx, (target, color) in enumerate(zip(targets, panel_colors, strict=True)):
        ax = axes_flat[idx]
        dispatch = dispatch_tables[target]
        hours = dispatch["hour"].to_numpy()
        load_ratio = dispatch["r"].to_numpy()
        active_hours = int((dispatch["r"] > 0).sum())
        average_online_ratio = float(
            dispatch.loc[dispatch["r"] > 0, "r"].mean() if active_hours > 0 else 0.0
        )

        ax.step(hours, load_ratio, where="mid", color=color, linewidth=2.0)
        ax.scatter(hours, load_ratio, color=color, s=18, zorder=3)
        ax.fill_between(hours, load_ratio, step="mid", color=color, alpha=0.12)
        ax.axhline(0.1, color="#A8A8A8", linestyle="--", linewidth=0.9, alpha=0.9)
        ax.set_title(f"({chr(97 + idx)}) 目标日产量 {target} t/day", fontsize=11)
        ax.set_xticks(range(0, 24, 4))
        ax.set_ylim(-0.02, 1.05)
        ax.grid(True, axis="y", linestyle="--", alpha=0.25)
        ax.text(
            0.03,
            0.94,
            "\n".join(
                [
                    f"等效满负荷: {dispatch['r'].sum():.1f} h",
                    f"运行小时: {active_hours} h",
                    f"在线平均负荷率: {average_online_ratio:.2f}",
                ]
            ),
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=9.3,
            bbox={
                "boxstyle": "round,pad=0.25",
                "facecolor": "white",
                "alpha": 0.9,
                "edgecolor": "#D8D8D8",
            },
        )

        if idx % 2 == 0:
            ax.set_ylabel("负荷率 / p.u.")
        if idx >= 2:
            ax.set_xlabel("小时")

    info_ax = axes_flat[-1]
    info_ax.axis("off")
    info_ax.legend(
        handles=[
            Line2D(
                [0],
                [0],
                color="#0F4D92",
                linewidth=2.0,
                marker="o",
                markersize=4,
                label="连续调节负荷率",
            ),
            Line2D(
                [0],
                [0],
                color="#A8A8A8",
                linewidth=0.9,
                linestyle="--",
                label="10% 最小负荷率",
            ),
        ],
        loc="upper left",
        fontsize=10,
    )
    info_ax.text(
        0.02,
        0.65,
        "\n".join(
            [
                "代表性场景采用典型日风光曲线。",
                "每个子图对应一个目标日产量档位。",
                "模型约束：r(t)=0 或 0.1<=r(t)<=1。",
            ]
        ),
        ha="left",
        va="top",
        fontsize=10.2,
    )
    fig.subplots_adjust(wspace=0.18, hspace=0.30)
    save_figure_bundle(fig, output_path_without_suffix)
    return

    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(10, 5))
    for target in sorted(dispatch_tables.keys(), reverse=True):
        dispatch = dispatch_tables[target]
        ax.plot(dispatch["hour"], dispatch["r"], marker="o", label=f"{target} t/day")
    ax.set_xlabel("小时")
    ax.set_ylabel("负荷率")
    ax.set_title("问题三：代表性场景连续调节负荷率曲线")
    ax.set_xticks(range(0, 24, 2))
    ax.set_ylim(-0.02, 1.05)
    ax.grid(True, linestyle="--", alpha=0.25)
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)


def plot_problem3_cost_comparison(
    problem2_annual_summary: pd.DataFrame,
    problem3_annual_summary: pd.DataFrame,
    output_path_without_suffix: Path,
) -> None:
    """Compare annual weighted cost-per-ton curves for problems two and three."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(8.8, 5))
    ax.plot(
        problem2_annual_summary["target_ammonia_tpd"],
        problem2_annual_summary["annual_cost_per_ton_yuan_per_t"],
        marker="o",
        color="#484878",
        label="问题二：离散启停",
    )
    ax.plot(
        problem3_annual_summary["target_ammonia_tpd"],
        problem3_annual_summary["annual_cost_per_ton_yuan_per_t"],
        marker="s",
        color="#B64342",
        label="问题三：连续调节",
    )
    ax.set_xlabel("目标日产量 / t")
    ax.set_ylabel("全年加权吨氨成本 / 元/t")
    ax.set_title("问题三与问题二全年加权吨氨成本对比")
    ax.grid(True, linestyle="--", alpha=0.25)
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)


def plot_problem3_green_metric_comparison(
    problem2_annual_summary: pd.DataFrame,
    problem3_annual_summary: pd.DataFrame,
    output_path_without_suffix: Path,
) -> None:
    """Compare annual weighted green metrics between problems two and three."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), sharex=True)
    metric_specs = [
        ("weighted_self_use_ratio", "新能源自发自用比例"),
        ("weighted_green_power_ratio", "总用电量绿电比例"),
        ("weighted_sell_ratio", "新能源上网比例"),
    ]
    for ax, (metric_key, title) in zip(axes, metric_specs, strict=True):
        ax.plot(
            problem2_annual_summary["target_ammonia_tpd"],
            problem2_annual_summary[metric_key],
            marker="o",
            color="#484878",
            label="问题二",
        )
        ax.plot(
            problem3_annual_summary["target_ammonia_tpd"],
            problem3_annual_summary[metric_key],
            marker="s",
            color="#B64342",
            label="问题三",
        )
        ax.set_title(title)
        ax.set_xlabel("目标日产量 / t")
        ax.grid(True, linestyle="--", alpha=0.25)
    axes[0].set_ylabel("全年场景平均值")
    axes[0].legend()
    save_figure_bundle(fig, output_path_without_suffix)


def run_problem3(
    result_dir: Path = RESULTS_DIR / "problem3",
    reports_dir: Path = REPORTS_DIR,
) -> dict[str, pd.DataFrame]:
    """Run the continuous-dispatch analysis for problem three."""
    result_dir.mkdir(parents=True, exist_ok=True)
    scenario_tables = build_annual_scenario_base_tables()
    representative_base_table = build_typical_grid_base_table()
    problem2_annual_summary = pd.read_csv(RESULTS_DIR / "problem2" / "summary.csv")
    problem2_typical_summary = pd.read_csv(RESULTS_DIR / "problem2" / "typical_summary.csv")

    representative_records: list[dict[str, float | int | bool | str]] = []
    annual_records: list[pd.DataFrame] = []
    representative_dispatch_tables: dict[int, pd.DataFrame] = {}
    annual_scenario_summaries_by_target: dict[int, pd.DataFrame] = {}

    for target in PROBLEM3_TARGETS:
        representative_dispatch = solve_problem3_case(representative_base_table, target)
        representative_dispatch_tables[target] = representative_dispatch
        representative_records.append(
            summarize_representative_case(
                representative_dispatch,
                target,
                problem2_typical_summary,
            )
        )
        representative_dispatch.to_csv(
            result_dir / f"dispatch_{target}.csv",
            index=False,
            encoding="utf-8-sig",
        )

        annual_dispatch, scenario_summary, annual_summary = build_annual_target_results(
            target_ammonia_tpd=target,
            scenario_tables=scenario_tables,
            problem2_annual_summary=problem2_annual_summary,
        )
        annual_records.append(annual_summary)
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

    representative_summary = pd.DataFrame(representative_records).sort_values(
        "target_ammonia_tpd", ascending=False
    )
    annual_summary = pd.concat(annual_records, ignore_index=True).sort_values(
        "target_ammonia_tpd", ascending=False
    )

    representative_summary.to_csv(
        result_dir / "representative_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )
    annual_summary.to_csv(
        result_dir / "summary.csv",
        index=False,
        encoding="utf-8-sig",
    )

    plot_problem3_load_rate_curves(
        representative_dispatch_tables,
        reports_dir / "figures" / "problem3_load_rate_curves",
    )
    plot_problem3_cost_comparison(
        problem2_annual_summary,
        annual_summary,
        reports_dir / "figures" / "problem3_cost_comparison_with_problem2",
    )
    plot_problem3_green_metric_comparison(
        problem2_annual_summary,
        annual_summary,
        reports_dir / "figures" / "problem3_green_metric_comparison",
    )

    return {
        "representative_summary": representative_summary,
        "summary": annual_summary,
        **{f"dispatch_{target}": table for target, table in representative_dispatch_tables.items()},
        **{
            f"scenario_summary_{target}": table
            for target, table in annual_scenario_summaries_by_target.items()
        },
    }

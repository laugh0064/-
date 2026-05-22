"""Continuous load-ratio scheduling model for problem three."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pulp

from electrician_cup.constants import BASE_PARAMETERS, REPORTS_DIR, RESULTS_DIR
from electrician_cup.cost import add_problem1_cost_columns
from electrician_cup.data_loader import load_processed_dataset
from electrician_cup.formulas import (
    ammonia_hydrogen_consumption,
    green_metrics,
    scaled_process_ratings,
)
from electrician_cup.metrics import cost_per_ton, green_metric_compliance, total_energy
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


def build_problem3_base_table() -> pd.DataFrame:
    """Load and merge the typical-scenario inputs for problem three."""
    load_profile = load_processed_dataset("load_profile")
    typical_re = load_processed_dataset("typical_re_profile")
    buy_price = load_processed_dataset("buy_price_hourly")

    frame = (
        load_profile.merge(typical_re, on=["hour", "period"], how="inner")
        .merge(buy_price, on="hour", how="inner")
        .sort_values("hour")
        .reset_index(drop=True)
    )
    frame["P_load_mw"] = frame["load_pu"] * BASE_PARAMETERS["conventional_load_peak_mw"]
    frame["P_wind_mw"] = frame["wind_pu"] * BASE_PARAMETERS["wind_capacity_mw"]
    frame["P_pv_mw"] = frame["pv_pu"] * BASE_PARAMETERS["pv_capacity_mw"]
    frame["P_RE_mw"] = frame["P_wind_mw"] + frame["P_pv_mw"]
    frame["sell_price_yuan_per_kwh"] = SELL_PRICE_YUAN_PER_KWH
    return frame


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


def summarize_problem3_case(
    dispatch: pd.DataFrame,
    target_ammonia_tpd: int,
    problem2_summary: pd.DataFrame,
) -> dict[str, float | int | bool | str]:
    """Summarize one continuous-dispatch case."""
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
    problem2_row = problem2_summary.loc[
        problem2_summary["target_ammonia_tpd"] == target_ammonia_tpd
    ].iloc[0]
    active_hours = int((dispatch["r"] > 0).sum())
    return {
        "target_ammonia_tpd": target_ammonia_tpd,
        "equivalent_full_load_hours": float(dispatch["r"].sum()),
        "active_hours": active_hours,
        "average_load_ratio_when_online": float(
            dispatch.loc[dispatch["r"] > 0, "r"].mean() if active_hours > 0 else 0.0
        ),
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
        "max_power_balance_gap_mw": max_power_balance_gap(
            dispatch,
            supply_columns=["P_RE_mw", "P_buy_mw"],
            demand_columns=["P_total_mw", "P_sell_mw"],
        ),
        "delta_cost_vs_problem2_yuan_per_t": cost_per_ton(total_cost_yuan, ammonia_output_t)
        - float(problem2_row["cost_per_ton_yuan_per_t"]),
        "delta_buy_energy_vs_problem2_mwh": e_buy - float(problem2_row["buy_energy_mwh"]),
        "delta_sell_energy_vs_problem2_mwh": e_sell - float(problem2_row["sell_energy_mwh"]),
        "delta_self_use_ratio_vs_problem2": metric_values["self_use_ratio"]
        - float(problem2_row["self_use_ratio"]),
        "delta_green_power_ratio_vs_problem2": metric_values["green_power_ratio"]
        - float(problem2_row["green_power_ratio"]),
        "delta_sell_ratio_vs_problem2": metric_values["sell_ratio"]
        - float(problem2_row["sell_ratio"]),
    }


def plot_problem3_load_rate_curves(dispatch_tables: dict[int, pd.DataFrame], output_path_without_suffix: Path) -> None:
    """Plot the optimized hourly load-ratio curves for all target outputs."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(10, 5))
    for target in sorted(dispatch_tables.keys(), reverse=True):
        dispatch = dispatch_tables[target]
        ax.plot(dispatch["hour"], dispatch["r"], marker="o", label=f"{target} t/day")
    ax.set_xlabel("小时")
    ax.set_ylabel("负荷率")
    ax.set_title("问题三：连续调节最优负荷率曲线")
    ax.set_xticks(range(0, 24, 2))
    ax.set_ylim(-0.02, 1.05)
    ax.grid(True, linestyle="--", alpha=0.3)
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)


def plot_problem3_cost_comparison(
    problem2_summary: pd.DataFrame,
    problem3_summary: pd.DataFrame,
    output_path_without_suffix: Path,
) -> None:
    """Compare problem-two and problem-three cost-per-ton curves."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(8.5, 5))
    ax.plot(
        problem2_summary["target_ammonia_tpd"],
        problem2_summary["cost_per_ton_yuan_per_t"],
        marker="o",
        label="问题二：离散启停",
    )
    ax.plot(
        problem3_summary["target_ammonia_tpd"],
        problem3_summary["cost_per_ton_yuan_per_t"],
        marker="s",
        label="问题三：连续调节",
    )
    ax.set_xlabel("目标日产量 / t")
    ax.set_ylabel("吨氨成本 / 元/t")
    ax.set_title("问题三与问题二吨氨成本对比")
    ax.grid(True, linestyle="--", alpha=0.3)
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)


def plot_problem3_green_metric_comparison(
    problem2_summary: pd.DataFrame,
    problem3_summary: pd.DataFrame,
    output_path_without_suffix: Path,
) -> None:
    """Compare green metrics between the discrete and continuous models."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5), sharex=True)
    metric_specs = [
        ("self_use_ratio", "新能源自发自用比例"),
        ("green_power_ratio", "总用电量绿电比例"),
        ("sell_ratio", "新能源上网比例"),
    ]
    for ax, (metric_key, title) in zip(axes, metric_specs, strict=True):
        ax.plot(
            problem2_summary["target_ammonia_tpd"],
            problem2_summary[metric_key],
            marker="o",
            label="问题二",
        )
        ax.plot(
            problem3_summary["target_ammonia_tpd"],
            problem3_summary[metric_key],
            marker="s",
            label="问题三",
        )
        ax.set_title(title)
        ax.set_xlabel("目标日产量 / t")
        ax.grid(True, linestyle="--", alpha=0.3)
    axes[0].set_ylabel("比例")
    axes[0].legend()
    save_figure_bundle(fig, output_path_without_suffix)


def run_problem3(
    result_dir: Path = RESULTS_DIR / "problem3",
    reports_dir: Path = REPORTS_DIR,
) -> dict[str, pd.DataFrame]:
    """Run the continuous-dispatch analysis for all target outputs."""
    result_dir.mkdir(parents=True, exist_ok=True)
    base_table = build_problem3_base_table()
    problem2_summary = pd.read_csv(RESULTS_DIR / "problem2" / "summary.csv")

    summary_records: list[dict[str, float | int | bool | str]] = []
    dispatch_tables: dict[int, pd.DataFrame] = {}

    for target in PROBLEM3_TARGETS:
        dispatch = solve_problem3_case(base_table, target)
        dispatch_tables[target] = dispatch
        summary_records.append(
            summarize_problem3_case(
                dispatch=dispatch,
                target_ammonia_tpd=target,
                problem2_summary=problem2_summary,
            )
        )
        dispatch.to_csv(
            result_dir / f"dispatch_{target}.csv",
            index=False,
            encoding="utf-8-sig",
        )

    summary = pd.DataFrame(summary_records).sort_values("target_ammonia_tpd", ascending=False)
    summary.to_csv(result_dir / "summary.csv", index=False, encoding="utf-8-sig")

    plot_problem3_load_rate_curves(
        dispatch_tables,
        reports_dir / "figures" / "problem3_load_rate_curves",
    )
    plot_problem3_cost_comparison(
        problem2_summary,
        summary,
        reports_dir / "figures" / "problem3_cost_comparison_with_problem2",
    )
    plot_problem3_green_metric_comparison(
        problem2_summary,
        summary,
        reports_dir / "figures" / "problem3_green_metric_comparison",
    )

    return {
        "summary": summary,
        **{f"dispatch_{target}": table for target, table in dispatch_tables.items()},
    }

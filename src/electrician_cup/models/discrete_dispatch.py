"""Discrete on/off scheduling model for problem two."""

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


def build_problem2_base_table() -> pd.DataFrame:
    """Load and merge the typical-scenario inputs for problem two."""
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


def solve_by_incremental_cost(base_table: pd.DataFrame, on_hours: int) -> tuple[pd.DataFrame, pd.DataFrame]:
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


def summarize_problem2_case(
    dispatch: pd.DataFrame,
    target_ammonia_tpd: int,
    ranking: pd.DataFrame,
    milp_schedule: list[int],
    problem1_summary: pd.DataFrame,
) -> dict[str, float | int | bool | str]:
    """Summarize one target-output case for problem two."""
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
    selected_by_incremental = dispatch["u"].tolist()
    milp_dispatch = build_dispatch_for_schedule(dispatch.drop(columns=dispatch.columns.difference(base_table_columns(dispatch))), milp_schedule)
    milp_total_cost = float(milp_dispatch["net_cost_yuan"].sum())
    solver_cost_gap = abs(total_cost_yuan - milp_total_cost)
    problem1_row = problem1_summary.iloc[0]
    return {
        "target_ammonia_tpd": target_ammonia_tpd,
        "on_hours": int(dispatch["u"].sum()),
        "equipment_utilization_ratio": float(dispatch["u"].mean()),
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
        "solver_cost_gap_yuan": solver_cost_gap,
        "solver_objective_consistent": solver_cost_gap < 1e-6,
        "solver_schedule_identical": selected_by_incremental == milp_schedule,
        "alternative_optimum_possible": solver_cost_gap < 1e-6
        and selected_by_incremental != milp_schedule,
        "selected_hours": ",".join(str(hour) for hour in dispatch.loc[dispatch["u"] == 1, "hour"].tolist()),
        "best_incremental_cost_yuan": float(ranking["incremental_cost_yuan"].min()),
        "delta_cost_per_ton_vs_problem1": cost_per_ton(total_cost_yuan, ammonia_output_t)
        - float(problem1_row["cost_per_ton_yuan_per_t"]),
        "delta_buy_energy_vs_problem1_mwh": e_buy - float(problem1_row["buy_energy_mwh"]),
        "delta_sell_energy_vs_problem1_mwh": e_sell - float(problem1_row["sell_energy_mwh"]),
    }


def base_table_columns(dispatch: pd.DataFrame) -> list[str]:
    """Return the base-table columns needed to rebuild a MILP dispatch."""
    return [
        "hour",
        "period",
        "load_pu",
        "wind_pu",
        "pv_pu",
        "price_band",
        "buy_price_yuan_per_kwh",
        "P_load_mw",
        "P_wind_mw",
        "P_pv_mw",
        "P_RE_mw",
        "sell_price_yuan_per_kwh",
    ]


def plot_problem2_schedule_heatmap(dispatch_tables: dict[int, pd.DataFrame], output_path_without_suffix: Path) -> None:
    """Plot a heatmap of the optimal on/off schedules."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    targets = sorted(dispatch_tables.keys(), reverse=True)
    matrix = np.array([dispatch_tables[target]["u"].to_numpy() for target in targets])
    fig, ax = plt.subplots(figsize=(10, 4.5))
    image = ax.imshow(matrix, aspect="auto", cmap="YlGnBu", vmin=0, vmax=1)
    ax.set_xlabel("小时")
    ax.set_ylabel("目标日产量 / t")
    ax.set_title("问题二：最优启停序列热力图")
    ax.set_xticks(range(24))
    ax.set_yticks(range(len(targets)))
    ax.set_yticklabels(targets)
    fig.colorbar(image, ax=ax, label="开机状态")
    save_figure_bundle(fig, output_path_without_suffix)


def plot_problem2_cost_vs_production(summary: pd.DataFrame, output_path_without_suffix: Path) -> None:
    """Plot total cost and cost per tonne versus target production."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    fig, ax1 = plt.subplots(figsize=(8.5, 5))
    ax2 = ax1.twinx()
    ax1.plot(summary["target_ammonia_tpd"], summary["total_cost_yuan"], marker="o", label="日总成本")
    ax2.plot(
        summary["target_ammonia_tpd"],
        summary["cost_per_ton_yuan_per_t"],
        marker="s",
        color="tab:red",
        label="吨氨成本",
    )
    ax1.set_xlabel("目标日产量 / t")
    ax1.set_ylabel("日总成本 / 元")
    ax2.set_ylabel("吨氨成本 / 元/t")
    ax1.set_title("问题二：成本与产量关系")
    ax1.grid(True, linestyle="--", alpha=0.3)
    lines = ax1.get_lines() + ax2.get_lines()
    labels = [line.get_label() for line in lines]
    ax1.legend(lines, labels, loc="best")
    save_figure_bundle(fig, output_path_without_suffix)


def plot_problem2_green_metrics(summary: pd.DataFrame, output_path_without_suffix: Path) -> None:
    """Plot the three green-electricity metrics versus target production."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(8.5, 5))
    ax.plot(summary["target_ammonia_tpd"], summary["self_use_ratio"], marker="o", label="自发自用比例")
    ax.plot(summary["target_ammonia_tpd"], summary["green_power_ratio"], marker="s", label="绿电比例")
    ax.plot(summary["target_ammonia_tpd"], summary["sell_ratio"], marker="^", label="上网比例")
    ax.axhline(0.60, color="tab:blue", linestyle="--", alpha=0.5)
    ax.axhline(0.30, color="tab:orange", linestyle="--", alpha=0.5)
    ax.axhline(0.20, color="tab:green", linestyle="--", alpha=0.5)
    ax.set_xlabel("目标日产量 / t")
    ax.set_ylabel("比例")
    ax.set_title("问题二：绿电直连指标与产量关系")
    ax.grid(True, linestyle="--", alpha=0.3)
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)


def run_problem2(
    result_dir: Path = RESULTS_DIR / "problem2",
    reports_dir: Path = REPORTS_DIR,
) -> dict[str, pd.DataFrame]:
    """Run the full discrete-dispatch analysis for all target outputs."""
    result_dir.mkdir(parents=True, exist_ok=True)
    base_table = build_problem2_base_table()
    problem1_summary = pd.read_csv(RESULTS_DIR / "problem1" / "daily_summary.csv")

    summary_records: list[dict[str, float | int | bool | str]] = []
    dispatch_tables: dict[int, pd.DataFrame] = {}

    for target in PROBLEM2_TARGETS:
        on_hours = required_on_hours(target)
        dispatch, ranking = solve_by_incremental_cost(base_table, on_hours)
        milp_schedule = solve_by_milp(base_table, on_hours)
        summary_record = summarize_problem2_case(
            dispatch=dispatch,
            target_ammonia_tpd=target,
            ranking=ranking,
            milp_schedule=milp_schedule,
            problem1_summary=problem1_summary,
        )
        summary_records.append(summary_record)
        dispatch_tables[target] = dispatch
        dispatch.to_csv(
            result_dir / f"dispatch_{target}.csv",
            index=False,
            encoding="utf-8-sig",
        )

    summary = pd.DataFrame(summary_records).sort_values("target_ammonia_tpd", ascending=False)
    summary.to_csv(result_dir / "summary.csv", index=False, encoding="utf-8-sig")

    plot_problem2_schedule_heatmap(
        dispatch_tables,
        reports_dir / "figures" / "problem2_schedule_heatmap",
    )
    plot_problem2_cost_vs_production(
        summary,
        reports_dir / "figures" / "problem2_cost_vs_production",
    )
    plot_problem2_green_metrics(
        summary,
        reports_dir / "figures" / "problem2_green_metrics",
    )

    return {
        "summary": summary,
        **{f"dispatch_{target}": table for target, table in dispatch_tables.items()},
    }

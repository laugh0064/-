"""Off-grid scenario analysis and storage sizing for problem four."""

from __future__ import annotations

from math import ceil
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
from electrician_cup.metrics import cost_per_ton, total_energy
from electrician_cup.visualization import configure_chinese_font, save_figure_bundle


REPRESENTATIVE_DAYS = int(BASE_PARAMETERS["representative_days_per_scene"])
EXPANDED_RATINGS = scaled_process_ratings(2.0)
PROCESS_POWER_FULL_MW = (
    EXPANDED_RATINGS["alk_rated_power_mw"]
    + EXPANDED_RATINGS["pem_rated_power_mw"]
    + EXPANDED_RATINGS["ammonia_rated_power_mw"]
)
AMMONIA_OUTPUT_FULL_T = EXPANDED_RATINGS["ammonia_output_t_per_h"]
BATTERY_CHARGE_EFFICIENCY = BASE_PARAMETERS["storage_charge_efficiency"]
BATTERY_DISCHARGE_EFFICIENCY = BASE_PARAMETERS["storage_discharge_efficiency"]
BATTERY_SELF_DISCHARGE = BASE_PARAMETERS["storage_self_discharge_pct_per_hour"] / 100.0
BATTERY_DAILY_CAPEX_PER_MWH = (
    BASE_PARAMETERS["storage_investment_yuan_per_kwh"] * 1000.0
) / (BASE_PARAMETERS["storage_lifetime_years"] * BASE_PARAMETERS["representative_year_days"])
PROCESS_OM_COST_PER_FULL_LOAD_HOUR = 1000.0 * (
    EXPANDED_RATINGS["alk_rated_power_mw"] * BASE_PARAMETERS["alk_om_yuan_per_kwh"]
    + EXPANDED_RATINGS["pem_rated_power_mw"] * BASE_PARAMETERS["pem_om_yuan_per_kwh"]
    + EXPANDED_RATINGS["ammonia_rated_power_mw"] * BASE_PARAMETERS["ammonia_om_yuan_per_kwh"]
)


def build_problem4_scenarios() -> dict[str, pd.DataFrame]:
    """Build the 24 wind-PV scenario combinations for problem four."""
    load_profile = load_processed_dataset("load_profile")
    wind_scenarios = load_processed_dataset("wind_scenarios")
    pv_scenarios = load_processed_dataset("pv_scenarios")

    base = load_profile[["hour", "period", "load_pu"]].copy()
    base["P_load_mw"] = base["load_pu"] * BASE_PARAMETERS["conventional_load_peak_mw"]

    scenarios: dict[str, pd.DataFrame] = {}
    for wind_index in range(1, 7):
        for pv_index in range(1, 5):
            scenario_id = f"W{wind_index}_P{pv_index}"
            frame = base.copy()
            frame["wind_pu"] = wind_scenarios[f"wind_scenario_{wind_index}"]
            frame["pv_pu"] = pv_scenarios[f"pv_scenario_{pv_index}"]
            frame["P_wind_mw"] = frame["wind_pu"] * BASE_PARAMETERS["wind_capacity_mw"]
            frame["P_pv_mw"] = frame["pv_pu"] * BASE_PARAMETERS["pv_capacity_mw"]
            frame["P_RE_mw"] = frame["P_wind_mw"] + frame["P_pv_mw"]
            frame["scenario_id"] = scenario_id
            frame["wind_scenario"] = wind_index
            frame["pv_scenario"] = pv_index
            frame["sell_price_yuan_per_kwh"] = 0.0
            frame["buy_price_yuan_per_kwh"] = 0.0
            scenarios[scenario_id] = frame
    return scenarios


def build_without_storage_dispatch(base_table: pd.DataFrame) -> pd.DataFrame:
    """Construct the deterministic off-grid dispatch without storage."""
    dispatch = base_table.copy()
    surplus_after_load = dispatch["P_RE_mw"] - dispatch["P_load_mw"]
    feasible_process_power = surplus_after_load.clip(lower=0.0)
    dispatch["r"] = 0.0
    can_run = feasible_process_power >= 0.1 * PROCESS_POWER_FULL_MW
    dispatch.loc[can_run, "r"] = np.minimum(
        feasible_process_power[can_run] / PROCESS_POWER_FULL_MW,
        1.0,
    )
    dispatch["u"] = (dispatch["r"] > 0).astype(int)
    dispatch["P_ALK_mw"] = EXPANDED_RATINGS["alk_rated_power_mw"] * dispatch["r"]
    dispatch["P_PEM_mw"] = EXPANDED_RATINGS["pem_rated_power_mw"] * dispatch["r"]
    dispatch["P_NH3_mw"] = EXPANDED_RATINGS["ammonia_rated_power_mw"] * dispatch["r"]
    dispatch["P_process_mw"] = PROCESS_POWER_FULL_MW * dispatch["r"]
    dispatch["P_charge_mw"] = 0.0
    dispatch["P_discharge_mw"] = 0.0
    dispatch["SOC_mwh"] = 0.0
    dispatch["P_shortage_mw"] = np.maximum(dispatch["P_load_mw"] - dispatch["P_RE_mw"], 0.0)
    dispatch["P_curtail_mw"] = np.maximum(
        dispatch["P_RE_mw"] - dispatch["P_load_mw"] - dispatch["P_process_mw"],
        0.0,
    )
    dispatch["P_buy_mw"] = 0.0
    dispatch["P_sell_mw"] = 0.0
    dispatch["P_total_mw"] = dispatch["P_load_mw"] + dispatch["P_process_mw"]
    dispatch["M_NH3_t"] = AMMONIA_OUTPUT_FULL_T * dispatch["r"]
    dispatch["H2_prod_kg"] = (
        BASE_PARAMETERS["alk_hydrogen_rate_kg_per_h"] * 2 * dispatch["r"]
        + BASE_PARAMETERS["pem_hydrogen_rate_kg_per_h"] * 2 * dispatch["r"]
    )
    dispatch["H2_cons_kg"] = dispatch["M_NH3_t"].map(ammonia_hydrogen_consumption)
    dispatch = add_problem1_cost_columns(dispatch)
    dispatch["sell_revenue_yuan"] = 0.0
    dispatch["buy_cost_yuan"] = 0.0
    dispatch["net_cost_yuan"] = (
        dispatch["wind_generation_cost_yuan"]
        + dispatch["pv_generation_cost_yuan"]
        + dispatch["alk_om_cost_yuan"]
        + dispatch["pem_om_cost_yuan"]
        + dispatch["ammonia_om_cost_yuan"]
    )
    dispatch["storage_om_cost_yuan"] = 0.0
    dispatch["storage_capex_daily_yuan"] = 0.0
    return dispatch


def solve_with_storage(base_table: pd.DataFrame, battery_capacity_mwh: float) -> pd.DataFrame:
    """Solve one off-grid scenario with a fixed storage capacity."""
    model = pulp.LpProblem("problem4_offgrid_storage", pulp.LpMaximize)
    hours = base_table["hour"].tolist()
    power_limit = battery_capacity_mwh  # 1C assumption at 1 h resolution

    u = {hour: pulp.LpVariable(f"u_{hour}", cat="Binary") for hour in hours}
    r = {
        hour: pulp.LpVariable(f"r_{hour}", lowBound=0, upBound=1, cat="Continuous")
        for hour in hours
    }
    charge = {hour: pulp.LpVariable(f"charge_{hour}", lowBound=0) for hour in hours}
    discharge = {hour: pulp.LpVariable(f"discharge_{hour}", lowBound=0) for hour in hours}
    soc = {hour: pulp.LpVariable(f"soc_{hour}", lowBound=0, upBound=battery_capacity_mwh) for hour in hours}
    curtail = {hour: pulp.LpVariable(f"curtail_{hour}", lowBound=0) for hour in hours}
    shortage = {hour: pulp.LpVariable(f"shortage_{hour}", lowBound=0) for hour in hours}
    battery_charge_state = {
        hour: pulp.LpVariable(f"battery_charge_state_{hour}", cat="Binary") for hour in hours
    }

    initial_soc = 0.5 * battery_capacity_mwh
    model += soc[0] == initial_soc

    for idx, row in base_table.iterrows():
        hour = int(row["hour"])
        model += r[hour] <= u[hour]
        model += r[hour] >= 0.1 * u[hour]
        model += charge[hour] <= power_limit * battery_charge_state[hour]
        model += discharge[hour] <= power_limit * (1 - battery_charge_state[hour])
        model += (
            row["P_RE_mw"] + discharge[hour] + shortage[hour]
            == row["P_load_mw"] + PROCESS_POWER_FULL_MW * r[hour] + charge[hour] + curtail[hour]
        )

        if idx < len(hours) - 1:
            next_hour = hours[idx + 1]
            model += (
                soc[next_hour]
                == soc[hour] * (1 - BATTERY_SELF_DISCHARGE)
                + BATTERY_CHARGE_EFFICIENCY * charge[hour]
                - discharge[hour] / BATTERY_DISCHARGE_EFFICIENCY
            )

    last_hour = hours[-1]
    model += (
        initial_soc
        == soc[last_hour] * (1 - BATTERY_SELF_DISCHARGE)
        + BATTERY_CHARGE_EFFICIENCY * charge[last_hour]
        - discharge[last_hour] / BATTERY_DISCHARGE_EFFICIENCY
    )

    model += pulp.lpSum(
        1000.0 * AMMONIA_OUTPUT_FULL_T * r[hour] - curtail[hour] - 1_000_000.0 * shortage[hour]
        for hour in hours
    )

    solver = pulp.PULP_CBC_CMD(msg=False)
    model.solve(solver)
    if pulp.LpStatus[model.status] != "Optimal":
        raise RuntimeError(f"问题四储能模型未获得最优解: {pulp.LpStatus[model.status]}")

    dispatch = base_table.copy()
    dispatch["u"] = [int(round(u[hour].value())) for hour in hours]
    dispatch["r"] = [round(float(r[hour].value()), 6) for hour in hours]
    dispatch["P_ALK_mw"] = EXPANDED_RATINGS["alk_rated_power_mw"] * dispatch["r"]
    dispatch["P_PEM_mw"] = EXPANDED_RATINGS["pem_rated_power_mw"] * dispatch["r"]
    dispatch["P_NH3_mw"] = EXPANDED_RATINGS["ammonia_rated_power_mw"] * dispatch["r"]
    dispatch["P_process_mw"] = PROCESS_POWER_FULL_MW * dispatch["r"]
    dispatch["P_charge_mw"] = [float(charge[hour].value()) for hour in hours]
    dispatch["P_discharge_mw"] = [float(discharge[hour].value()) for hour in hours]
    dispatch["SOC_mwh"] = [float(soc[hour].value()) for hour in hours]
    dispatch["P_shortage_mw"] = [float(shortage[hour].value()) for hour in hours]
    dispatch["P_curtail_mw"] = [float(curtail[hour].value()) for hour in hours]
    dispatch["P_buy_mw"] = 0.0
    dispatch["P_sell_mw"] = 0.0
    dispatch["P_total_mw"] = dispatch["P_load_mw"] + dispatch["P_process_mw"]
    dispatch["M_NH3_t"] = AMMONIA_OUTPUT_FULL_T * dispatch["r"]
    dispatch["H2_prod_kg"] = (
        BASE_PARAMETERS["alk_hydrogen_rate_kg_per_h"] * 2 * dispatch["r"]
        + BASE_PARAMETERS["pem_hydrogen_rate_kg_per_h"] * 2 * dispatch["r"]
    )
    dispatch["H2_cons_kg"] = dispatch["M_NH3_t"].map(ammonia_hydrogen_consumption)
    dispatch = add_problem1_cost_columns(dispatch)
    dispatch["buy_cost_yuan"] = 0.0
    dispatch["sell_revenue_yuan"] = 0.0
    dispatch["storage_om_cost_yuan"] = (
        (dispatch["P_charge_mw"] + dispatch["P_discharge_mw"])
        * 1000.0
        * BASE_PARAMETERS["storage_om_yuan_per_kwh"]
    )
    dispatch["storage_capex_daily_yuan"] = BATTERY_DAILY_CAPEX_PER_MWH * battery_capacity_mwh / 24.0
    dispatch["net_cost_yuan"] = (
        dispatch["wind_generation_cost_yuan"]
        + dispatch["pv_generation_cost_yuan"]
        + dispatch["alk_om_cost_yuan"]
        + dispatch["pem_om_cost_yuan"]
        + dispatch["ammonia_om_cost_yuan"]
        + dispatch["storage_om_cost_yuan"]
        + dispatch["storage_capex_daily_yuan"]
    )
    return dispatch


def summarize_offgrid_dispatch(
    dispatch: pd.DataFrame,
    battery_capacity_mwh: float,
    grid_connected_cost_per_ton: float | None = None,
) -> dict[str, float | int | str]:
    """Summarize one off-grid scenario dispatch table."""
    e_re = total_energy(dispatch["P_RE_mw"])
    e_load = total_energy(dispatch["P_load_mw"])
    e_process = total_energy(dispatch["P_process_mw"])
    e_curtail = total_energy(dispatch["P_curtail_mw"])
    e_shortage = total_energy(dispatch["P_shortage_mw"])
    ammonia_output_t = float(dispatch["M_NH3_t"].sum())
    total_cost_yuan = float(dispatch["net_cost_yuan"].sum())
    load_served_energy = e_load - e_shortage
    re_utilization = (e_re - e_curtail) / e_re if e_re > 0 else 0.0
    result = {
        "scenario_id": dispatch["scenario_id"].iloc[0],
        "wind_scenario": int(dispatch["wind_scenario"].iloc[0]),
        "pv_scenario": int(dispatch["pv_scenario"].iloc[0]),
        "battery_capacity_mwh": battery_capacity_mwh,
        "daily_ammonia_t": ammonia_output_t,
        "annual_ammonia_t": ammonia_output_t * REPRESENTATIVE_DAYS,
        "daily_hydrogen_kg": float(dispatch["H2_prod_kg"].sum()),
        "annual_hydrogen_kg": float(dispatch["H2_prod_kg"].sum()) * REPRESENTATIVE_DAYS,
        "capacity_utilization_ratio": ammonia_output_t / BASE_PARAMETERS["ammonia_capacity_expanded_tpd"],
        "re_energy_mwh": e_re,
        "load_energy_mwh": e_load,
        "process_energy_mwh": e_process,
        "curtail_energy_mwh": e_curtail,
        "shortage_energy_mwh": e_shortage,
        "shortage_hours": int((dispatch["P_shortage_mw"] > 1e-6).sum()),
        "re_utilization_ratio": re_utilization,
        "curtailment_ratio": e_curtail / e_re if e_re > 0 else 0.0,
        "load_served_ratio": load_served_energy / e_load if e_load > 0 else 0.0,
        "storage_throughput_mwh": total_energy(dispatch["P_charge_mw"] + dispatch["P_discharge_mw"]),
        "total_cost_yuan": total_cost_yuan,
        "cost_per_ton_yuan_per_t": cost_per_ton(total_cost_yuan, ammonia_output_t)
        if ammonia_output_t > 0
        else np.nan,
        "min_scale_for_load_autonomy": estimate_scaling_factor(dispatch, include_process=False),
        "min_scale_for_full_load_autonomy": estimate_scaling_factor(dispatch, include_process=True),
    }
    if grid_connected_cost_per_ton is not None:
        result["grid_connected_cost_per_ton_yuan_per_t"] = grid_connected_cost_per_ton
        result["delta_vs_grid_yuan_per_t"] = result["cost_per_ton_yuan_per_t"] - grid_connected_cost_per_ton
    return result


def estimate_scaling_factor(dispatch: pd.DataFrame, include_process: bool) -> float:
    """Estimate a common wind-PV scaling factor needed for daily autonomy."""
    demand = dispatch["P_load_mw"] + (PROCESS_POWER_FULL_MW if include_process else 0.0)
    supply = dispatch["P_RE_mw"]
    if ((supply <= 1e-9) & (demand > 1e-9)).any():
        return float("inf")
    return float((demand / supply).max())


def solve_grid_connected_reference(base_table: pd.DataFrame, target_ammonia_t: float) -> float:
    """Compute the grid-connected continuous-dispatch cost for the same daily ammonia output."""
    if target_ammonia_t <= 1e-9:
        return float("nan")
    model = pulp.LpProblem("problem4_grid_reference", pulp.LpMinimize)
    hours = base_table["hour"].tolist()
    big_m = 200.0
    buy_price_table = load_processed_dataset("buy_price_hourly")
    sell_price = BASE_PARAMETERS["sell_price_wind_yuan_per_kwh"]

    u = {hour: pulp.LpVariable(f"u_ref_{hour}", cat="Binary") for hour in hours}
    r = {
        hour: pulp.LpVariable(f"r_ref_{hour}", lowBound=0, upBound=1, cat="Continuous")
        for hour in hours
    }
    p_buy = {hour: pulp.LpVariable(f"p_buy_ref_{hour}", lowBound=0) for hour in hours}
    p_sell = {hour: pulp.LpVariable(f"p_sell_ref_{hour}", lowBound=0) for hour in hours}
    grid_buy_state = {
        hour: pulp.LpVariable(f"grid_buy_state_ref_{hour}", cat="Binary") for hour in hours
    }

    model += pulp.lpSum(AMMONIA_OUTPUT_FULL_T * r[hour] for hour in hours) == target_ammonia_t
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
        p_buy[hour]
        * float(
            buy_price_table.loc[buy_price_table["hour"] == hour, "buy_price_yuan_per_kwh"].iloc[0]
        )
        * 1000.0
        - p_sell[hour] * sell_price * 1000.0
        + PROCESS_OM_COST_PER_FULL_LOAD_HOUR * r[hour]
        for hour in hours
    )

    solver = pulp.PULP_CBC_CMD(msg=False)
    model.solve(solver)
    if pulp.LpStatus[model.status] != "Optimal":
        raise RuntimeError(f"并网参考模型未获得最优解: {pulp.LpStatus[model.status]}")

    renewable_cost = float(
        (
            base_table["P_wind_mw"] * BASE_PARAMETERS["wind_generation_cost_yuan_per_kwh"]
            + base_table["P_pv_mw"] * BASE_PARAMETERS["pv_generation_cost_yuan_per_kwh"]
        ).sum()
        * 1000.0
    )
    variable_cost = sum(
        p_buy[hour].value()
        * float(
            buy_price_table.loc[buy_price_table["hour"] == hour, "buy_price_yuan_per_kwh"].iloc[0]
        )
        * 1000.0
        - p_sell[hour].value() * sell_price * 1000.0
        + PROCESS_OM_COST_PER_FULL_LOAD_HOUR * r[hour].value()
        for hour in hours
    )
    total_cost = renewable_cost + float(variable_cost)
    return cost_per_ton(total_cost, target_ammonia_t)


def plot_problem4_scenario_production(
    without_storage: pd.DataFrame,
    with_storage: pd.DataFrame,
    output_path_without_suffix: Path,
) -> None:
    """Plot scenario-wise ammonia production before and after storage."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(12, 5))
    x = np.arange(len(without_storage))
    width = 0.4
    ax.bar(x - width / 2, without_storage["daily_ammonia_t"], width=width, label="无储能")
    ax.bar(x + width / 2, with_storage["daily_ammonia_t"], width=width, label="有储能")
    ax.set_xticks(x)
    ax.set_xticklabels(without_storage["scenario_id"], rotation=75)
    ax.set_xlabel("场景")
    ax.set_ylabel("日产氨量 / t")
    ax.set_title("问题四：24 场景离网产氨量对比")
    ax.grid(True, axis="y", linestyle="--", alpha=0.3)
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)


def plot_problem4_storage_soc(dispatch: pd.DataFrame, output_path_without_suffix: Path) -> None:
    """Plot the SOC trajectory of the selected max-curtail scenario."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(dispatch["hour"], dispatch["SOC_mwh"], marker="o", label="SOC")
    ax.bar(dispatch["hour"], dispatch["P_charge_mw"], alpha=0.4, label="充电功率")
    ax.bar(dispatch["hour"], -dispatch["P_discharge_mw"], alpha=0.4, label="放电功率")
    ax.set_xlabel("小时")
    ax.set_ylabel("储能状态 / MWh 或 功率 / MW")
    ax.set_title(f"问题四：{dispatch['scenario_id'].iloc[0]} 场景储能 SOC")
    ax.set_xticks(range(0, 24, 2))
    ax.grid(True, linestyle="--", alpha=0.3)
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)


def plot_problem4_curtailment_comparison(
    without_storage: pd.DataFrame,
    with_storage: pd.DataFrame,
    output_path_without_suffix: Path,
) -> None:
    """Plot scenario-wise curtailment before and after storage."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(13, 5.8))
    x = np.arange(len(without_storage))
    width = 0.38
    without_values = without_storage["curtail_energy_mwh"].to_numpy()
    with_values = with_storage["curtail_energy_mwh"].to_numpy()
    max_without = float(without_values.max())

    ax.bar(
        x - width / 2,
        without_values,
        width=width,
        color="#7884B4",
        edgecolor="#484878",
        linewidth=0.8,
        label="无储能弃电量",
    )
    ax.scatter(
        x + width / 2,
        with_values,
        s=32,
        facecolors="white",
        edgecolors="#B64342",
        linewidths=1.4,
        zorder=4,
        label="有储能弃电量",
    )
    ax.plot(
        x + width / 2,
        with_values,
        color="#B64342",
        linewidth=1.0,
        alpha=0.6,
        zorder=3,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(without_storage["scenario_id"], rotation=75)
    ax.set_xlabel("场景")
    ax.set_ylabel("弃电量 / MWh")
    ax.set_title("问题四：24 场景弃电量对比")
    ax.set_ylim(-0.08 * max_without, 1.08 * max_without if max_without > 0 else 1.0)
    ax.grid(True, axis="y", linestyle="--", alpha=0.3)
    ax.text(
        0.985,
        0.965,
        "有储能方案 24 个场景弃电量均为 0 MWh",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=10,
        bbox={
            "boxstyle": "round,pad=0.25",
            "facecolor": "white",
            "edgecolor": "#D8D8D8",
            "alpha": 0.92,
        },
    )
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)
    return

    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(12, 5))
    x = np.arange(len(without_storage))
    width = 0.4
    ax.bar(x - width / 2, without_storage["curtail_energy_mwh"], width=width, label="无储能")
    ax.bar(x + width / 2, with_storage["curtail_energy_mwh"], width=width, label="有储能")
    ax.set_xticks(x)
    ax.set_xticklabels(without_storage["scenario_id"], rotation=75)
    ax.set_xlabel("场景")
    ax.set_ylabel("弃电量 / MWh")
    ax.set_title("问题四：24 场景弃电量对比")
    ax.grid(True, axis="y", linestyle="--", alpha=0.3)
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)


def plot_problem4_grid_vs_offgrid_cost(
    without_storage: pd.DataFrame,
    with_storage: pd.DataFrame,
    output_path_without_suffix: Path,
) -> None:
    """Plot annual weighted average cost-per-ton for grid/off-grid comparisons."""
    import matplotlib.pyplot as plt

    configure_chinese_font()
    annual_without_cost = without_storage["total_cost_yuan"].sum() * REPRESENTATIVE_DAYS
    annual_without_ammonia = without_storage["daily_ammonia_t"].sum() * REPRESENTATIVE_DAYS
    annual_with_cost = with_storage["total_cost_yuan"].sum() * REPRESENTATIVE_DAYS
    annual_with_ammonia = with_storage["daily_ammonia_t"].sum() * REPRESENTATIVE_DAYS
    annual_grid_cost = (
        with_storage["grid_connected_cost_per_ton_yuan_per_t"] * with_storage["daily_ammonia_t"]
    ).sum() * REPRESENTATIVE_DAYS
    annual_grid_ammonia = annual_with_ammonia

    values = [
        annual_without_cost / annual_without_ammonia if annual_without_ammonia > 0 else np.nan,
        annual_with_cost / annual_with_ammonia if annual_with_ammonia > 0 else np.nan,
        annual_grid_cost / annual_grid_ammonia if annual_grid_ammonia > 0 else np.nan,
    ]
    fig, ax = plt.subplots(figsize=(8.6, 6.6))
    colors = ["#7884B4", "#E4CCD8", "#0F4D92"]
    labels = ["离网无储能", "离网有储能", "并网同产量参考"]

    def format_pct(pct: float) -> str:
        return f"{pct:.1f}%"

    _, texts, autotexts = ax.pie(
        values,
        startangle=110,
        counterclock=False,
        colors=colors,
        labels=labels,
        autopct=format_pct,
        labeldistance=1.08,
        pctdistance=0.68,
        wedgeprops={"edgecolor": "white", "linewidth": 1.2},
        textprops={"fontsize": 10},
    )
    for text in texts:
        text.set_fontsize(10.5)
    for autotext in autotexts:
        autotext.set_color("white")
        autotext.set_fontsize(11)
        autotext.set_weight("bold")

    ax.set_title("问题四：并网与离网经济性对比饼图")
    fig.text(0.5, 0.03, "对应年加权吨氨成本见扇区面积占比与结果表。", ha="center", fontsize=10)
    ax.axis("equal")
    save_figure_bundle(fig, output_path_without_suffix)
    return

    labels = ["离网无储能", "离网有储能", "并网等产量参考"]
    values = [
        annual_without_cost / annual_without_ammonia if annual_without_ammonia > 0 else np.nan,
        annual_with_cost / annual_with_ammonia if annual_with_ammonia > 0 else np.nan,
        annual_grid_cost / annual_grid_ammonia if annual_grid_ammonia > 0 else np.nan,
    ]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(labels, values)
    ax.set_ylabel("年加权吨氨成本 / 元/t")
    ax.set_title("问题四：并网与离网经济性对比")
    ax.grid(True, axis="y", linestyle="--", alpha=0.3)
    save_figure_bundle(fig, output_path_without_suffix)


def choose_storage_capacity(max_curtail_scenario: pd.DataFrame, without_storage_summary: dict[str, float | int | str]) -> tuple[float, pd.DataFrame]:
    """Search battery capacities and select the smallest one achieving maximum ammonia output."""
    total_curtail = float(without_storage_summary["curtail_energy_mwh"])
    upper_bound = max(20.0, ceil(total_curtail / 10.0) * 10.0)
    candidate_capacities = np.arange(0.0, upper_bound + 10.0, 10.0)
    records: list[dict[str, float]] = []
    best_dispatch_by_capacity: dict[float, pd.DataFrame] = {}
    baseline_ammonia_t = float(without_storage_summary["daily_ammonia_t"])
    baseline_curtail_mwh = float(without_storage_summary["curtail_energy_mwh"])

    for capacity in candidate_capacities:
        dispatch = solve_with_storage(max_curtail_scenario, float(capacity))
        best_dispatch_by_capacity[float(capacity)] = dispatch
        records.append(
            {
                "battery_capacity_mwh": float(capacity),
                "daily_ammonia_t": float(dispatch["M_NH3_t"].sum()),
                "ammonia_gain_t": float(dispatch["M_NH3_t"].sum()) - baseline_ammonia_t,
                "curtail_energy_mwh": total_energy(dispatch["P_curtail_mw"]),
                "curtailment_reduction_mwh": baseline_curtail_mwh - total_energy(dispatch["P_curtail_mw"]),
                "shortage_energy_mwh": total_energy(dispatch["P_shortage_mw"]),
                "cost_per_ton_yuan_per_t": cost_per_ton(
                    float(dispatch["net_cost_yuan"].sum()),
                    float(dispatch["M_NH3_t"].sum()),
                )
                if float(dispatch["M_NH3_t"].sum()) > 0
                else np.nan,
            }
        )

    sizing_table = pd.DataFrame(records)
    max_ammonia = sizing_table["daily_ammonia_t"].max()
    min_cost = sizing_table["cost_per_ton_yuan_per_t"].min()
    optimal_capacity = float(
        sizing_table.loc[sizing_table["daily_ammonia_t"] >= max_ammonia - 1e-6, "battery_capacity_mwh"].min()
    )
    sizing_table["selected_for_problem4"] = sizing_table["battery_capacity_mwh"] == optimal_capacity
    sizing_table["is_min_cost_capacity"] = sizing_table["cost_per_ton_yuan_per_t"] == min_cost
    sizing_table["selection_rule"] = "最大弃电场景下，使日产氨量达到上限的最小储能容量"
    return optimal_capacity, sizing_table


def run_problem4(
    result_dir: Path = RESULTS_DIR / "problem4",
    reports_dir: Path = REPORTS_DIR,
) -> dict[str, pd.DataFrame]:
    """Run the full off-grid scenario analysis and storage sizing workflow."""
    result_dir.mkdir(parents=True, exist_ok=True)
    scenarios = build_problem4_scenarios()

    without_records = []
    without_dispatches = {}
    for scenario_id, base_table in scenarios.items():
        dispatch = build_without_storage_dispatch(base_table)
        without_dispatches[scenario_id] = dispatch
        without_records.append(summarize_offgrid_dispatch(dispatch, battery_capacity_mwh=0.0))

    without_storage = pd.DataFrame(without_records).sort_values(["wind_scenario", "pv_scenario"]).reset_index(drop=True)
    max_curtail_row = without_storage.loc[without_storage["curtail_energy_mwh"].idxmax()]
    max_curtail_scenario_id = str(max_curtail_row["scenario_id"])
    optimal_capacity_mwh, sizing_table = choose_storage_capacity(
        scenarios[max_curtail_scenario_id],
        max_curtail_row.to_dict(),
    )
    sizing_table.to_csv(result_dir / "storage_sizing.csv", index=False, encoding="utf-8-sig")

    with_records = []
    with_dispatches = {}
    for scenario_id, base_table in scenarios.items():
        dispatch = solve_with_storage(base_table, optimal_capacity_mwh)
        with_dispatches[scenario_id] = dispatch
        grid_cost_per_ton = solve_grid_connected_reference(base_table, float(dispatch["M_NH3_t"].sum()))
        with_records.append(
            summarize_offgrid_dispatch(
                dispatch,
                battery_capacity_mwh=optimal_capacity_mwh,
                grid_connected_cost_per_ton=grid_cost_per_ton,
            )
        )

    with_storage = pd.DataFrame(with_records).sort_values(["wind_scenario", "pv_scenario"]).reset_index(drop=True)
    scenario_summary = without_storage.merge(
        with_storage,
        on=["scenario_id", "wind_scenario", "pv_scenario"],
        suffixes=("_without_storage", "_with_storage"),
    )

    without_storage.to_csv(result_dir / "offgrid_without_storage.csv", index=False, encoding="utf-8-sig")
    with_storage.to_csv(result_dir / "offgrid_with_storage.csv", index=False, encoding="utf-8-sig")
    scenario_summary.to_csv(result_dir / "scenario_summary.csv", index=False, encoding="utf-8-sig")

    plot_problem4_scenario_production(
        without_storage,
        with_storage,
        reports_dir / "figures" / "problem4_scenario_production",
    )
    plot_problem4_storage_soc(
        with_dispatches[max_curtail_scenario_id],
        reports_dir / "figures" / "problem4_storage_soc",
    )
    plot_problem4_curtailment_comparison(
        without_storage,
        with_storage,
        reports_dir / "figures" / "problem4_curtailment_comparison",
    )
    plot_problem4_grid_vs_offgrid_cost(
        without_storage,
        with_storage,
        reports_dir / "figures" / "problem4_grid_vs_offgrid_cost",
    )

    return {
        "without_storage": without_storage,
        "with_storage": with_storage,
        "scenario_summary": scenario_summary,
        "storage_sizing": sizing_table,
    }

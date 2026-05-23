"""Stage 01: run all models and extend problem-four storage analyses."""

from __future__ import annotations

import json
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
from electrician_cup.metrics import cost_per_ton, total_energy
from electrician_cup.models.baseline import run_problem1
from electrician_cup.models.continuous_dispatch import run_problem3
from electrician_cup.models.discrete_dispatch import run_problem2
from electrician_cup.models.offgrid_storage import (
    AMMONIA_OUTPUT_FULL_T,
    BASE_PARAMETERS,
    BATTERY_SELF_DISCHARGE,
    BATTERY_CHARGE_EFFICIENCY,
    BATTERY_DISCHARGE_EFFICIENCY,
    PROCESS_POWER_FULL_MW,
    build_problem4_scenarios,
    build_without_storage_dispatch,
    choose_storage_capacity,
    run_problem4,
    summarize_offgrid_dispatch,
    solve_with_storage,
)
from electrician_cup.paper_support import REPRESENTATIVE_DAYS, REPRESENTATIVE_YEAR_DAYS, ensure_report_directories
from make_report_assets import build_report_assets


RESULTS_DIR = PROJECT_ROOT / "results"
PROBLEM4_DIR = RESULTS_DIR / "problem4"


def summarize_annual_mode(frame: pd.DataFrame, mode: str, selection_basis: str) -> dict[str, float | str]:
    """Aggregate one scenario-level result frame to annual mode indicators."""

    annual_ammonia_t = float((frame["daily_ammonia_t"] * REPRESENTATIVE_DAYS).sum())
    annual_cost_yuan = float((frame["total_cost_yuan"] * REPRESENTATIVE_DAYS).sum())
    annual_re_mwh = float((frame["re_energy_mwh"] * REPRESENTATIVE_DAYS).sum())
    annual_load_mwh = float((frame["load_energy_mwh"] * REPRESENTATIVE_DAYS).sum())
    annual_curtail_mwh = float((frame["curtail_energy_mwh"] * REPRESENTATIVE_DAYS).sum())
    annual_shortage_mwh = float((frame["shortage_energy_mwh"] * REPRESENTATIVE_DAYS).sum())
    annual_storage_throughput_mwh = float((frame["storage_throughput_mwh"] * REPRESENTATIVE_DAYS).sum())
    weighted_self_use_ratio = float(frame["self_use_ratio"].mean()) if "self_use_ratio" in frame else np.nan
    weighted_green_power_ratio = (
        float(frame["green_power_ratio"].mean()) if "green_power_ratio" in frame else np.nan
    )
    weighted_sell_ratio = float(frame["sell_ratio"].mean()) if "sell_ratio" in frame else np.nan
    return {
        "mode": mode,
        "selection_basis": selection_basis,
        "battery_capacity_mwh": float(frame["battery_capacity_mwh"].iloc[0]),
        "annual_ammonia_t": annual_ammonia_t,
        "annual_cost_yuan": annual_cost_yuan,
        "cost_per_ton_yuan_per_t": annual_cost_yuan / annual_ammonia_t if annual_ammonia_t > 0 else np.nan,
        "annual_capacity_utilization_ratio": annual_ammonia_t
        / (BASE_PARAMETERS["ammonia_capacity_expanded_tpd"] * REPRESENTATIVE_YEAR_DAYS),
        "annual_re_energy_mwh": annual_re_mwh,
        "annual_curtail_energy_mwh": annual_curtail_mwh,
        "annual_shortage_energy_mwh": annual_shortage_mwh,
        "annual_shortage_hours": int(frame["shortage_hours"].sum() * REPRESENTATIVE_DAYS),
        "annual_storage_throughput_mwh": annual_storage_throughput_mwh,
        "annual_re_utilization_ratio": (annual_re_mwh - annual_curtail_mwh) / annual_re_mwh
        if annual_re_mwh > 0
        else np.nan,
        "annual_load_served_ratio": (annual_load_mwh - annual_shortage_mwh) / annual_load_mwh
        if annual_load_mwh > 0
        else np.nan,
        "weighted_self_use_ratio": weighted_self_use_ratio,
        "weighted_green_power_ratio": weighted_green_power_ratio,
        "weighted_sell_ratio": weighted_sell_ratio,
    }


def solve_grid_connected_dispatch(base_table: pd.DataFrame, target_ammonia_t: float) -> pd.DataFrame:
    """Solve a grid-connected continuous-dispatch reference case for one daily ammonia target."""

    if target_ammonia_t <= 1e-9:
        dispatch = base_table.copy()
        dispatch["u"] = 0
        dispatch["r"] = 0.0
        dispatch["P_ALK_mw"] = 0.0
        dispatch["P_PEM_mw"] = 0.0
        dispatch["P_NH3_mw"] = 0.0
        dispatch["P_process_mw"] = 0.0
        dispatch["P_total_mw"] = dispatch["P_load_mw"]
        dispatch["P_buy_mw"] = np.maximum(dispatch["P_total_mw"] - dispatch["P_RE_mw"], 0.0)
        dispatch["P_sell_mw"] = np.maximum(dispatch["P_RE_mw"] - dispatch["P_total_mw"], 0.0)
        dispatch["P_curtail_mw"] = 0.0
        dispatch["P_charge_mw"] = 0.0
        dispatch["P_discharge_mw"] = 0.0
        dispatch["SOC_mwh"] = 0.0
        dispatch["P_shortage_mw"] = 0.0
        dispatch["M_NH3_t"] = 0.0
        dispatch["H2_prod_kg"] = 0.0
        dispatch["H2_cons_kg"] = 0.0
        return add_problem1_cost_columns(dispatch)

    model = pulp.LpProblem("problem4_grid_reference_dispatch", pulp.LpMinimize)
    hours = base_table["hour"].tolist()
    big_m = 200.0

    u = {hour: pulp.LpVariable(f"u_ref_{hour}", cat="Binary") for hour in hours}
    r = {hour: pulp.LpVariable(f"r_ref_{hour}", lowBound=0, upBound=1) for hour in hours}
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
        p_buy[hour] * float(base_table.loc[base_table["hour"] == hour, "buy_price_yuan_per_kwh"].iloc[0]) * 1000.0
        - p_sell[hour] * float(base_table.loc[base_table["hour"] == hour, "sell_price_yuan_per_kwh"].iloc[0]) * 1000.0
        + 1000.0
        * (
            BASE_PARAMETERS["alk_om_yuan_per_kwh"] * 20.0
            + BASE_PARAMETERS["pem_om_yuan_per_kwh"] * 20.0
            + BASE_PARAMETERS["ammonia_om_yuan_per_kwh"] * 1.5
        )
        * r[hour]
        for hour in hours
    )

    solver = pulp.PULP_CBC_CMD(msg=False)
    model.solve(solver)
    if pulp.LpStatus[model.status] != "Optimal":
        raise RuntimeError(f"并网参考调度未获得最优解: {pulp.LpStatus[model.status]}")

    dispatch = base_table.copy()
    dispatch["u"] = [int(round(u[hour].value())) for hour in hours]
    dispatch["r"] = [float(r[hour].value()) for hour in hours]
    dispatch["P_ALK_mw"] = 20.0 * dispatch["r"]
    dispatch["P_PEM_mw"] = 20.0 * dispatch["r"]
    dispatch["P_NH3_mw"] = 1.5 * dispatch["r"]
    dispatch["P_process_mw"] = PROCESS_POWER_FULL_MW * dispatch["r"]
    dispatch["P_total_mw"] = dispatch["P_load_mw"] + dispatch["P_process_mw"]
    dispatch["P_buy_mw"] = [float(p_buy[hour].value()) for hour in hours]
    dispatch["P_sell_mw"] = [float(p_sell[hour].value()) for hour in hours]
    dispatch["P_curtail_mw"] = 0.0
    dispatch["P_charge_mw"] = 0.0
    dispatch["P_discharge_mw"] = 0.0
    dispatch["SOC_mwh"] = 0.0
    dispatch["P_shortage_mw"] = 0.0
    dispatch["M_NH3_t"] = AMMONIA_OUTPUT_FULL_T * dispatch["r"]
    dispatch["H2_prod_kg"] = (140.0 * 2 + 160.0 * 2) * dispatch["r"]
    dispatch["H2_cons_kg"] = dispatch["M_NH3_t"].map(ammonia_hydrogen_consumption)
    return add_problem1_cost_columns(dispatch)


def summarize_grid_reference_dispatch(dispatch: pd.DataFrame, scenario_id: str) -> dict[str, float | str | int]:
    """Summarize one grid-connected reference dispatch."""

    e_re = total_energy(dispatch["P_RE_mw"])
    e_total = total_energy(dispatch["P_total_mw"])
    e_buy = total_energy(dispatch["P_buy_mw"])
    e_sell = total_energy(dispatch["P_sell_mw"])
    e_load = total_energy(dispatch["P_load_mw"])
    e_curtail = 0.0
    metrics = green_metrics(e_total_mwh=e_total, e_sell_mwh=e_sell, e_buy_mwh=e_buy, e_re_mwh=e_re)
    ammonia_output_t = float(dispatch["M_NH3_t"].sum())
    total_cost_yuan = float(dispatch["net_cost_yuan"].sum())
    return {
        "scenario_id": scenario_id,
        "wind_scenario": int(dispatch["wind_scenario"].iloc[0]),
        "pv_scenario": int(dispatch["pv_scenario"].iloc[0]),
        "battery_capacity_mwh": 0.0,
        "daily_ammonia_t": ammonia_output_t,
        "annual_ammonia_t": ammonia_output_t * REPRESENTATIVE_DAYS,
        "re_energy_mwh": e_re,
        "load_energy_mwh": e_load,
        "process_energy_mwh": total_energy(dispatch["P_process_mw"]),
        "curtail_energy_mwh": e_curtail,
        "shortage_energy_mwh": 0.0,
        "shortage_hours": 0,
        "storage_throughput_mwh": 0.0,
        "total_cost_yuan": total_cost_yuan,
        "cost_per_ton_yuan_per_t": cost_per_ton(total_cost_yuan, ammonia_output_t),
        "self_use_ratio": metrics["self_use_ratio"],
        "green_power_ratio": metrics["green_power_ratio"],
        "sell_ratio": metrics["sell_ratio"],
    }


def build_problem4_capacity_sweep() -> dict[str, object]:
    """Extend problem four with annual capacity sweep and economic/technical selections."""

    scenarios = build_problem4_scenarios()
    without_storage = pd.read_csv(PROBLEM4_DIR / "offgrid_without_storage.csv")
    storage_sizing = pd.read_csv(PROBLEM4_DIR / "storage_sizing.csv")
    candidate_capacities = storage_sizing["battery_capacity_mwh"].drop_duplicates().sort_values().tolist()

    max_curtail_scenario_id = str(
        without_storage.loc[without_storage["curtail_energy_mwh"].idxmax(), "scenario_id"]
    )
    max_curtail_base = scenarios[max_curtail_scenario_id]

    technical_capacity = float(
        storage_sizing.loc[storage_sizing["selected_for_problem4"], "battery_capacity_mwh"].iloc[0]
    )

    sweep_records: list[dict[str, float | int | str]] = []
    by_capacity_frames: dict[float, pd.DataFrame] = {}

    for capacity in candidate_capacities:
        scenario_records = []
        for scenario_id, base_table in scenarios.items():
            dispatch = solve_with_storage(base_table, float(capacity))
            scenario_records.append(summarize_offgrid_dispatch(dispatch, float(capacity)))
        frame = pd.DataFrame(scenario_records).sort_values(["wind_scenario", "pv_scenario"]).reset_index(drop=True)
        by_capacity_frames[float(capacity)] = frame
        annual_row = summarize_annual_mode(
            frame,
            mode=f"离网有储能（{int(capacity)} MWh）",
            selection_basis="全年24场景年加权扫描",
        )
        annual_row["avg_daily_ammonia_t"] = annual_row["annual_ammonia_t"] / REPRESENTATIVE_YEAR_DAYS
        sweep_records.append(annual_row)

    capacity_sweep = pd.DataFrame(sweep_records).sort_values("battery_capacity_mwh").reset_index(drop=True)
    positive_sweep = capacity_sweep.loc[capacity_sweep["battery_capacity_mwh"] > 0].copy()
    economic_positive_capacity = float(
        positive_sweep.sort_values(["cost_per_ton_yuan_per_t", "battery_capacity_mwh"]).iloc[0]["battery_capacity_mwh"]
    )
    economic_all_capacity = float(
        capacity_sweep.sort_values(["cost_per_ton_yuan_per_t", "battery_capacity_mwh"]).iloc[0]["battery_capacity_mwh"]
    )
    capacity_sweep["is_technical_optimum"] = capacity_sweep["battery_capacity_mwh"] == technical_capacity
    capacity_sweep["is_economic_optimum_positive"] = (
        capacity_sweep["battery_capacity_mwh"] == economic_positive_capacity
    )
    capacity_sweep["is_economic_optimum_including_zero"] = (
        capacity_sweep["battery_capacity_mwh"] == economic_all_capacity
    )
    capacity_sweep["delta_cost_vs_no_storage_yuan_per_t"] = (
        capacity_sweep["cost_per_ton_yuan_per_t"] - float(capacity_sweep.iloc[0]["cost_per_ton_yuan_per_t"])
    )
    capacity_sweep.to_csv(PROBLEM4_DIR / "storage_capacity_sweep.csv", index=False, encoding="utf-8-sig")

    technical_frame = by_capacity_frames[technical_capacity]
    technical_frame.to_csv(
        PROBLEM4_DIR / "offgrid_with_storage_technical.csv",
        index=False,
        encoding="utf-8-sig",
    )

    economic_frame = by_capacity_frames[economic_positive_capacity]
    economic_frame.to_csv(
        PROBLEM4_DIR / "offgrid_with_storage_economic.csv",
        index=False,
        encoding="utf-8-sig",
    )
    economic_frame.to_csv(
        PROBLEM4_DIR / "offgrid_with_storage.csv",
        index=False,
        encoding="utf-8-sig",
    )
    scenario_summary = without_storage.merge(
        economic_frame,
        on=["scenario_id", "wind_scenario", "pv_scenario"],
        suffixes=("_without_storage", "_with_storage"),
    )
    scenario_summary.to_csv(
        PROBLEM4_DIR / "scenario_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )

    max_without_dispatch = build_without_storage_dispatch(max_curtail_base)
    max_without_dispatch.to_csv(
        PROBLEM4_DIR / "max_curtail_dispatch_without_storage.csv",
        index=False,
        encoding="utf-8-sig",
    )
    solve_with_storage(max_curtail_base, technical_capacity).to_csv(
        PROBLEM4_DIR / "max_curtail_dispatch_technical.csv",
        index=False,
        encoding="utf-8-sig",
    )
    solve_with_storage(max_curtail_base, economic_positive_capacity).to_csv(
        PROBLEM4_DIR / "max_curtail_dispatch_economic.csv",
        index=False,
        encoding="utf-8-sig",
    )

    grid_reference_records = []
    for _, row in economic_frame.iterrows():
        scenario_id = str(row["scenario_id"])
        dispatch = solve_grid_connected_dispatch(scenarios[scenario_id], float(row["daily_ammonia_t"]))
        grid_reference_records.append(summarize_grid_reference_dispatch(dispatch, scenario_id))
    grid_reference_economic = pd.DataFrame(grid_reference_records).sort_values(
        ["wind_scenario", "pv_scenario"]
    ).reset_index(drop=True)
    grid_reference_economic.to_csv(
        PROBLEM4_DIR / "offgrid_grid_reference_economic.csv",
        index=False,
        encoding="utf-8-sig",
    )

    mode_rows = [
        summarize_annual_mode(without_storage, "离网无储能", "全年24场景离网基准"),
        summarize_annual_mode(economic_frame, "离网有储能（经济最优）", "正储能容量中吨氨成本最低"),
        summarize_annual_mode(technical_frame, "离网有储能（技术最优）", "最大弃电场景达到产量上限的最小容量"),
        summarize_annual_mode(grid_reference_economic, "联网运行（同产量参考）", "与经济最优储能方案等产量的并网参考"),
    ]
    annual_mode_summary = pd.DataFrame(mode_rows)
    annual_mode_summary.to_csv(PROBLEM4_DIR / "annual_mode_summary.csv", index=False, encoding="utf-8-sig")

    return {
        "capacity_sweep": capacity_sweep,
        "economic_positive_capacity_mwh": economic_positive_capacity,
        "economic_all_capacity_mwh": economic_all_capacity,
        "technical_capacity_mwh": technical_capacity,
        "grid_reference_economic": grid_reference_economic,
        "annual_mode_summary": annual_mode_summary,
    }


def main() -> int:
    """Run stages 1A-1E and print the key final capacities."""

    ensure_report_directories()
    problem1 = run_problem1()
    problem2 = run_problem2()
    problem3 = run_problem3()
    problem4 = run_problem4()
    extended_problem4 = build_problem4_capacity_sweep()
    build_report_assets()

    payload = {
        "problem1_cost_per_ton_yuan_per_t": float(problem1["daily_summary"]["cost_per_ton_yuan_per_t"].iloc[0]),
        "problem2_typical_cases": int(len(problem2["summary"])),
        "problem3_typical_cases": int(len(problem3["summary"])),
        "problem4_technical_capacity_mwh": float(extended_problem4["technical_capacity_mwh"]),
        "problem4_economic_capacity_mwh_positive_only": float(
            extended_problem4["economic_positive_capacity_mwh"]
        ),
        "problem4_economic_capacity_mwh_including_zero": float(
            extended_problem4["economic_all_capacity_mwh"]
        ),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

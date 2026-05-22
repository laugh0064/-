"""Baseline deterministic model for problem one."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from electrician_cup.constants import BASE_PARAMETERS, REPORTS_DIR, RESULTS_DIR
from electrician_cup.cost import add_problem1_cost_columns, summarize_problem1_costs
from electrician_cup.data_loader import load_processed_dataset
from electrician_cup.formulas import (
    alk_hydrogen_from_power,
    ammonia_hydrogen_consumption,
    green_metrics,
    pem_hydrogen_from_power,
)
from electrician_cup.metrics import cost_per_ton, green_metric_compliance, total_energy
from electrician_cup.validation import max_power_balance_gap, power_balance_gap
from electrician_cup.visualization import plot_problem1_buy_sell, plot_problem1_power_balance


EXCEL_EXPORT_CREATED_AT = datetime(2026, 1, 1, 0, 0, 0)


def build_problem1_dispatch() -> pd.DataFrame:
    """Build the hourly dispatch table for the full-load baseline case."""
    load_profile = load_processed_dataset("load_profile")
    typical_re = load_processed_dataset("typical_re_profile")
    buy_price = load_processed_dataset("buy_price_hourly")
    sell_price_table = load_processed_dataset("sell_price_table")

    dispatch = (
        load_profile.merge(typical_re, on=["hour", "period"], how="inner")
        .merge(buy_price, on="hour", how="inner")
        .sort_values("hour")
        .reset_index(drop=True)
    )

    dispatch["P_load_mw"] = dispatch["load_pu"] * BASE_PARAMETERS["conventional_load_peak_mw"]
    dispatch["P_wind_mw"] = dispatch["wind_pu"] * BASE_PARAMETERS["wind_capacity_mw"]
    dispatch["P_pv_mw"] = dispatch["pv_pu"] * BASE_PARAMETERS["pv_capacity_mw"]
    dispatch["P_RE_mw"] = dispatch["P_wind_mw"] + dispatch["P_pv_mw"]

    dispatch["P_ALK_mw"] = BASE_PARAMETERS["alk_rated_power_mw"]
    dispatch["P_PEM_mw"] = BASE_PARAMETERS["pem_rated_power_mw"]
    dispatch["P_NH3_mw"] = BASE_PARAMETERS["ammonia_rated_power_mw"]
    dispatch["P_process_mw"] = (
        dispatch["P_ALK_mw"] + dispatch["P_PEM_mw"] + dispatch["P_NH3_mw"]
    )
    dispatch["P_total_mw"] = dispatch["P_load_mw"] + dispatch["P_process_mw"]

    dispatch["P_buy_mw"] = np.maximum(dispatch["P_total_mw"] - dispatch["P_RE_mw"], 0.0)
    dispatch["P_sell_mw"] = np.maximum(dispatch["P_RE_mw"] - dispatch["P_total_mw"], 0.0)
    dispatch["P_curtail_mw"] = 0.0

    dispatch["sell_price_yuan_per_kwh"] = float(
        sell_price_table["sell_price_yuan_per_kwh"].iloc[0]
    )

    dispatch["H2_prod_alk_kg"] = dispatch["P_ALK_mw"].map(alk_hydrogen_from_power)
    dispatch["H2_prod_pem_kg"] = dispatch["P_PEM_mw"].map(pem_hydrogen_from_power)
    dispatch["H2_prod_kg"] = dispatch["H2_prod_alk_kg"] + dispatch["H2_prod_pem_kg"]
    dispatch["M_NH3_t"] = BASE_PARAMETERS["ammonia_output_t_per_h"]
    dispatch["H2_cons_kg"] = dispatch["M_NH3_t"].map(ammonia_hydrogen_consumption)
    dispatch["power_balance_gap_mw"] = [
        power_balance_gap(supply, demand)
        for supply, demand in zip(
            dispatch["P_RE_mw"] + dispatch["P_buy_mw"],
            dispatch["P_total_mw"] + dispatch["P_sell_mw"],
            strict=True,
        )
    ]

    dispatch = add_problem1_cost_columns(dispatch)
    return dispatch


def summarize_problem1(dispatch: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build daily summary and green-metric summary tables for problem one."""
    cost_summary = summarize_problem1_costs(dispatch)
    e_re = total_energy(dispatch["P_RE_mw"])
    e_total = total_energy(dispatch["P_total_mw"])
    e_buy = total_energy(dispatch["P_buy_mw"])
    e_sell = total_energy(dispatch["P_sell_mw"])
    e_load = total_energy(dispatch["P_load_mw"])
    e_process = total_energy(dispatch["P_process_mw"])
    ammonia_output_t = float(dispatch["M_NH3_t"].sum())
    hydrogen_output_kg = float(dispatch["H2_prod_kg"].sum())
    hydrogen_consumption_kg = float(dispatch["H2_cons_kg"].sum())
    max_gap = max_power_balance_gap(
        dispatch,
        supply_columns=["P_RE_mw", "P_buy_mw"],
        demand_columns=["P_total_mw", "P_sell_mw"],
    )

    daily_summary = pd.DataFrame(
        [
            {
                "ammonia_output_t": ammonia_output_t,
                "hydrogen_output_kg": hydrogen_output_kg,
                "hydrogen_consumption_kg": hydrogen_consumption_kg,
                "load_energy_mwh": e_load,
                "process_energy_mwh": e_process,
                "total_energy_mwh": e_total,
                "re_energy_mwh": e_re,
                "buy_energy_mwh": e_buy,
                "sell_energy_mwh": e_sell,
                "buy_cost_yuan": cost_summary["buy_cost_yuan"],
                "wind_generation_cost_yuan": cost_summary["wind_generation_cost_yuan"],
                "pv_generation_cost_yuan": cost_summary["pv_generation_cost_yuan"],
                "alk_om_cost_yuan": cost_summary["alk_om_cost_yuan"],
                "pem_om_cost_yuan": cost_summary["pem_om_cost_yuan"],
                "ammonia_om_cost_yuan": cost_summary["ammonia_om_cost_yuan"],
                "sell_revenue_yuan": cost_summary["sell_revenue_yuan"],
                "total_cost_yuan": cost_summary["net_cost_yuan"],
                "cost_per_ton_yuan_per_t": cost_per_ton(
                    cost_summary["net_cost_yuan"], ammonia_output_t
                ),
                "max_power_balance_gap_mw": max_gap,
                "cost_boundary": "运行成本口径：购电成本+风光度电成本+已知运维成本-上网收益",
            }
        ]
    )

    metric_values = green_metrics(
        e_total_mwh=e_total,
        e_sell_mwh=e_sell,
        e_buy_mwh=e_buy,
        e_re_mwh=e_re,
    )
    compliance = green_metric_compliance(metric_values)
    green_metric_summary = pd.DataFrame(
        [
            {
                "self_use_ratio": metric_values["self_use_ratio"],
                "green_power_ratio": metric_values["green_power_ratio"],
                "sell_ratio": metric_values["sell_ratio"],
                "self_use_ratio_threshold": 0.60,
                "green_power_ratio_threshold": 0.30,
                "sell_ratio_threshold": 0.20,
                **compliance,
            }
        ]
    )

    return daily_summary, green_metric_summary


def export_problem1_results(
    dispatch: pd.DataFrame,
    daily_summary: pd.DataFrame,
    green_metrics_summary: pd.DataFrame,
    result_dir: Path,
    reports_dir: Path,
) -> None:
    """Export problem-one CSV, Excel, and figure outputs."""
    result_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "tables").mkdir(parents=True, exist_ok=True)
    (reports_dir / "figures").mkdir(parents=True, exist_ok=True)

    dispatch.to_csv(result_dir / "hourly_dispatch.csv", index=False, encoding="utf-8-sig")
    daily_summary.to_csv(result_dir / "daily_summary.csv", index=False, encoding="utf-8-sig")
    green_metrics_summary.to_csv(
        result_dir / "green_metrics.csv", index=False, encoding="utf-8-sig"
    )

    excel_path = reports_dir / "tables" / "problem1_summary.xlsx"
    with pd.ExcelWriter(excel_path, engine="xlsxwriter") as writer:
        writer.book.set_properties({"created": EXCEL_EXPORT_CREATED_AT})
        dispatch.to_excel(writer, sheet_name="hourly_dispatch", index=False)
        daily_summary.to_excel(writer, sheet_name="daily_summary", index=False)
        green_metrics_summary.to_excel(writer, sheet_name="green_metrics", index=False)

    plot_problem1_power_balance(
        dispatch,
        reports_dir / "figures" / "problem1_power_balance",
    )
    plot_problem1_buy_sell(
        dispatch,
        reports_dir / "figures" / "problem1_buy_sell",
    )


def run_problem1(
    result_dir: Path = RESULTS_DIR / "problem1",
    reports_dir: Path = REPORTS_DIR,
) -> dict[str, pd.DataFrame]:
    """Run the full problem-one baseline pipeline."""
    dispatch = build_problem1_dispatch()
    daily_summary, green_metrics_summary = summarize_problem1(dispatch)
    export_problem1_results(
        dispatch=dispatch,
        daily_summary=daily_summary,
        green_metrics_summary=green_metrics_summary,
        result_dir=result_dir,
        reports_dir=reports_dir,
    )
    return {
        "dispatch": dispatch,
        "daily_summary": daily_summary,
        "green_metrics": green_metrics_summary,
    }

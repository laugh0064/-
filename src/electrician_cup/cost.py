"""Cost calculation helpers for operating and investment boundaries."""

from __future__ import annotations

import pandas as pd

from electrician_cup.constants import BASE_PARAMETERS, TIME_STEP_HOURS

KWH_PER_MWH = 1000.0


def energy_cost_yuan(
    power_mw: float | pd.Series,
    price_yuan_per_kwh: float | pd.Series,
    time_step_hours: float = TIME_STEP_HOURS,
) -> float | pd.Series:
    """Convert power in MW and price in yuan/kWh to a cost or revenue in yuan."""
    return power_mw * KWH_PER_MWH * time_step_hours * price_yuan_per_kwh


def add_problem1_cost_columns(dispatch: pd.DataFrame) -> pd.DataFrame:
    """Add problem-one operating cost columns to the hourly dispatch table."""
    frame = dispatch.copy()
    frame["buy_cost_yuan"] = energy_cost_yuan(
        frame["P_buy_mw"], frame["buy_price_yuan_per_kwh"]
    )
    frame["wind_generation_cost_yuan"] = energy_cost_yuan(
        frame["P_wind_mw"], BASE_PARAMETERS["wind_generation_cost_yuan_per_kwh"]
    )
    frame["pv_generation_cost_yuan"] = energy_cost_yuan(
        frame["P_pv_mw"], BASE_PARAMETERS["pv_generation_cost_yuan_per_kwh"]
    )
    frame["alk_om_cost_yuan"] = energy_cost_yuan(
        frame["P_ALK_mw"], BASE_PARAMETERS["alk_om_yuan_per_kwh"]
    )
    frame["pem_om_cost_yuan"] = energy_cost_yuan(
        frame["P_PEM_mw"], BASE_PARAMETERS["pem_om_yuan_per_kwh"]
    )
    frame["ammonia_om_cost_yuan"] = energy_cost_yuan(
        frame["P_NH3_mw"], BASE_PARAMETERS["ammonia_om_yuan_per_kwh"]
    )
    frame["sell_revenue_yuan"] = energy_cost_yuan(
        frame["P_sell_mw"], frame["sell_price_yuan_per_kwh"]
    )
    frame["net_cost_yuan"] = (
        frame["buy_cost_yuan"]
        + frame["wind_generation_cost_yuan"]
        + frame["pv_generation_cost_yuan"]
        + frame["alk_om_cost_yuan"]
        + frame["pem_om_cost_yuan"]
        + frame["ammonia_om_cost_yuan"]
        - frame["sell_revenue_yuan"]
    )
    return frame


def summarize_problem1_costs(dispatch: pd.DataFrame) -> dict[str, float]:
    """Aggregate the problem-one hourly operating costs into daily totals."""
    return {
        "buy_cost_yuan": float(dispatch["buy_cost_yuan"].sum()),
        "wind_generation_cost_yuan": float(dispatch["wind_generation_cost_yuan"].sum()),
        "pv_generation_cost_yuan": float(dispatch["pv_generation_cost_yuan"].sum()),
        "alk_om_cost_yuan": float(dispatch["alk_om_cost_yuan"].sum()),
        "pem_om_cost_yuan": float(dispatch["pem_om_cost_yuan"].sum()),
        "ammonia_om_cost_yuan": float(dispatch["ammonia_om_cost_yuan"].sum()),
        "sell_revenue_yuan": float(dispatch["sell_revenue_yuan"].sum()),
        "net_cost_yuan": float(dispatch["net_cost_yuan"].sum()),
    }

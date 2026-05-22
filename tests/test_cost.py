"""Tests for cost helper functions."""

from __future__ import annotations

import pandas as pd

from electrician_cup.cost import add_problem1_cost_columns, energy_cost_yuan


def test_energy_cost_yuan_converts_mw_and_price() -> None:
    """1 MW sustained for 1 hour at 0.5 yuan/kWh should cost 500 yuan."""
    assert energy_cost_yuan(1.0, 0.5) == 500.0


def test_add_problem1_cost_columns_produces_net_cost() -> None:
    """Hourly cost columns should be internally consistent."""
    frame = pd.DataFrame(
        {
            "P_buy_mw": [1.0],
            "buy_price_yuan_per_kwh": [0.5],
            "P_wind_mw": [1.0],
            "P_pv_mw": [2.0],
            "P_ALK_mw": [10.0],
            "P_PEM_mw": [10.0],
            "P_NH3_mw": [0.75],
            "P_sell_mw": [0.5],
            "sell_price_yuan_per_kwh": [0.3],
        }
    )
    enriched = add_problem1_cost_columns(frame)
    assert "net_cost_yuan" in enriched.columns
    assert enriched.loc[0, "buy_cost_yuan"] == 500.0
    assert enriched.loc[0, "sell_revenue_yuan"] == 150.0

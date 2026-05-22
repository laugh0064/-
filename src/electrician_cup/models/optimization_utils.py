"""Small utility helpers shared by optimization and summary scripts."""

from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd

from electrician_cup.constants import BASE_PARAMETERS
from electrician_cup.data_loader import load_processed_dataset


REPRESENTATIVE_DAYS = int(BASE_PARAMETERS["representative_days_per_scene"])
GREEN_STATUS_LABELS = {
    "all_satisfied": "全满足",
    "partial_satisfied": "部分满足",
    "none_satisfied": "全不满足",
}


def weighted_average(values: Iterable[float], weights: Iterable[float]) -> float:
    """Return the weighted average of ``values`` using non-negative ``weights``."""
    value_array = np.asarray(list(values), dtype=float)
    weight_array = np.asarray(list(weights), dtype=float)
    weight_sum = float(weight_array.sum())
    if weight_sum <= 0:
        raise ValueError("Weights must sum to a positive value.")
    return float(np.dot(value_array, weight_array) / weight_sum)


def annualize_daily_value(daily_values: Iterable[float], representative_days: int) -> float:
    """Convert representative-day daily values to an annual aggregate."""
    return float(np.asarray(list(daily_values), dtype=float).sum() * representative_days)


def select_min_cost_feasible_case(
    summary: pd.DataFrame,
    feasibility_columns: list[str],
    cost_column: str = "cost_per_ton_yuan_per_t",
) -> pd.Series:
    """Select the feasible case with the minimum cost-per-ton."""
    feasible_mask = pd.Series(True, index=summary.index)
    for column in feasibility_columns:
        feasible_mask &= summary[column].astype(bool)
    feasible = summary.loc[feasible_mask].copy()
    if feasible.empty:
        raise ValueError("No feasible cases satisfy the requested constraints.")
    return feasible.sort_values([cost_column, "target_ammonia_tpd"], ascending=[True, False]).iloc[0]


def classify_green_status(
    self_use_ratio_pass: bool,
    green_power_ratio_pass: bool,
    sell_ratio_pass: bool,
) -> str:
    """Classify a daily result into all/partial/none-satisfied status."""
    pass_count = sum(
        [
            bool(self_use_ratio_pass),
            bool(green_power_ratio_pass),
            bool(sell_ratio_pass),
        ]
    )
    if pass_count == 3:
        return GREEN_STATUS_LABELS["all_satisfied"]
    if pass_count == 0:
        return GREEN_STATUS_LABELS["none_satisfied"]
    return GREEN_STATUS_LABELS["partial_satisfied"]


def summarize_green_status_counts(
    summary_frame: pd.DataFrame,
    status_column: str = "green_status",
) -> dict[str, int]:
    """Count all/partial/none-satisfied cases in a scenario summary table."""
    counts = summary_frame[status_column].value_counts()
    return {
        "all_satisfied_scenarios": int(counts.get(GREEN_STATUS_LABELS["all_satisfied"], 0)),
        "partial_satisfied_scenarios": int(
            counts.get(GREEN_STATUS_LABELS["partial_satisfied"], 0)
        ),
        "none_satisfied_scenarios": int(counts.get(GREEN_STATUS_LABELS["none_satisfied"], 0)),
    }


def build_common_grid_frame() -> pd.DataFrame:
    """Build the common hourly frame shared by the grid-connected problems."""
    load_profile = load_processed_dataset("load_profile")
    buy_price = load_processed_dataset("buy_price_hourly")
    frame = (
        load_profile.merge(buy_price, on="hour", how="inner")
        .sort_values("hour")
        .reset_index(drop=True)
    )
    frame["P_load_mw"] = frame["load_pu"] * BASE_PARAMETERS["conventional_load_peak_mw"]
    return frame


def build_grid_base_table(
    common_frame: pd.DataFrame,
    wind_pu: Iterable[float],
    pv_pu: Iterable[float],
    scenario_id: str,
    wind_scenario: int,
    pv_scenario: int,
    scenario_group: str,
) -> pd.DataFrame:
    """Attach one wind/PV profile pair to the common grid-connected hourly frame."""
    frame = common_frame.copy()
    frame["wind_pu"] = np.asarray(list(wind_pu), dtype=float)
    frame["pv_pu"] = np.asarray(list(pv_pu), dtype=float)
    frame["P_wind_mw"] = frame["wind_pu"] * BASE_PARAMETERS["wind_capacity_mw"]
    frame["P_pv_mw"] = frame["pv_pu"] * BASE_PARAMETERS["pv_capacity_mw"]
    frame["P_RE_mw"] = frame["P_wind_mw"] + frame["P_pv_mw"]
    frame["sell_price_yuan_per_kwh"] = BASE_PARAMETERS["sell_price_wind_yuan_per_kwh"]
    frame["scenario_id"] = scenario_id
    frame["wind_scenario"] = wind_scenario
    frame["pv_scenario"] = pv_scenario
    frame["scenario_group"] = scenario_group
    return frame


def build_typical_grid_base_table() -> pd.DataFrame:
    """Build the grid-connected hourly frame for the typical wind/PV day."""
    common_frame = build_common_grid_frame()
    typical_re = load_processed_dataset("typical_re_profile")
    return build_grid_base_table(
        common_frame=common_frame,
        wind_pu=typical_re["wind_pu"],
        pv_pu=typical_re["pv_pu"],
        scenario_id="typical",
        wind_scenario=0,
        pv_scenario=0,
        scenario_group="typical",
    )


def build_annual_scenario_base_tables() -> dict[str, pd.DataFrame]:
    """Build the 24 wind-PV scenario tables used by problems two and three."""
    common_frame = build_common_grid_frame()
    wind_scenarios = load_processed_dataset("wind_scenarios")
    pv_scenarios = load_processed_dataset("pv_scenarios")

    scenario_tables: dict[str, pd.DataFrame] = {}
    for wind_index in range(1, 7):
        for pv_index in range(1, 5):
            scenario_id = f"W{wind_index}_P{pv_index}"
            scenario_tables[scenario_id] = build_grid_base_table(
                common_frame=common_frame,
                wind_pu=wind_scenarios[f"wind_scenario_{wind_index}"],
                pv_pu=pv_scenarios[f"pv_scenario_{pv_index}"],
                scenario_id=scenario_id,
                wind_scenario=wind_index,
                pv_scenario=pv_index,
                scenario_group="annual",
            )
    return scenario_tables

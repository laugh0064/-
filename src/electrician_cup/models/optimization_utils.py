"""Small utility helpers shared by optimization and summary scripts."""

from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd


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

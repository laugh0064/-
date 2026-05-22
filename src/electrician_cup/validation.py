"""Validation helpers for processed datasets and data quality summaries."""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

from electrician_cup.preprocessing import count_out_of_range


def summarize_dataset(
    dataset_id: str,
    dataframe: pd.DataFrame,
    output_filename: str,
    field_units: dict[str, str],
    time_granularity: str,
    anomaly_rule: str,
    anomaly_columns: Iterable[str] | None = None,
    lower_bound: float | None = None,
    upper_bound: float | None = None,
    notes: str = "",
) -> dict[str, object]:
    """Create a standardized quality record for a processed dataset."""
    columns = list(anomaly_columns or [])
    anomaly_count = count_out_of_range(
        dataframe,
        columns=columns,
        lower_bound=lower_bound,
        upper_bound=upper_bound,
    )
    return {
        "dataset_id": dataset_id,
        "output_filename": output_filename,
        "rows": int(dataframe.shape[0]),
        "columns": int(dataframe.shape[1]),
        "field_units": "; ".join(f"{key}:{value}" for key, value in field_units.items()),
        "time_granularity": time_granularity,
        "missing_values": int(dataframe.isna().sum().sum()),
        "anomaly_rule": anomaly_rule,
        "anomaly_count": anomaly_count,
        "notes": notes,
    }


def power_balance_gap(supply_mw: float, demand_mw: float) -> float:
    """Return the signed power-balance gap in MW."""
    return float(supply_mw) - float(demand_mw)


def max_power_balance_gap(
    dataframe: pd.DataFrame,
    supply_columns: Iterable[str],
    demand_columns: Iterable[str],
) -> float:
    """Compute the maximum absolute power-balance gap across all rows."""
    supply = dataframe[list(supply_columns)].sum(axis=1)
    demand = dataframe[list(demand_columns)].sum(axis=1)
    return float((supply - demand).abs().max())

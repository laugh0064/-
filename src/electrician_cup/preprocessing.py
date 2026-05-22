"""Reusable preprocessing helpers for the Electrician Cup project."""

from __future__ import annotations

import re
from typing import Iterable

import pandas as pd


def parse_hour_label(label: str) -> int:
    """Parse the starting hour from a period label such as ``0:00-1:00``."""
    match = re.match(r"^\s*(\d{1,2}):\d{2}\s*-\s*(\d{1,2}):\d{2}\s*$", str(label))
    if not match:
        raise ValueError(f"无法解析时段标签: {label}")
    hour = int(match.group(1))
    if hour < 0 or hour > 23:
        raise ValueError(f"时段起始小时超出范围: {label}")
    return hour


def add_hour_index(dataframe: pd.DataFrame, time_column: str = "时段") -> pd.DataFrame:
    """Add an integer ``hour`` column derived from the source period label."""
    frame = dataframe.copy()
    frame["hour"] = frame[time_column].map(parse_hour_label)
    return frame.sort_values("hour").reset_index(drop=True)


def first_numeric_values(text: str) -> list[float]:
    """Extract numeric values from a free-form cell while preserving order."""
    matches = re.findall(r"-?\d+(?:\.\d+)?", str(text))
    return [float(value) for value in matches]


def melt_parameter_table(raw_table: pd.DataFrame) -> pd.DataFrame:
    """Convert a wide parameter table into a long tidy table."""
    header = raw_table.iloc[0].fillna("").astype(str).tolist()
    header[0] = "指标"
    body = raw_table.iloc[1:].copy()
    body.columns = header
    tidy = body.melt(id_vars=["指标"], var_name="component", value_name="raw_value")
    tidy["raw_value"] = tidy["raw_value"].fillna("").astype(str).str.strip()
    tidy["numeric_values"] = tidy["raw_value"].map(
        lambda value: ";".join(str(number) for number in first_numeric_values(value))
    )
    tidy["value_numeric"] = tidy["numeric_values"].map(
        lambda value: float(value) if value and ";" not in value else pd.NA
    )
    return tidy.rename(columns={"指标": "metric"})


def expand_buy_price_schedule(schedule: pd.DataFrame) -> pd.DataFrame:
    """Expand the time-of-use tariff table into a 24-hour series."""
    band_to_hours = {
        "高峰": [10, 11, 12, 13, 14, 18, 19, 20],
        "平时": [7, 8, 9, 15, 16, 17, 21, 22],
        "低谷": [23, 0, 1, 2, 3, 4, 5, 6],
    }
    hours_to_price: dict[int, float] = {}
    hours_to_band: dict[int, str] = {}

    for _, row in schedule.iterrows():
        period = str(row["time_period"])
        price = float(row["buy_price_yuan_per_kwh"])
        band = next((name for name in band_to_hours if name in period), None)
        if band is None:
            raise ValueError(f"无法识别的分时电价时段: {period}")
        for hour in band_to_hours[band]:
            hours_to_price[hour] = price
            hours_to_band[hour] = band

    if set(hours_to_price) != set(range(24)):
        raise ValueError("分时电价未覆盖完整的 24 小时")

    expanded = pd.DataFrame(
        {
            "hour": list(range(24)),
            "price_band": [hours_to_band[hour] for hour in range(24)],
            "buy_price_yuan_per_kwh": [hours_to_price[hour] for hour in range(24)],
        }
    )
    return expanded


def count_out_of_range(
    dataframe: pd.DataFrame,
    columns: Iterable[str],
    lower_bound: float | None = None,
    upper_bound: float | None = None,
) -> int:
    """Count entries that fall outside a numeric range."""
    total = 0
    for column in columns:
        series = pd.to_numeric(dataframe[column], errors="coerce")
        if lower_bound is not None:
            total += int((series < lower_bound).sum())
        if upper_bound is not None:
            total += int((series > upper_bound).sum())
    return total

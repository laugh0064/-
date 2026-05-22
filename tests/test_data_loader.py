"""Tests for the raw-data parsing helpers."""

from __future__ import annotations

import pandas as pd

from electrician_cup.preprocessing import add_hour_index, expand_buy_price_schedule, parse_hour_label


def test_parse_hour_label() -> None:
    """The time-label parser should return the starting hour."""
    assert parse_hour_label("0:00-1:00") == 0
    assert parse_hour_label("23:00-0:00") == 23


def test_add_hour_index_orders_rows() -> None:
    """Hour indexes should be parsed and sorted correctly."""
    frame = pd.DataFrame(
        {
            "时段": ["2:00-3:00", "0:00-1:00", "1:00-2:00"],
            "value": [2, 0, 1],
        }
    )
    ordered = add_hour_index(frame)
    assert ordered["hour"].tolist() == [0, 1, 2]


def test_expand_buy_price_schedule_covers_full_day() -> None:
    """The TOU tariff should expand to all 24 hours with the correct bands."""
    schedule = pd.DataFrame(
        {
            "time_period": [
                "高峰时段（10:00-15:00、18:00-21:00）",
                "平时段（07:00-10:00、15:00-18:00、21:00-23:00）",
                "低谷时段（23:00-次日07:00）",
            ],
            "buy_price_yuan_per_kwh": [0.8, 0.6, 0.3],
        }
    )
    hourly = expand_buy_price_schedule(schedule)
    assert hourly.shape == (24, 3)
    assert hourly.loc[hourly["hour"] == 10, "buy_price_yuan_per_kwh"].iloc[0] == 0.8
    assert hourly.loc[hourly["hour"] == 8, "buy_price_yuan_per_kwh"].iloc[0] == 0.6
    assert hourly.loc[hourly["hour"] == 23, "buy_price_yuan_per_kwh"].iloc[0] == 0.3

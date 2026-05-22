"""Tests for power-balance validation helpers."""

from __future__ import annotations

import pandas as pd

from electrician_cup.validation import max_power_balance_gap, power_balance_gap


def test_power_balance_gap_zero_when_supply_equals_demand() -> None:
    """Balanced supply and demand should give a zero gap."""
    assert power_balance_gap(10.0, 10.0) == 0.0


def test_max_power_balance_gap_reads_dataframe_columns() -> None:
    """The max-gap helper should aggregate across multiple columns."""
    frame = pd.DataFrame(
        {
            "re": [10.0, 8.0],
            "buy": [2.0, 0.0],
            "load": [11.0, 6.0],
            "sell": [1.0, 2.0],
        }
    )
    assert max_power_balance_gap(frame, ["re", "buy"], ["load", "sell"]) == 0.0

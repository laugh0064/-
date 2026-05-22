"""Tests for core engineering formulas and policy metrics."""

from __future__ import annotations

from electrician_cup.formulas import (
    alk_hydrogen_from_power,
    ammonia_hydrogen_consumption,
    ammonia_power_from_output,
    green_metrics,
    pem_hydrogen_from_power,
    scaled_process_ratings,
)
from electrician_cup.metrics import cost_per_ton, green_metric_compliance, total_energy


def test_hydrogen_and_ammonia_conversion() -> None:
    """Engineering conversions should match the rated values from the problem statement."""
    assert alk_hydrogen_from_power(10.0) == 140.0
    assert pem_hydrogen_from_power(10.0) == 160.0
    assert ammonia_power_from_output(1.5) == 0.75
    assert ammonia_hydrogen_consumption(1.5) == 300.0


def test_scaled_process_ratings() -> None:
    """Doubling the ammonia capacity should double the core process ratings."""
    ratings = scaled_process_ratings(2.0)
    assert ratings["alk_rated_power_mw"] == 20.0
    assert ratings["pem_rated_power_mw"] == 20.0
    assert ratings["ammonia_rated_power_mw"] == 1.5
    assert ratings["ammonia_output_t_per_h"] == 3.0


def test_green_metric_formulas_and_compliance() -> None:
    """The green-electricity metrics must follow the problem-statement formulas exactly."""
    metric_values = green_metrics(
        e_total_mwh=100.0,
        e_sell_mwh=10.0,
        e_buy_mwh=20.0,
        e_re_mwh=90.0,
    )
    assert metric_values["self_use_ratio"] == 70.0 / 90.0
    assert metric_values["green_power_ratio"] == 80.0 / 100.0
    assert metric_values["sell_ratio"] == 10.0 / 90.0
    compliance = green_metric_compliance(metric_values)
    assert compliance == {
        "self_use_ratio_pass": True,
        "green_power_ratio_pass": True,
        "sell_ratio_pass": True,
    }


def test_energy_and_cost_metrics() -> None:
    """Aggregated energy and cost-per-ton metrics should be straightforward."""
    assert total_energy([1.0, 2.0, 3.0]) == 6.0
    assert cost_per_ton(72000.0, 36.0) == 2000.0

"""Utility metrics for energy totals, policy compliance, and unit costs."""

from __future__ import annotations

from typing import Iterable

from electrician_cup.constants import POLICY_THRESHOLDS
from electrician_cup.formulas import green_metrics


def total_energy(power_series_mw: Iterable[float], time_step_hours: float = 1.0) -> float:
    """Aggregate a power series in MW into energy in MWh."""
    return float(sum(float(value) for value in power_series_mw) * time_step_hours)


def cost_per_ton(total_cost_yuan: float, ammonia_output_t: float) -> float:
    """Compute the cost per tonne of ammonia."""
    if ammonia_output_t <= 0:
        raise ValueError("产氨量必须大于 0。")
    return float(total_cost_yuan) / float(ammonia_output_t)


def green_metric_compliance(metric_values: dict[str, float]) -> dict[str, bool]:
    """Evaluate the three policy metrics against the required thresholds."""
    return {
        "self_use_ratio_pass": metric_values["self_use_ratio"] > POLICY_THRESHOLDS["self_use_ratio_min"],
        "green_power_ratio_pass": metric_values["green_power_ratio"] > POLICY_THRESHOLDS["green_power_ratio_min"],
        "sell_ratio_pass": metric_values["sell_ratio"] < POLICY_THRESHOLDS["sell_ratio_max"],
    }


def evaluate_green_metrics(
    e_total_mwh: float,
    e_sell_mwh: float,
    e_buy_mwh: float,
    e_re_mwh: float,
) -> dict[str, float | bool]:
    """Compute the three metrics and attach pass/fail flags."""
    metric_values = green_metrics(
        e_total_mwh=e_total_mwh,
        e_sell_mwh=e_sell_mwh,
        e_buy_mwh=e_buy_mwh,
        e_re_mwh=e_re_mwh,
    )
    return metric_values | green_metric_compliance(metric_values)

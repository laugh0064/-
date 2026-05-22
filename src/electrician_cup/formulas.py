"""Core engineering formulas used by the optimization models."""

from __future__ import annotations

from electrician_cup.constants import BASE_PARAMETERS


def per_unit_to_power(per_unit_value: float, capacity_mw: float) -> float:
    """Convert a per-unit value to power in MW."""
    return float(per_unit_value) * float(capacity_mw)


def alk_hydrogen_from_power(power_mw: float) -> float:
    """Convert ALK power in MW to hourly hydrogen output in kg/h."""
    return float(power_mw) * (
        BASE_PARAMETERS["alk_hydrogen_rate_kg_per_h"] / BASE_PARAMETERS["alk_rated_power_mw"]
    )


def pem_hydrogen_from_power(power_mw: float) -> float:
    """Convert PEM power in MW to hourly hydrogen output in kg/h."""
    return float(power_mw) * (
        BASE_PARAMETERS["pem_hydrogen_rate_kg_per_h"] / BASE_PARAMETERS["pem_rated_power_mw"]
    )


def ammonia_hydrogen_consumption(ammonia_t: float) -> float:
    """Convert ammonia output in tonnes to hydrogen consumption in kg."""
    return float(ammonia_t) * BASE_PARAMETERS["ammonia_hydrogen_consumption_kg_per_t"]


def ammonia_power_from_output(ammonia_t_per_h: float) -> float:
    """Convert hourly ammonia output in t/h to the ammonia-process electric power in MW."""
    return float(ammonia_t_per_h) * BASE_PARAMETERS["ammonia_specific_electricity_mwh_per_t"]


def scaled_process_ratings(scale_factor: float) -> dict[str, float]:
    """Scale the core process ratings linearly with ammonia capacity."""
    return {
        "alk_rated_power_mw": BASE_PARAMETERS["alk_rated_power_mw"] * scale_factor,
        "pem_rated_power_mw": BASE_PARAMETERS["pem_rated_power_mw"] * scale_factor,
        "ammonia_rated_power_mw": BASE_PARAMETERS["ammonia_rated_power_mw"] * scale_factor,
        "ammonia_output_t_per_h": BASE_PARAMETERS["ammonia_output_t_per_h"] * scale_factor,
    }


def green_metrics(
    e_total_mwh: float,
    e_sell_mwh: float,
    e_buy_mwh: float,
    e_re_mwh: float,
) -> dict[str, float]:
    """Compute the three policy metrics using the exact problem-statement formulas."""
    if e_re_mwh <= 0:
        raise ValueError("新能源发电量必须大于 0 才能计算绿电指标。")
    if e_total_mwh <= 0:
        raise ValueError("总用电量必须大于 0 才能计算绿电指标。")
    return {
        "self_use_ratio": (e_total_mwh - e_sell_mwh - e_buy_mwh) / e_re_mwh,
        "green_power_ratio": (e_re_mwh - e_sell_mwh) / e_total_mwh,
        "sell_ratio": e_sell_mwh / e_re_mwh,
    }

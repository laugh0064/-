"""Dataset-generation helpers for future imitation learning and RL training."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class AugmentationConfig:
    """Scenario-augmentation settings for synthetic training data generation."""

    wind_scale_low: float = 0.8
    wind_scale_high: float = 1.2
    pv_scale_low: float = 0.8
    pv_scale_high: float = 1.2
    load_noise_ratio: float = 0.05
    price_noise_ratio: float = 0.05
    random_seed: int = 42


def augment_profile(
    dataframe: pd.DataFrame,
    value_columns: list[str],
    scale_low: float,
    scale_high: float,
    random_state: np.random.Generator,
) -> pd.DataFrame:
    """Apply multiplicative random scaling to selected profile columns."""
    frame = dataframe.copy()
    for column in value_columns:
        scale = random_state.uniform(scale_low, scale_high)
        frame[column] = frame[column] * scale
    return frame


def add_relative_noise(
    dataframe: pd.DataFrame,
    column: str,
    noise_ratio: float,
    random_state: np.random.Generator,
) -> pd.DataFrame:
    """Apply bounded relative noise to one numeric column."""
    frame = dataframe.copy()
    noise = random_state.uniform(-noise_ratio, noise_ratio, size=len(frame))
    frame[column] = frame[column] * (1.0 + noise)
    return frame


def build_augmented_batch(
    wind_profile: pd.DataFrame,
    pv_profile: pd.DataFrame,
    load_profile: pd.DataFrame,
    price_profile: pd.DataFrame,
    config: AugmentationConfig,
    batch_size: int,
) -> list[dict[str, pd.DataFrame]]:
    """Generate a batch of synthetic scenarios for future learning pipelines."""
    rng = np.random.default_rng(config.random_seed)
    scenarios = []
    for _ in range(batch_size):
        scenarios.append(
            {
                "wind_profile": augment_profile(
                    wind_profile,
                    value_columns=[column for column in wind_profile.columns if column != "hour"],
                    scale_low=config.wind_scale_low,
                    scale_high=config.wind_scale_high,
                    random_state=rng,
                ),
                "pv_profile": augment_profile(
                    pv_profile,
                    value_columns=[column for column in pv_profile.columns if column != "hour"],
                    scale_low=config.pv_scale_low,
                    scale_high=config.pv_scale_high,
                    random_state=rng,
                ),
                "load_profile": add_relative_noise(
                    load_profile,
                    column="load_pu",
                    noise_ratio=config.load_noise_ratio,
                    random_state=rng,
                ),
                "price_profile": add_relative_noise(
                    price_profile,
                    column="buy_price_yuan_per_kwh",
                    noise_ratio=config.price_noise_ratio,
                    random_state=rng,
                ),
            }
        )
    return scenarios

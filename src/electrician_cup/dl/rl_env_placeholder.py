"""Placeholder interfaces for a future RL environment."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class EnvStepResult:
    """One step of environment transition data."""

    observation: dict[str, float]
    reward: float
    terminated: bool
    truncated: bool
    info: dict[str, float | str]


class OffgridDispatchEnvPlaceholder:
    """A lightweight placeholder for the future off-grid dispatch environment."""

    def __init__(self) -> None:
        self._step_count = 0

    def reset(self) -> tuple[dict[str, float], dict[str, float | str]]:
        """Reset the placeholder environment state."""
        self._step_count = 0
        observation = {"hour": 0.0, "soc_mwh": 0.0, "remaining_ammonia_t": 0.0}
        info = {"status": "placeholder"}
        return observation, info

    def step(self, action: dict[str, float]) -> EnvStepResult:
        """Advance one step. Real transition logic is intentionally deferred."""
        raise NotImplementedError("后续需结合问题四的正式环境定义实现。")

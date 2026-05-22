"""Placeholder policy interfaces for future RL or imitation-learning models."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PolicyConfig:
    """Configuration for a future policy network."""

    algorithm_name: str
    observation_dim: int
    action_dim: int
    hidden_dim: int = 128


class PolicyPlaceholder:
    """A minimal placeholder for future policy implementations."""

    def __init__(self, config: PolicyConfig) -> None:
        self.config = config

    def act(self, observation: dict[str, float]) -> dict[str, float]:
        """Return a placeholder action structure."""
        raise NotImplementedError("后续在选定算法后实现策略网络。")

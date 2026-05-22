"""Visualization helpers for report-quality figures."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def configure_chinese_font() -> None:
    """Configure a reasonable Chinese-capable sans-serif font fallback list."""
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "Noto Sans CJK SC",
        "Source Han Sans SC",
        "Arial Unicode MS",
        "DejaVu Sans",
    ]
    plt.rcParams["svg.fonttype"] = "none"
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["font.size"] = 10
    plt.rcParams["axes.linewidth"] = 0.9
    plt.rcParams["axes.spines.right"] = False
    plt.rcParams["axes.spines.top"] = False
    plt.rcParams["legend.frameon"] = False
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["svg.hashsalt"] = "electrician-cup"


def save_figure_bundle(fig: plt.Figure, output_path_without_suffix: Path) -> None:
    """Save the same figure as both PNG and SVG."""
    output_path_without_suffix.parent.mkdir(parents=True, exist_ok=True)
    for path in [
        output_path_without_suffix.with_suffix(".png"),
        output_path_without_suffix.with_suffix(".svg"),
    ]:
        if path.exists():
            os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    fig.patch.set_facecolor("white")
    fig.tight_layout()
    fig.savefig(
        output_path_without_suffix.with_suffix(".png"),
        dpi=300,
        bbox_inches="tight",
        metadata={"Software": "matplotlib"},
    )
    fig.savefig(
        output_path_without_suffix.with_suffix(".svg"),
        bbox_inches="tight",
        metadata={"Date": "2026-01-01T00:00:00", "Creator": "matplotlib"},
    )
    plt.close(fig)


def plot_problem1_power_balance(dispatch: pd.DataFrame, output_path_without_suffix: Path) -> None:
    """Plot the main power-balance curves for problem one."""
    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(dispatch["hour"], dispatch["P_RE_mw"], label="新能源出力", linewidth=2.0)
    ax.plot(dispatch["hour"], dispatch["P_total_mw"], label="园区总负荷", linewidth=2.0)
    ax.plot(dispatch["hour"], dispatch["P_load_mw"], label="常规负荷", linewidth=1.8)
    ax.plot(dispatch["hour"], dispatch["P_process_mw"], label="电氢氨工艺负荷", linewidth=1.8)
    ax.set_xlabel("小时")
    ax.set_ylabel("功率 / MW")
    ax.set_title("问题一：典型日园区功率平衡")
    ax.set_xticks(range(0, 24, 2))
    ax.grid(True, linestyle="--", alpha=0.3)
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)


def plot_problem1_buy_sell(dispatch: pd.DataFrame, output_path_without_suffix: Path) -> None:
    """Plot hourly grid-purchase and export power for problem one."""
    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(10, 5))
    width = 0.4
    ax.bar(dispatch["hour"] - width / 2, dispatch["P_buy_mw"], width=width, label="购电功率")
    ax.bar(dispatch["hour"] + width / 2, dispatch["P_sell_mw"], width=width, label="上网功率")
    ax.set_xlabel("小时")
    ax.set_ylabel("功率 / MW")
    ax.set_title("问题一：典型日购电与上网功率")
    ax.set_xticks(range(0, 24, 2))
    ax.grid(True, axis="y", linestyle="--", alpha=0.3)
    ax.legend()
    save_figure_bundle(fig, output_path_without_suffix)

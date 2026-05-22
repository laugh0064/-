"""Stage 03: generate the final paper figures in PNG and SVG formats."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from electrician_cup.paper_support import (
    FIGURE_SPECS,
    backup_existing_figures,
    configure_paper_style,
    contiguous_segments,
    ensure_report_directories,
    fmt,
    load_pipeline_context,
    mode_row,
    pct,
    save_paper_figure,
)


COLORS = {
    "wind": "#2E6FBB",
    "pv": "#F2A541",
    "re": "#F08A24",
    "load": "#2F3640",
    "process": "#7B8AA6",
    "buy": "#C84C61",
    "sell": "#4DAA57",
    "storage": "#4C78A8",
    "charge": "#57A773",
    "discharge": "#C24C4C",
    "light_blue": "#DCE8F6",
    "light_orange": "#FCE6CC",
    "light_green": "#D8EED6",
    "gray_fill": "#EEF1F4",
    "gray_line": "#6B7280",
    "all_ok": "#54A24B",
    "partial": "#F28E2B",
    "none": "#E15759",
}


def add_box(
    ax: plt.Axes,
    x: float,
    y: float,
    width: float,
    height: float,
    text: str,
    facecolor: str,
    edgecolor: str = "#4B5563",
    fontsize: float = 10,
) -> tuple[float, float]:
    """Draw a rounded box and centered text and return its center."""

    patch = FancyBboxPatch(
        (x, y),
        width,
        height,
        boxstyle="round,pad=0.02,rounding_size=0.03",
        linewidth=1.1,
        facecolor=facecolor,
        edgecolor=edgecolor,
    )
    ax.add_patch(patch)
    ax.text(x + width / 2, y + height / 2, text, ha="center", va="center", fontsize=fontsize)
    return x + width / 2, y + height / 2


def add_arrow(
    ax: plt.Axes,
    start: tuple[float, float],
    end: tuple[float, float],
    color: str = "#4B5563",
    linewidth: float = 1.2,
    connectionstyle: str | None = None,
) -> None:
    """Draw a simple arrow between two points."""

    arrow = FancyArrowPatch(
        start,
        end,
        arrowstyle="-|>",
        mutation_scale=10,
        linewidth=linewidth,
        color=color,
        connectionstyle=connectionstyle,
    )
    ax.add_patch(arrow)


def add_panel_title(ax: plt.Axes, text: str) -> None:
    """Add a small in-panel title."""

    ax.text(0.02, 0.96, text, transform=ax.transAxes, ha="left", va="top", fontsize=10.5)


def build_figure_1_1() -> plt.Figure:
    """Create the overall technical-route flowchart."""

    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    left_x, mid_x, right_x = 0.05, 0.34, 0.68
    widths = (0.18, 0.22, 0.24)
    height = 0.12
    left_labels = ["问题分析", "模型构建", "求解分析", "研究结论"]
    left_colors = ["#DDEAF7", "#E6F3DF", "#FCE6CC", "#F4D9E4"]
    y_positions = [0.78, 0.60, 0.42, 0.24]
    left_centers = [
        add_box(ax, left_x, y, widths[0], height, label, color)
        for y, label, color in zip(y_positions, left_labels, left_colors, strict=True)
    ]

    question_labels = [
        "Q1 指标分析",
        "Q2 离散调节",
        "Q3 连续调节",
        "Q4 离网储能",
        "Q5 政策分析",
    ]
    question_colors = ["#D8E8FA", "#FCE6CC", "#FCE6CC", "#D8EED6", "#F4D9E4"]
    question_y = [0.82, 0.66, 0.50, 0.34, 0.18]
    question_centers = [
        add_box(ax, mid_x, y, widths[1], 0.10, label, color)
        for y, label, color in zip(question_y, question_labels, question_colors, strict=True)
    ]

    method_labels = [
        "Pandas/Excel\n数据整理",
        "功率平衡\n绿电指标",
        "枚举/MILP\n离散优化",
        "MILP/场景遍历\n连续调节",
        "储能容量扫描\n经济性比较",
    ]
    method_y = [0.82, 0.66, 0.50, 0.34, 0.18]
    method_centers = [
        add_box(ax, right_x, y, widths[2], 0.10, label, "#F7F9FB", fontsize=9.5)
        for y, label in zip(method_y, method_labels, strict=True)
    ]

    for left_center, question_center in zip(left_centers, question_centers[:4], strict=True):
        add_arrow(ax, (left_center[0] + 0.09, left_center[1]), (question_center[0] - 0.11, question_center[1]))
    add_arrow(ax, (left_centers[2][0] + 0.09, left_centers[2][1] - 0.03), (question_centers[4][0] - 0.11, question_centers[4][1] + 0.03))

    for question_center, method_center in zip(question_centers, method_centers, strict=True):
        add_arrow(ax, (question_center[0] + 0.11, question_center[1]), (method_center[0] - 0.12, method_center[1]))

    chain_labels = [
        "绿电指标分析",
        "离散/连续调度优化",
        "离网储能配置",
        "经济性对比",
        "政策建议",
    ]
    chain_x = [0.05, 0.25, 0.48, 0.67, 0.83]
    for idx, (x, label) in enumerate(zip(chain_x, chain_labels, strict=True)):
        add_box(ax, x, 0.03, 0.14, 0.08, label, "#FFF7E8", fontsize=9.3)
        if idx < len(chain_x) - 1:
            add_arrow(ax, (x + 0.14, 0.07), (chain_x[idx + 1], 0.07), color=COLORS["re"])

    return fig


def build_figure_2_2() -> plt.Figure:
    """Create the energy-flow topology diagram."""

    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    wind = add_box(ax, 0.05, 0.72, 0.16, 0.12, "风电\n40 MW", COLORS["light_blue"])
    pv = add_box(ax, 0.05, 0.48, 0.16, 0.12, "光伏\n64 MW", COLORS["light_orange"])
    grid = add_box(ax, 0.05, 0.24, 0.16, 0.12, "外部电网\n购电 / 售电", "#F4E1E7")
    bus = add_box(ax, 0.34, 0.47, 0.16, 0.16, "园区电力母线", "#F7F9FB")
    storage = add_box(ax, 0.34, 0.18, 0.16, 0.12, "储能系统\nSOC, Pch, Pdis", "#D8EED6")
    alk = add_box(ax, 0.62, 0.70, 0.18, 0.12, "ALK 电解槽\n10 MW / 140 kg-H$_2$/h", "#E8F0FE", fontsize=9.2)
    pem = add_box(ax, 0.62, 0.50, 0.18, 0.12, "PEM 电解槽\n10 MW / 160 kg-H$_2$/h", "#E8F0FE", fontsize=9.2)
    load = add_box(ax, 0.62, 0.30, 0.18, 0.12, "常规电负荷\n峰值 6 MW", "#F1F5F9")
    nh3 = add_box(ax, 0.80, 0.55, 0.16, 0.14, "合成氨装置\n0.75 MW / 1.5 t/h", "#FCE6CC", fontsize=9.2)
    product = add_box(ax, 0.80, 0.30, 0.16, 0.10, "氨产品\n36-72 t/day", "#FFF3BF")

    for source in [wind, pv]:
        add_arrow(ax, (source[0] + 0.09, source[1]), (bus[0] - 0.10, bus[1]), color=COLORS["re"], linewidth=1.4)
    add_arrow(ax, (grid[0] + 0.09, grid[1] + 0.02), (bus[0] - 0.10, bus[1] - 0.04), color=COLORS["buy"], linewidth=1.3)
    add_arrow(ax, (bus[0] - 0.10, bus[1] - 0.07), (grid[0] + 0.09, grid[1] - 0.02), color=COLORS["sell"], linewidth=1.3)
    add_arrow(ax, (bus[0], bus[1] - 0.12), (storage[0], storage[1] + 0.06), color=COLORS["charge"], linewidth=1.3)
    add_arrow(ax, (storage[0] + 0.02, storage[1] + 0.01), (bus[0] - 0.01, bus[1] - 0.12), color=COLORS["discharge"], linewidth=1.3)

    for sink in [alk, pem, load]:
        add_arrow(ax, (bus[0] + 0.10, bus[1]), (sink[0] - 0.10, sink[1]), color=COLORS["re"], linewidth=1.4)
    add_arrow(ax, (alk[0] + 0.10, alk[1] - 0.03), (nh3[0] - 0.10, nh3[1] + 0.02), color="#1D9A6C", linewidth=1.3)
    add_arrow(ax, (pem[0] + 0.10, pem[1] + 0.03), (nh3[0] - 0.10, nh3[1] - 0.01), color="#1D9A6C", linewidth=1.3)
    add_arrow(ax, (nh3[0], nh3[1] - 0.10), (product[0], product[1] + 0.05), color="#8C6D1F", linewidth=1.3)

    ax.text(0.50, 0.90, "电力流", color=COLORS["re"], fontsize=9)
    ax.text(0.79, 0.82, "氢气流", color="#1D9A6C", fontsize=9)
    ax.text(0.90, 0.44, "氨产品流", color="#8C6D1F", fontsize=9, ha="center")
    return fig


def build_vertical_flowchart(labels: list[str], figsize: tuple[float, float]) -> plt.Figure:
    """Create a generic vertical flowchart."""

    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    y_top = 0.86
    height = 0.10
    centers: list[tuple[float, float]] = []
    for idx, label in enumerate(labels):
        y = y_top - idx * 0.13
        centers.append(add_box(ax, 0.20, y, 0.60, height, label, "#F7F9FB"))
        if idx > 0:
            add_arrow(ax, (centers[idx - 1][0], centers[idx - 1][1] - 0.06), (centers[idx][0], centers[idx][1] + 0.06))
    return fig


def build_figure_5_4() -> plt.Figure:
    """Create the problem-one mathematical-framework figure."""

    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    add_box(ax, 0.03, 0.70, 0.24, 0.14, r"$P_{\mathrm{w}}(t)=p_{\mathrm{w}}^*(t)\times 40$", COLORS["light_blue"], fontsize=11)
    add_box(ax, 0.03, 0.48, 0.24, 0.14, r"$P_{\mathrm{pv}}(t)=p_{\mathrm{pv}}^*(t)\times 64$", COLORS["light_orange"], fontsize=11)
    add_box(ax, 0.03, 0.26, 0.24, 0.14, r"$P_{\mathrm{conv}}(t)=p_{\mathrm{L}}^*(t)\times 6$", "#EEF2F7", fontsize=11)

    add_box(ax, 0.35, 0.58, 0.28, 0.18, r"$P_{\mathrm{RE}}(t)=P_{\mathrm{w}}(t)+P_{\mathrm{pv}}(t)$" "\n" r"$P_{\mathrm{load}}(t)=P_{\mathrm{ALK}}+P_{\mathrm{PEM}}+P_{\mathrm{NH_3}}+P_{\mathrm{conv}}(t)$", "#F7F9FB", fontsize=10.3)
    add_box(ax, 0.35, 0.30, 0.28, 0.12, r"$\Delta P(t)=P_{\mathrm{RE}}(t)-P_{\mathrm{load}}(t)$", "#FFF7E8", fontsize=11)
    add_box(ax, 0.72, 0.64, 0.20, 0.12, r"$\Delta P>0\Rightarrow P_{\mathrm{sell}}(t)$", "#D8EED6", fontsize=10.2)
    add_box(ax, 0.72, 0.44, 0.20, 0.12, r"$\Delta P<0\Rightarrow P_{\mathrm{buy}}(t)$", "#F4D9E4", fontsize=10.2)
    add_box(ax, 0.68, 0.10, 0.28, 0.20, "R1, R2, R3\n阈值：R1>60%，R2>30%，R3<20%\n吨氨成本 $C_{\\mathrm{ton}}$", "#F7F9FB", fontsize=9.8)

    add_arrow(ax, (0.27, 0.77), (0.35, 0.67))
    add_arrow(ax, (0.27, 0.55), (0.35, 0.67))
    add_arrow(ax, (0.27, 0.33), (0.35, 0.62))
    add_arrow(ax, (0.49, 0.58), (0.49, 0.42))
    add_arrow(ax, (0.63, 0.36), (0.72, 0.49))
    add_arrow(ax, (0.63, 0.36), (0.72, 0.69))
    add_arrow(ax, (0.82, 0.44), (0.82, 0.30))
    add_arrow(ax, (0.82, 0.64), (0.82, 0.30))
    return fig


def build_figure_5_5(context: dict[str, object]) -> plt.Figure:
    """Create the typical-day power-balance curve for problem one."""

    dispatch = context["problem1_dispatch"].copy()
    hours = dispatch["hour"].to_numpy()
    fig, ax = plt.subplots(figsize=(6.5, 4.0))
    ax.plot(hours, dispatch["P_wind_mw"], color=COLORS["wind"], linewidth=1.8, label="风电")
    ax.plot(hours, dispatch["P_pv_mw"], color=COLORS["pv"], linewidth=1.8, label="光伏")
    ax.plot(hours, dispatch["P_RE_mw"], color=COLORS["re"], linewidth=2.2, label="新能源总出力")
    ax.plot(hours, dispatch["P_total_mw"], color=COLORS["load"], linewidth=2.2, label="园区总负荷")
    ax.fill_between(
        hours,
        dispatch["P_RE_mw"],
        dispatch["P_total_mw"],
        where=dispatch["P_total_mw"] >= dispatch["P_RE_mw"],
        color=COLORS["buy"],
        alpha=0.18,
        hatch="//",
        edgecolor=COLORS["buy"],
        linewidth=0.0,
        label="购电缺口",
    )
    ax.fill_between(
        hours,
        dispatch["P_total_mw"],
        dispatch["P_RE_mw"],
        where=dispatch["P_RE_mw"] >= dispatch["P_total_mw"],
        color=COLORS["sell"],
        alpha=0.15,
        label="上网余量",
    )
    ax.annotate("中午风光高峰", xy=(12, float(dispatch.loc[dispatch["hour"] == 12, "P_RE_mw"].iloc[0])), xytext=(9.0, 55.0), arrowprops={"arrowstyle": "->", "color": COLORS["gray_line"]}, fontsize=8.5)
    ax.annotate("夜间购电", xy=(2, float(dispatch.loc[dispatch["hour"] == 2, "P_total_mw"].iloc[0])), xytext=(3.3, 34.0), arrowprops={"arrowstyle": "->", "color": COLORS["gray_line"]}, fontsize=8.5)
    ax.set_xlim(0, 23)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("时间 / h")
    ax.set_ylabel("功率 / MW")
    ax.grid(True, linestyle="--", alpha=0.25)
    ax.legend(ncol=2, loc="upper center")
    return fig


def build_figure_5_6(context: dict[str, object]) -> plt.Figure:
    """Create the green-metric threshold comparison chart."""

    metrics = context["problem1_metrics"].iloc[0]
    labels = ["R1\n自发自用比例", "R2\n绿电比例", "R3\n上网比例"]
    actual = [
        float(metrics["self_use_ratio"]),
        float(metrics["green_power_ratio"]),
        float(metrics["sell_ratio"]),
    ]
    thresholds = [
        float(metrics["self_use_ratio_threshold"]),
        float(metrics["green_power_ratio_threshold"]),
        float(metrics["sell_ratio_threshold"]),
    ]
    passes = [
        bool(metrics["self_use_ratio_pass"]),
        bool(metrics["green_power_ratio_pass"]),
        bool(metrics["sell_ratio_pass"]),
    ]
    x = np.arange(3)
    fig, ax = plt.subplots(figsize=(6.5, 4.0))
    actual_colors = [COLORS["all_ok"] if flag else COLORS["none"] for flag in passes]
    ax.bar(x - 0.16, np.asarray(actual) * 100, width=0.32, color=actual_colors, label="实际值")
    ax.bar(x + 0.16, np.asarray(thresholds) * 100, width=0.32, color="#D5DBE3", label="阈值")
    for idx, (value, flag) in enumerate(zip(actual, passes, strict=True)):
        ax.text(idx - 0.16, value * 100 + 2.0, "达标" if flag else "未达标", ha="center", va="bottom", fontsize=8.5)
    ax.text(2, thresholds[2] * 100 + 5.5, "R3 越低越好", ha="center", fontsize=8.3, color=COLORS["gray_line"])
    ax.set_xticks(x, labels)
    ax.set_ylabel("指标值 / %")
    ax.set_ylim(0, max(max(actual), max(thresholds)) * 100 + 18)
    ax.grid(True, axis="y", linestyle="--", alpha=0.25)
    ax.legend()
    return fig


def build_figure_6_8(context: dict[str, object]) -> plt.Figure:
    """Create the Gantt-style discrete on/off schedule figure."""

    targets = [72, 63, 54, 45, 36]
    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    y_ticks: list[float] = []
    y_labels: list[str] = []
    row_height = 8
    base_y = 10
    palette = ["#285C9E", "#4C78A8", "#7B8AA6", "#D99559", "#C84C61"]

    for idx, (target, color) in enumerate(zip(targets, palette, strict=True)):
        dispatch = context["problem2_dispatch"][target]
        y = base_y + (len(targets) - idx - 1) * 12
        ax.broken_barh([(0, 24)], (y, row_height), facecolors="#F1F5F9", edgecolors="#D5DBE3")
        segments = contiguous_segments(dispatch["u"].to_numpy())
        active_segments = [(start, end - start) for start, end in segments]
        if active_segments:
            ax.broken_barh(active_segments, (y, row_height), facecolors=color)
        on_hours = int(dispatch["u"].sum())
        y_ticks.append(y + row_height / 2)
        y_labels.append(f"{target} 吨/日（{on_hours} h）")
        ax.text(24.3, y + row_height / 2, f"{on_hours} h", va="center", fontsize=8.7)

    ax.set_xlim(0, 25.6)
    ax.set_ylim(5, 5 + len(targets) * 12)
    ax.set_xticks(range(0, 25, 2))
    ax.set_xlabel("时间 / h")
    ax.set_yticks(y_ticks, y_labels)
    ax.grid(True, axis="x", linestyle="--", alpha=0.25)
    return fig


def build_figure_6_9(context: dict[str, object]) -> plt.Figure:
    """Create the cost-versus-production curve for problem two."""

    df = context["problem2_typical"].copy().sort_values("target_ammonia_tpd")
    x = df["target_ammonia_tpd"].to_numpy()
    y = df["cost_per_ton_yuan_per_t"].to_numpy()
    min_idx = int(np.argmin(y))
    fig, ax = plt.subplots(figsize=(6.5, 4.0))
    ax.fill_between(x, y, y.min() - 150, color="#FCE6CC", alpha=0.6)
    ax.plot(x, y, color=COLORS["buy"], linewidth=2.0, marker="o")
    ax.scatter([x[min_idx]], [y[min_idx]], color=COLORS["all_ok"], s=42, zorder=5)
    for target, cost in zip(x, y, strict=True):
        ax.text(target, cost + 45, fmt(cost), ha="center", fontsize=8.2)
    ax.annotate("最低成本点", xy=(x[min_idx], y[min_idx]), xytext=(x[min_idx] + 4, y[min_idx] + 260), arrowprops={"arrowstyle": "->", "color": COLORS["gray_line"]}, fontsize=8.5)
    ax.set_xlabel("日产量 / 吨")
    ax.set_ylabel("吨氨成本 / (元/t)")
    ax.grid(True, linestyle="--", alpha=0.25)
    return fig


def build_figure_6_10(context: dict[str, object]) -> plt.Figure:
    """Create the scenario cost boxplot for problem two."""

    targets = [72, 63, 54, 45, 36]
    data = [context["problem2_scenarios"][target]["cost_per_ton_yuan_per_t"].to_numpy() for target in targets]
    fig, ax = plt.subplots(figsize=(6.5, 4.0))
    box = ax.boxplot(
        data,
        patch_artist=True,
        tick_labels=[str(target) for target in targets],
        widths=0.56,
        showmeans=True,
    )
    box_colors = ["#C9D8F0", "#E9D7B9", "#F6E39E", "#E8C9D3", "#D7E9D0"]
    for patch, color in zip(box["boxes"], box_colors, strict=True):
        patch.set_facecolor(color)
        patch.set_edgecolor("#4B5563")
    for median in box["medians"]:
        median.set_color("#2F3640")
        median.set_linewidth(1.3)
    ax.set_xlabel("日产量 / 吨")
    ax.set_ylabel("吨氨成本 / (元/t)")
    ax.grid(True, axis="y", linestyle="--", alpha=0.25)
    return fig


def build_figure_6_11(context: dict[str, object]) -> plt.Figure:
    """Create the annual cost distribution figure for problem two."""

    targets = [72, 63, 54, 45, 36]
    palette = ["#295E9A", "#4E79A7", "#F28E2B", "#E15759", "#8C6BB1"]
    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    global_min = (None, None, float("inf"))
    global_max = (None, None, float("-inf"))

    for target, color in zip(targets, palette, strict=True):
        series = np.sort(context["problem2_scenarios"][target]["cost_per_ton_yuan_per_t"].to_numpy())
        x = np.arange(1, len(series) + 1) * 15
        ax.step(x, series, where="mid", color=color, linewidth=1.8, label=f"{target} 吨/日（均值 {fmt(series.mean())}）")
        local_min = float(series.min())
        local_max = float(series.max())
        if local_min < global_min[2]:
            global_min = (target, int(x[np.argmin(series)]), local_min)
        if local_max > global_max[2]:
            global_max = (target, int(x[np.argmax(series)]), local_max)

    ax.annotate(
        f"最低：{global_min[0]} 吨/日，{fmt(global_min[2])}",
        xy=(global_min[1], global_min[2]),
        xytext=(60, global_min[2] + 250),
        arrowprops={"arrowstyle": "->", "color": COLORS["gray_line"]},
        fontsize=8.3,
    )
    ax.annotate(
        f"最高：{global_max[0]} 吨/日，{fmt(global_max[2])}",
        xy=(global_max[1], global_max[2]),
        xytext=(180, global_max[2] - 420),
        arrowprops={"arrowstyle": "->", "color": COLORS["gray_line"]},
        fontsize=8.3,
    )
    ax.set_xlabel("累计代表天数 / d")
    ax.set_ylabel("吨氨成本 / (元/t)")
    ax.grid(True, linestyle="--", alpha=0.25)
    ax.legend(loc="upper left")
    return fig


def build_figure_7_13(context: dict[str, object]) -> plt.Figure:
    """Create the multi-panel continuous-dispatch figure for problem three."""

    targets = [72, 63, 54, 45, 36]
    fig, axes = plt.subplots(3, 2, figsize=(8.0, 9.2), sharex=True)
    axes_flat = axes.flatten()

    for idx, target in enumerate(targets):
        ax = axes_flat[idx]
        dispatch = context["problem3_dispatch"][target].copy()
        hours = dispatch["hour"].to_numpy()
        add_panel_title(ax, f"{target} 吨/日")
        ax.plot(hours, dispatch["P_RE_mw"], color=COLORS["re"], linewidth=1.8, label="新能源出力")
        ax.plot(hours, dispatch["P_total_mw"], color=COLORS["load"], linewidth=1.8, label="总负荷")
        net_exchange = dispatch["P_buy_mw"] - dispatch["P_sell_mw"]
        ax.bar(hours, net_exchange, color=np.where(net_exchange >= 0, COLORS["buy"], COLORS["sell"]), alpha=0.25, width=0.8, label="净购售电")
        ax.set_ylabel("功率 / MW")
        ax.set_xlim(0, 23)
        ax.set_xticks(range(0, 24, 4))
        ax.grid(True, linestyle="--", alpha=0.20)
        ax2 = ax.twinx()
        ax2.plot(hours, dispatch["r"] * 100.0, color="#111827", linewidth=1.4, linestyle="--", marker="o", markersize=2.4, label="负荷率")
        ax2.set_ylim(0, 110)
        ax2.set_ylabel("负荷率 / %")

    axes_flat[-1].axis("off")
    legend_items = [
        Line2D([0], [0], color=COLORS["re"], lw=1.8, label="新能源出力"),
        Line2D([0], [0], color=COLORS["load"], lw=1.8, label="总负荷"),
        Line2D([0], [0], color="#111827", lw=1.4, ls="--", marker="o", markersize=3, label="负荷率"),
        Rectangle((0, 0), 1, 1, facecolor=COLORS["buy"], alpha=0.25, label="购电为正"),
        Rectangle((0, 0), 1, 1, facecolor=COLORS["sell"], alpha=0.25, label="售电为负"),
    ]
    fig.legend(handles=legend_items, loc="upper center", ncol=5, bbox_to_anchor=(0.5, 0.995))
    for ax in axes[-1, :]:
        ax.set_xlabel("时间 / h")
    return fig


def build_figure_7_14(context: dict[str, object]) -> plt.Figure:
    """Create the cost-reduction horizontal bar chart."""

    p2 = context["problem2_annual"].set_index("target_ammonia_tpd")
    p3 = context["problem3_annual"].set_index("target_ammonia_tpd")
    targets = [72, 63, 54, 45, 36]
    reduction_amount = [float(p2.loc[target, "annual_cost_per_ton_yuan_per_t"] - p3.loc[target, "annual_cost_per_ton_yuan_per_t"]) for target in targets]
    reduction_ratio = [amount / float(p2.loc[target, "annual_cost_per_ton_yuan_per_t"]) * 100.0 if float(p2.loc[target, "annual_cost_per_ton_yuan_per_t"]) > 0 else 0.0 for target, amount in zip(targets, reduction_amount, strict=True)]
    fig, ax = plt.subplots(figsize=(6.5, 4.0))
    y = np.arange(len(targets))
    ax.barh(y, reduction_ratio, color=["#D5DBE3" if value <= 1e-9 else COLORS["sell"] for value in reduction_ratio])
    for yi, ratio, amount in zip(y, reduction_ratio, reduction_amount, strict=True):
        ax.text(ratio + 0.6, yi, f"{ratio:.1f}%（-{fmt(amount)} 元/t）", va="center", fontsize=8.3)
    ax.set_yticks(y, [f"{target} 吨/日" for target in targets])
    ax.invert_yaxis()
    ax.set_xlabel("成本降低比例 / %")
    ax.grid(True, axis="x", linestyle="--", alpha=0.25)
    return fig


def build_figure_7_15(context: dict[str, object]) -> plt.Figure:
    """Create the compliance-comparison stacked bars."""

    targets = [72, 63, 54, 45, 36]
    p2 = context["problem2_annual"].set_index("target_ammonia_tpd")
    p3 = context["problem3_annual"].set_index("target_ammonia_tpd")
    fig, axes = plt.subplots(2, 1, figsize=(6.8, 5.8), sharex=True)

    for ax, frame, title in [
        (axes[0], p2, "问题二：离散调节"),
        (axes[1], p3, "问题三：连续调节"),
    ]:
        all_ok = np.asarray([int(frame.loc[target, "all_satisfied_scenarios"]) for target in targets])
        partial = np.asarray([int(frame.loc[target, "partial_satisfied_scenarios"]) for target in targets])
        none = np.asarray([int(frame.loc[target, "none_satisfied_scenarios"]) for target in targets])
        x = np.arange(len(targets))
        ax.bar(x, all_ok, color=COLORS["all_ok"], label="全满足")
        ax.bar(x, partial, bottom=all_ok, color=COLORS["partial"], label="部分满足")
        ax.bar(x, none, bottom=all_ok + partial, color=COLORS["none"], label="全不满足")
        for xi, a, p, n in zip(x, all_ok, partial, none, strict=True):
            if a > 0:
                ax.text(xi, a / 2, str(a), ha="center", va="center", fontsize=8)
            if p > 0:
                ax.text(xi, a + p / 2, str(p), ha="center", va="center", fontsize=8)
            if n > 0:
                ax.text(xi, a + p + n / 2, str(n), ha="center", va="center", fontsize=8, color="white")
        add_panel_title(ax, title)
        ax.set_ylim(0, 24.5)
        ax.set_ylabel("场景数量")
        ax.grid(True, axis="y", linestyle="--", alpha=0.20)

    axes[1].set_xticks(np.arange(len(targets)), [str(target) for target in targets])
    axes[1].set_xlabel("日产量 / 吨")
    axes[0].legend(ncol=3, loc="upper center")
    return fig


def build_figure_8_17(context: dict[str, object]) -> plt.Figure:
    """Create the scenario-wise off-grid production comparison."""

    without_storage = context["problem4_without_storage"].copy().sort_values(["wind_scenario", "pv_scenario"])
    with_storage = context["problem4_with_storage_economic"].copy().sort_values(["wind_scenario", "pv_scenario"])
    labels = without_storage["scenario_id"].tolist()
    x = np.arange(len(labels))
    width = 0.38
    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    ax.bar(x - width / 2, without_storage["daily_ammonia_t"], width=width, color="#C9D8F0", edgecolor="#5A78A5", label="无储能")
    ax.bar(x + width / 2, with_storage["daily_ammonia_t"], width=width, color="#F6D8AE", edgecolor="#C77C2F", label="有储能（经济最优）")
    ax.axhline(72.0, color=COLORS["gray_line"], linestyle="--", linewidth=1.0, label="72 吨/日参考线")
    diff = with_storage["daily_ammonia_t"] - without_storage["daily_ammonia_t"]
    max_gain_idx = int(diff.idxmax())
    min_case_idx = int(with_storage["daily_ammonia_t"].idxmin())
    ax.annotate("增益最大", xy=(max_gain_idx, with_storage.loc[max_gain_idx, "daily_ammonia_t"]), xytext=(max_gain_idx - 2, with_storage.loc[max_gain_idx, "daily_ammonia_t"] + 7), arrowprops={"arrowstyle": "->", "color": COLORS["gray_line"]}, fontsize=8.3)
    ax.annotate("最低产量场景", xy=(min_case_idx, with_storage.loc[min_case_idx, "daily_ammonia_t"]), xytext=(min_case_idx + 0.5, with_storage.loc[min_case_idx, "daily_ammonia_t"] + 8), arrowprops={"arrowstyle": "->", "color": COLORS["gray_line"]}, fontsize=8.3)
    ax.set_xticks(x, labels, rotation=70)
    ax.set_xlabel("场景编号")
    ax.set_ylabel("日产氨量 / 吨")
    ax.grid(True, axis="y", linestyle="--", alpha=0.25)
    ax.legend(ncol=3, loc="upper center")
    return fig


def build_figure_8_18(context: dict[str, object]) -> plt.Figure:
    """Create the storage SOC and charge/discharge profile for the max-curtail scenario."""

    dispatch = context["problem4_max_dispatch_economic"].copy()
    capacity = float(dispatch["SOC_mwh"].max() / 0.9) if float(dispatch["SOC_mwh"].max()) > 0 else 1.0
    soc_pct = dispatch["SOC_mwh"] / capacity * 100.0
    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    ax.fill_between(dispatch["hour"], 0, soc_pct, color=COLORS["storage"], alpha=0.22, label="SOC")
    ax.plot(dispatch["hour"], soc_pct, color=COLORS["storage"], linewidth=1.8)
    ax.axhline(10.0, color=COLORS["gray_line"], linestyle="--", linewidth=1.0)
    ax.axhline(50.0, color="#9CA3AF", linestyle=":", linewidth=1.0)
    ax.axhline(90.0, color=COLORS["gray_line"], linestyle="--", linewidth=1.0)
    ax.set_xlabel("时间 / h")
    ax.set_ylabel("SOC / %")
    ax.set_xlim(0, 23)
    ax.set_xticks(range(0, 24, 2))
    ax.set_ylim(0, 100)
    ax.grid(True, linestyle="--", alpha=0.20)

    ax2 = ax.twinx()
    ax2.bar(dispatch["hour"], dispatch["P_charge_mw"], width=0.8, color=COLORS["charge"], alpha=0.55, label="充电功率")
    ax2.bar(dispatch["hour"], -dispatch["P_discharge_mw"], width=0.8, color=COLORS["discharge"], alpha=0.55, label="放电功率")
    ax2.set_ylabel("充放电功率 / MW")
    ax2.axhline(0.0, color="#9CA3AF", linewidth=0.9)

    legend_items = [
        Line2D([0], [0], color=COLORS["storage"], lw=1.8, label="SOC"),
        Rectangle((0, 0), 1, 1, facecolor=COLORS["charge"], alpha=0.55, label="充电功率"),
        Rectangle((0, 0), 1, 1, facecolor=COLORS["discharge"], alpha=0.55, label="放电功率"),
    ]
    ax.legend(handles=legend_items, loc="upper left")
    return fig


def build_figure_8_19(context: dict[str, object]) -> plt.Figure:
    """Create the storage-capacity sweep figure."""

    sweep = context["problem4_capacity_sweep"].copy().sort_values("battery_capacity_mwh")
    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    ax.plot(sweep["battery_capacity_mwh"], sweep["avg_daily_ammonia_t"], color=COLORS["storage"], linewidth=2.0, marker="o", markersize=3.5, label="平均日产氨量")
    ax.set_xlabel("储能容量 / MWh")
    ax.set_ylabel("日产氨量 / 吨")
    ax.grid(True, linestyle="--", alpha=0.20)

    ax2 = ax.twinx()
    ax2.plot(sweep["battery_capacity_mwh"], sweep["cost_per_ton_yuan_per_t"], color=COLORS["buy"], linewidth=2.0, marker="s", markersize=3.5, label="年加权吨氨成本")
    ax2.set_ylabel("吨氨成本 / (元/t)")

    econ_row = sweep.loc[sweep["is_economic_optimum_positive"]].iloc[0]
    tech_row = sweep.loc[sweep["is_technical_optimum"]].iloc[0]
    ax.scatter([econ_row["battery_capacity_mwh"]], [econ_row["avg_daily_ammonia_t"]], color=COLORS["all_ok"], s=48, zorder=5)
    ax2.scatter([econ_row["battery_capacity_mwh"]], [econ_row["cost_per_ton_yuan_per_t"]], color=COLORS["all_ok"], s=48, zorder=5)
    ax.annotate(
        f"经济最优 {int(econ_row['battery_capacity_mwh'])} MWh",
        xy=(econ_row["battery_capacity_mwh"], econ_row["avg_daily_ammonia_t"]),
        xytext=(econ_row["battery_capacity_mwh"] + 18, econ_row["avg_daily_ammonia_t"] + 0.6),
        arrowprops={"arrowstyle": "->", "color": COLORS["gray_line"]},
        fontsize=8.3,
    )
    ax2.annotate(
        f"技术最优 {int(tech_row['battery_capacity_mwh'])} MWh",
        xy=(tech_row["battery_capacity_mwh"], tech_row["cost_per_ton_yuan_per_t"]),
        xytext=(tech_row["battery_capacity_mwh"] - 70, tech_row["cost_per_ton_yuan_per_t"] - 180),
        arrowprops={"arrowstyle": "->", "color": COLORS["gray_line"]},
        fontsize=8.3,
    )
    return fig


def build_figure_8_20(context: dict[str, object]) -> plt.Figure:
    """Create the multi-dimensional economic radar chart."""

    mode_summary = context["problem4_mode_summary"]
    rows = {
        "联网运行": mode_row(mode_summary, "联网运行（同产量参考）"),
        "离网无储能": mode_row(mode_summary, "离网无储能"),
        "离网有储能": mode_row(mode_summary, "离网有储能（经济最优）"),
    }
    metrics = {
        "成本经济性": {name: float(row["cost_per_ton_yuan_per_t"]) for name, row in rows.items()},
        "年产量": {name: float(row["annual_ammonia_t"]) for name, row in rows.items()},
        "产能利用率": {name: float(row["annual_capacity_utilization_ratio"]) for name, row in rows.items()},
        "绿电消纳能力": {name: float(row["annual_re_utilization_ratio"]) for name, row in rows.items()},
        "运行稳定性": {name: float(row["annual_shortage_hours"]) for name, row in rows.items()},
        "投资需求": {name: float(row["battery_capacity_mwh"]) for name, row in rows.items()},
    }

    def normalize(values: dict[str, float], reverse: bool = False) -> dict[str, float]:
        raw = np.asarray(list(values.values()), dtype=float)
        low = float(np.nanmin(raw))
        high = float(np.nanmax(raw))
        if abs(high - low) < 1e-9:
            return {key: 1.0 for key in values}
        output = {}
        for key, value in values.items():
            if reverse:
                output[key] = (high - value) / (high - low)
            else:
                output[key] = (value - low) / (high - low)
        return output

    normalized = {
        "成本经济性": normalize(metrics["成本经济性"], reverse=True),
        "年产量": normalize(metrics["年产量"]),
        "产能利用率": normalize(metrics["产能利用率"]),
        "绿电消纳能力": normalize(metrics["绿电消纳能力"]),
        "运行稳定性": normalize(metrics["运行稳定性"], reverse=True),
        "投资需求": normalize(metrics["投资需求"], reverse=True),
    }

    labels = list(normalized.keys())
    angles = np.linspace(0, 2 * math.pi, len(labels), endpoint=False).tolist()
    angles += angles[:1]
    fig = plt.figure(figsize=(5.8, 5.8))
    ax = fig.add_subplot(111, polar=True)
    palette = {
        "联网运行": "#295E9A",
        "离网无储能": "#F28E2B",
        "离网有储能": "#54A24B",
    }
    for name, color in palette.items():
        values = [normalized[label][name] for label in labels]
        values += values[:1]
        ax.plot(angles, values, color=color, linewidth=1.8, label=name)
        ax.fill(angles, values, color=color, alpha=0.16)
    ax.set_xticks(angles[:-1], labels)
    ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_yticklabels(["0.2", "0.4", "0.6", "0.8", "1.0"])
    ax.set_ylim(0, 1.0)
    ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.10))
    return fig


def generate_all_figures() -> dict[str, dict[str, str]]:
    """Generate all final paper figures and return their output paths."""

    ensure_report_directories()
    backup_existing_figures()
    configure_paper_style()
    context = load_pipeline_context()

    figures = {
        "fig1_1_technical_route": build_figure_1_1(),
        "fig2_2_energy_flow_topology": build_figure_2_2(),
        "fig5_3_problem1_flowchart": build_vertical_flowchart(
            [
                "读取附件数据",
                "计算风光发电功率",
                "计算园区总用电负荷",
                "功率平衡计算",
                "判断净功率正负",
                "购电 / 售电",
                "计算绿电指标",
                "计算吨氨成本并输出结果",
            ],
            figsize=(6.5, 5.2),
        ),
        "fig5_4_power_balance_framework": build_figure_5_4(),
        "fig5_5_problem1_power_balance": build_figure_5_5(context),
        "fig5_6_green_metrics_threshold": build_figure_5_6(context),
        "fig6_7_problem2_flowchart": build_vertical_flowchart(
            [
                "设定产量序列 72→63→54→45→36",
                "计算扩容后额定功率",
                "逐小时计算边际成本 MC(t)",
                "按 MC 从小到大排序",
                "选择前 Ton 个时段开机",
                "计算功率平衡与成本",
                "统计 R1 / R2 / R3",
                "遍历 24 场景并汇总全年结果",
            ],
            figsize=(6.5, 5.2),
        ),
        "fig6_8_problem2_schedule_gantt": build_figure_6_8(context),
        "fig6_9_problem2_cost_vs_production": build_figure_6_9(context),
        "fig6_10_problem2_cost_boxplot": build_figure_6_10(context),
        "fig6_11_problem2_annual_cost_distribution": build_figure_6_11(context),
        "fig7_12_problem3_flowchart": build_vertical_flowchart(
            [
                "设定产量目标",
                "定义连续负荷率 α(t)∈[0.1, 1.0]",
                "构建 MILP 调度模型",
                "施加功率平衡与产量约束",
                "逐场景求解 24 个风光组合",
                "统计绿电指标与成本",
                "与问题二全年口径对比",
                "输出调度曲线与分布结果",
            ],
            figsize=(6.5, 5.2),
        ),
        "fig7_13_problem3_continuous_dispatch": build_figure_7_13(context),
        "fig7_14_problem3_cost_reduction": build_figure_7_14(context),
        "fig7_15_problem3_compliance_comparison": build_figure_7_15(context),
        "fig8_16_problem4_flowchart": build_vertical_flowchart(
            [
                "设定离网模式",
                "构造 24 个风光组合场景",
                "无储能下计算最大可行产量",
                "识别最大弃电场景",
                "扫描储能容量",
                "施加 SOC 与充放电约束",
                "区分经济最优与技术最优",
                "比较离网与联网经济性",
            ],
            figsize=(6.5, 5.2),
        ),
        "fig8_17_problem4_offgrid_production": build_figure_8_17(context),
        "fig8_18_problem4_storage_soc": build_figure_8_18(context),
        "fig8_19_problem4_storage_capacity_cost": build_figure_8_19(context),
        "fig8_20_grid_vs_offgrid_radar": build_figure_8_20(context),
    }

    outputs: dict[str, dict[str, str]] = {}
    for stem, figure in figures.items():
        outputs[stem] = {key: str(path) for key, path in save_paper_figure(figure, stem).items()}
    return outputs


def main() -> int:
    """Generate the final paper figures."""

    outputs = generate_all_figures()
    payload = {
        "figure_count": len(outputs),
        "figures": outputs,
        "expected_figure_count": len(FIGURE_SPECS),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

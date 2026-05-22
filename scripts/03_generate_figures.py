"""Stage 03: generate the final paper figures in PNG and SVG formats."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from electrician_cup.paper_support import (
    FIGURE_SPECS,
    PNG_DIR,
    SVG_DIR,
    REPRESENTATIVE_DAYS,
    backup_existing_figures,
    configure_paper_style,
    contiguous_segments,
    ensure_report_directories,
    load_pipeline_context,
    save_json,
    save_paper_figure,
)


COLORS = {
    "ink": "#1f2933",
    "muted": "#6b7280",
    "wind": "#4C78A8",
    "pv": "#E39D3E",
    "re": "#C46B22",
    "load": "#2F2F2F",
    "buy": "#C45A6C",
    "sell": "#4E9E67",
    "storage": "#5B8CC0",
    "charge": "#6BAF92",
    "discharge": "#C75B5B",
    "green_ok": "#4E9E67",
    "partial": "#D98E33",
    "bad": "#C45A6C",
    "line_gray": "#95A1AE",
    "grid": "#D8DEE6",
    "soft_blue": "#E7F0FA",
    "soft_orange": "#FBECD9",
    "soft_green": "#E5F3EA",
    "soft_red": "#F8E6EA",
    "soft_gray": "#F4F6F8",
    "soft_purple": "#EEE9F6",
    "hydrogen": "#2E8B8B",
    "ammonia": "#9B7B2E",
}


TARGETS = [72, 63, 54, 45, 36]


def clean_figure_directories() -> None:
    """Keep only the final figure stems in active output directories."""

    stems = {spec.stem for spec in FIGURE_SPECS}
    for directory, suffix in [(PNG_DIR, ".png"), (SVG_DIR, ".svg")]:
        if not directory.exists():
            continue
        for path in directory.iterdir():
            if not path.is_file():
                continue
            if path.name == ".gitkeep":
                continue
            if path.suffix != suffix or path.stem not in stems:
                path.unlink()


def style_axes(ax: plt.Axes, grid_axis: str = "y") -> None:
    """Apply a restrained Nature-like style to data axes."""

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_linewidth(0.8)
    ax.spines["bottom"].set_linewidth(0.8)
    ax.tick_params(length=3.2, width=0.8, colors=COLORS["ink"])
    if grid_axis:
        ax.grid(axis=grid_axis, color=COLORS["grid"], linewidth=0.6, alpha=0.75)
    ax.set_axisbelow(True)


def add_box(
    ax: plt.Axes,
    x: float,
    y: float,
    width: float,
    height: float,
    text: str,
    facecolor: str,
    edgecolor: str = "#B9C2CC",
    fontsize: float = 8.7,
    weight: str = "normal",
) -> tuple[float, float]:
    """Draw a rounded publication-style box and return its center."""

    patch = FancyBboxPatch(
        (x, y),
        width,
        height,
        boxstyle="round,pad=0.015,rounding_size=0.025",
        linewidth=0.8,
        edgecolor=edgecolor,
        facecolor=facecolor,
    )
    ax.add_patch(patch)
    ax.text(
        x + width / 2,
        y + height / 2,
        text,
        ha="center",
        va="center",
        fontsize=fontsize,
        color=COLORS["ink"],
        fontweight=weight,
    )
    return x + width / 2, y + height / 2


def add_diamond(
    ax: plt.Axes,
    center: tuple[float, float],
    width: float,
    height: float,
    text: str,
    facecolor: str,
    edgecolor: str = "#B9C2CC",
    fontsize: float = 8.7,
) -> tuple[float, float]:
    """Draw a decision diamond and return its center."""

    cx, cy = center
    points = np.array(
        [
            [cx, cy + height / 2],
            [cx + width / 2, cy],
            [cx, cy - height / 2],
            [cx - width / 2, cy],
        ]
    )
    ax.add_patch(Polygon(points, closed=True, facecolor=facecolor, edgecolor=edgecolor, linewidth=0.8))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fontsize, color=COLORS["ink"])
    return center


def add_arrow(
    ax: plt.Axes,
    start: tuple[float, float],
    end: tuple[float, float],
    color: str = "#7C8794",
    linewidth: float = 0.9,
    connectionstyle: str | None = None,
) -> None:
    """Draw a clean arrow between two points."""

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


def add_group_background(
    ax: plt.Axes,
    x: float,
    y: float,
    width: float,
    height: float,
    title: str,
    facecolor: str,
) -> None:
    """Draw a subtle group background for schematic panels."""

    ax.add_patch(
        Rectangle((x, y), width, height, facecolor=facecolor, edgecolor="none", alpha=0.9, zorder=0)
    )
    ax.text(
        x + 0.01,
        y + height - 0.03,
        title,
        ha="left",
        va="center",
        fontsize=9.2,
        color=COLORS["ink"],
        fontweight="bold",
    )


def parse_hour_list(text: str) -> list[int]:
    """Parse a comma-separated hour list."""

    if not isinstance(text, str) or not text.strip():
        return []
    return [int(part) for part in text.split(",") if part.strip()]


def scenario_sort(frame: pd.DataFrame) -> pd.DataFrame:
    """Sort scenario tables by wind-scenario then pv-scenario."""

    return frame.sort_values(["wind_scenario", "pv_scenario"]).reset_index(drop=True)


def mode_summary_by_capacity(frame: pd.DataFrame, capacity: float) -> pd.Series:
    """Select one annual mode-summary row by storage capacity."""

    matched = frame.loc[np.isclose(frame["battery_capacity_mwh"], capacity)]
    if matched.empty:
        raise KeyError(f"annual_mode_summary 中缺少容量 {capacity} MWh 的记录。")
    return matched.iloc[0]


def grid_reference_summary(frame: pd.DataFrame) -> dict[str, float]:
    """Aggregate scenario-level grid-reference results to annual summary values."""

    annual_ammonia = float(frame["annual_ammonia_t"].sum())
    annual_cost = float(frame["total_cost_yuan"].sum())
    annual_capacity_utilization = annual_ammonia / (72.0 * REPRESENTATIVE_DAYS * len(frame))
    weighted_self_use_ratio = float((frame["self_use_ratio"] * REPRESENTATIVE_DAYS).sum() / (REPRESENTATIVE_DAYS * len(frame)))
    weighted_green_power_ratio = float(
        (frame["green_power_ratio"] * REPRESENTATIVE_DAYS).sum() / (REPRESENTATIVE_DAYS * len(frame))
    )
    weighted_sell_ratio = float((frame["sell_ratio"] * REPRESENTATIVE_DAYS).sum() / (REPRESENTATIVE_DAYS * len(frame)))
    return {
        "annual_ammonia_t": annual_ammonia,
        "cost_per_ton_yuan_per_t": annual_cost / annual_ammonia,
        "annual_capacity_utilization_ratio": annual_capacity_utilization,
        "green_score": weighted_green_power_ratio,
        "load_served_ratio": 1.0,
        "investment_capacity_mwh": 0.0,
        "weighted_self_use_ratio": weighted_self_use_ratio,
        "weighted_green_power_ratio": weighted_green_power_ratio,
        "weighted_sell_ratio": weighted_sell_ratio,
    }


def build_figure_1_1() -> plt.Figure:
    """Overall technical route."""

    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    add_group_background(ax, 0.03, 0.14, 0.23, 0.78, "研究阶段", COLORS["soft_blue"])
    add_group_background(ax, 0.30, 0.14, 0.28, 0.78, "核心问题", COLORS["soft_orange"])
    add_group_background(ax, 0.62, 0.14, 0.33, 0.78, "建模与求解方法", COLORS["soft_green"])

    stage_labels = ["问题分析", "模型构建", "求解与统计", "结果归纳"]
    stage_y = [0.73, 0.57, 0.41, 0.25]
    stage_centers = [
        add_box(ax, 0.07, y, 0.15, 0.09, label, "#FFFFFF", fontsize=9.2, weight="bold")
        for y, label in zip(stage_y, stage_labels, strict=True)
    ]

    question_labels = [
        "Q1 绿电指标分析",
        "Q2 离散启停优化",
        "Q3 连续负荷调节",
        "Q4 离网储能配置",
        "Q5 系统影响分析",
    ]
    question_y = [0.76, 0.62, 0.48, 0.34, 0.20]
    question_centers = [
        add_box(ax, 0.35, y, 0.18, 0.08, label, "#FFFFFF", fontsize=8.8)
        for y, label in zip(question_y, question_labels, strict=True)
    ]

    method_labels = [
        "数据清洗\nPandas / Excel",
        "功率平衡\n绿电指标",
        "枚举 / 贪心 / MILP\n离散调度",
        "线性规划 / MILP\n连续调度",
        "场景遍历\n储能容量搜索",
    ]
    method_y = [0.76, 0.62, 0.48, 0.34, 0.20]
    method_centers = [
        add_box(ax, 0.69, y, 0.20, 0.08, label, "#FFFFFF", fontsize=8.5)
        for y, label in zip(method_y, method_labels, strict=True)
    ]

    for start, end in zip(stage_centers, question_centers[:4], strict=True):
        add_arrow(ax, (start[0] + 0.08, start[1]), (end[0] - 0.10, end[1]), color=COLORS["line_gray"])
    add_arrow(
        ax,
        (stage_centers[3][0] + 0.08, stage_centers[3][1]),
        (question_centers[4][0] - 0.10, question_centers[4][1]),
        color=COLORS["line_gray"],
    )
    for start, end in zip(question_centers, method_centers, strict=True):
        add_arrow(ax, (start[0] + 0.10, start[1]), (end[0] - 0.11, end[1]), color=COLORS["line_gray"])

    logic_labels = [
        "绿电口径统一",
        "离散/连续调度",
        "离网储能配置",
        "经济性比较",
        "政策建议",
    ]
    logic_x = [0.05, 0.23, 0.42, 0.62, 0.80]
    for idx, (x, label) in enumerate(zip(logic_x, logic_labels, strict=True)):
        add_box(ax, x, 0.04, 0.13, 0.07, label, COLORS["soft_gray"], fontsize=8.4)
        if idx < len(logic_x) - 1:
            add_arrow(ax, (x + 0.13, 0.075), (logic_x[idx + 1], 0.075), color=COLORS["re"])

    ax.text(0.05, 0.95, "数据口径：典型日分析 + 24 场景全年折算", fontsize=8.5, color=COLORS["muted"])
    return fig


def build_figure_2_2() -> plt.Figure:
    """Energy-flow topology."""

    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    add_group_background(ax, 0.04, 0.10, 0.23, 0.78, "电源与电网", COLORS["soft_blue"])
    add_group_background(ax, 0.31, 0.10, 0.18, 0.78, "园区电力母线", COLORS["soft_gray"])
    add_group_background(ax, 0.53, 0.10, 0.42, 0.78, "负荷与工艺系统", COLORS["soft_orange"])

    wind = add_box(ax, 0.08, 0.68, 0.13, 0.10, "风电\n40 MW", "#FFFFFF", fontsize=9.0)
    pv = add_box(ax, 0.08, 0.50, 0.13, 0.10, "光伏\n64 MW", "#FFFFFF", fontsize=9.0)
    grid = add_box(ax, 0.08, 0.28, 0.13, 0.11, "外部电网\n购电 / 售电", "#FFFFFF", fontsize=8.8)
    bus = add_box(ax, 0.35, 0.46, 0.10, 0.16, "电力母线", "#FFFFFF", fontsize=9.4, weight="bold")
    storage = add_box(ax, 0.33, 0.20, 0.14, 0.11, "储能系统\nSOC, Pch, Pdis", "#FFFFFF", fontsize=8.4)

    alk = add_box(ax, 0.58, 0.69, 0.19, 0.10, "ALK 电解槽\n10 MW / 140 kg/h", "#FFFFFF", fontsize=8.5)
    pem = add_box(ax, 0.58, 0.52, 0.19, 0.10, "PEM 电解槽\n10 MW / 160 kg/h", "#FFFFFF", fontsize=8.5)
    load = add_box(ax, 0.58, 0.30, 0.19, 0.10, "常规电负荷\n峰值 6 MW", "#FFFFFF", fontsize=8.5)
    nh3 = add_box(ax, 0.80, 0.52, 0.14, 0.12, "合成氨装置\n0.75 MW / 1.5 t/h", "#FFFFFF", fontsize=8.3)
    product = add_box(ax, 0.80, 0.28, 0.14, 0.09, "氨产品\n36–72 吨/日", "#FFF9E6", fontsize=8.8)

    for source in [wind, pv]:
        add_arrow(ax, (source[0] + 0.07, source[1]), (bus[0] - 0.06, bus[1]), color=COLORS["re"], linewidth=1.2)
    add_arrow(ax, (grid[0] + 0.07, grid[1] + 0.02), (bus[0] - 0.06, bus[1] - 0.05), color=COLORS["buy"], linewidth=1.1)
    add_arrow(ax, (bus[0] - 0.04, bus[1] - 0.09), (grid[0] + 0.08, grid[1] - 0.02), color=COLORS["sell"], linewidth=1.1)
    add_arrow(ax, (bus[0], bus[1] - 0.10), (storage[0], storage[1] + 0.05), color=COLORS["charge"], linewidth=1.1)
    add_arrow(ax, (storage[0] + 0.02, storage[1] + 0.01), (bus[0] - 0.01, bus[1] - 0.10), color=COLORS["discharge"], linewidth=1.1)

    for sink in [alk, pem, load]:
        add_arrow(ax, (bus[0] + 0.05, bus[1]), (sink[0] - 0.10, sink[1]), color=COLORS["re"], linewidth=1.2)
    add_arrow(ax, (alk[0] + 0.10, alk[1] - 0.02), (nh3[0] - 0.08, nh3[1] + 0.03), color=COLORS["hydrogen"], linewidth=1.1)
    add_arrow(ax, (pem[0] + 0.10, pem[1] + 0.02), (nh3[0] - 0.08, nh3[1] - 0.02), color=COLORS["hydrogen"], linewidth=1.1)
    add_arrow(ax, (nh3[0], nh3[1] - 0.09), (product[0], product[1] + 0.045), color=COLORS["ammonia"], linewidth=1.1)

    ax.text(0.64, 0.90, "电力流", color=COLORS["re"], fontsize=8.6)
    ax.text(0.79, 0.82, "氢气流", color=COLORS["hydrogen"], fontsize=8.6)
    ax.text(0.86, 0.40, "氨产品流", color=COLORS["ammonia"], fontsize=8.6, ha="center")
    return fig


def build_problem1_flowchart() -> plt.Figure:
    """Problem-one flowchart."""

    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    steps = [
        ("读取附件 1/2/7/8 数据", 0.43, 0.84, COLORS["soft_blue"]),
        ("计算风电、光伏小时功率", 0.43, 0.68, COLORS["soft_orange"]),
        ("计算园区总用电负荷", 0.43, 0.52, COLORS["soft_green"]),
    ]
    centers = [add_box(ax, x, y, 0.22, 0.09, label, fc) for label, x, y, fc in steps]
    for first, second in zip(centers[:-1], centers[1:], strict=True):
        add_arrow(ax, (first[0], first[1] - 0.06), (second[0], second[1] + 0.06))

    diamond = add_diamond(ax, (0.54, 0.36), 0.22, 0.12, "判断净功率\nΔP(t)", COLORS["soft_gray"])
    add_arrow(ax, (centers[-1][0], centers[-1][1] - 0.06), (diamond[0], diamond[1] + 0.07))

    sell = add_box(ax, 0.15, 0.18, 0.20, 0.09, "ΔP > 0\n计算上网功率", COLORS["soft_green"])
    buy = add_box(ax, 0.63, 0.18, 0.20, 0.09, "ΔP < 0\n计算购电功率", COLORS["soft_red"])
    add_arrow(ax, (diamond[0] - 0.09, diamond[1] - 0.03), (sell[0] + 0.08, sell[1] + 0.06))
    add_arrow(ax, (diamond[0] + 0.09, diamond[1] - 0.03), (buy[0] - 0.08, buy[1] + 0.06))
    ax.text(0.31, 0.27, "是", fontsize=8.2, color=COLORS["muted"])
    ax.text(0.69, 0.27, "否", fontsize=8.2, color=COLORS["muted"])

    final_box = add_box(ax, 0.38, 0.04, 0.30, 0.09, "计算 R1/R2/R3 与吨氨成本\n输出表格与图形", "#FFFFFF")
    add_arrow(ax, (sell[0] + 0.10, sell[1] - 0.05), (final_box[0] - 0.07, final_box[1] + 0.06))
    add_arrow(ax, (buy[0] - 0.10, buy[1] - 0.05), (final_box[0] + 0.07, final_box[1] + 0.06))
    return fig


def build_figure_5_4() -> plt.Figure:
    """Power-balance framework."""

    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    add_group_background(ax, 0.03, 0.16, 0.28, 0.72, "输入与参数化", COLORS["soft_blue"])
    add_group_background(ax, 0.35, 0.16, 0.28, 0.72, "功率平衡与判别", COLORS["soft_orange"])
    add_group_background(ax, 0.67, 0.16, 0.29, 0.72, "指标与经济性", COLORS["soft_green"])

    p1 = add_box(ax, 0.07, 0.68, 0.20, 0.11, "Pw(t)=pw*(t)×40", "#FFFFFF", fontsize=9.8)
    p2 = add_box(ax, 0.07, 0.50, 0.20, 0.11, "Ppv(t)=ppv*(t)×64", "#FFFFFF", fontsize=9.8)
    p3 = add_box(ax, 0.07, 0.32, 0.20, 0.11, "Pconv(t)=pL*(t)×6", "#FFFFFF", fontsize=9.8)

    pre = add_box(ax, 0.39, 0.60, 0.20, 0.13, "PRE(t)=Pw(t)+Ppv(t)", "#FFFFFF", fontsize=9.4)
    ptotal = add_box(ax, 0.39, 0.42, 0.20, 0.13, "Pload(t)=Pconv(t)+PALK+PPEM+PNH3", "#FFFFFF", fontsize=8.8)
    delta = add_box(ax, 0.39, 0.22, 0.20, 0.10, "ΔP(t)=PRE(t)-Pload(t)", "#FFF9E6", fontsize=9.4)

    sell = add_box(ax, 0.72, 0.60, 0.18, 0.10, "ΔP>0 → Psell(t)", "#FFFFFF", fontsize=9.0)
    buy = add_box(ax, 0.72, 0.44, 0.18, 0.10, "ΔP<0 → Pbuy(t)", "#FFFFFF", fontsize=9.0)
    metrics = add_box(
        ax,
        0.69,
        0.20,
        0.24,
        0.15,
        "R1=(Wtotal-Wsell-Wbuy)/WRE\nR2=(WRE-Wsell)/Wtotal\nR3=Wsell/WRE\nCton=(Cbuy-Csell+CRE+COM)/QNH3",
        "#FFFFFF",
        fontsize=8.2,
    )

    for start in [p1, p2]:
        add_arrow(ax, (start[0] + 0.10, start[1]), (pre[0] - 0.10, pre[1]))
    add_arrow(ax, (p3[0] + 0.10, p3[1]), (ptotal[0] - 0.10, ptotal[1]))
    add_arrow(ax, (pre[0], pre[1] - 0.08), (delta[0], delta[1] + 0.05))
    add_arrow(ax, (ptotal[0], ptotal[1] - 0.08), (delta[0], delta[1] + 0.05))
    add_arrow(ax, (delta[0] + 0.10, delta[1] + 0.01), (sell[0] - 0.09, sell[1]))
    add_arrow(ax, (delta[0] + 0.10, delta[1] - 0.01), (buy[0] - 0.09, buy[1]))
    add_arrow(ax, (sell[0], sell[1] - 0.07), (metrics[0], metrics[1] + 0.07))
    add_arrow(ax, (buy[0], buy[1] - 0.07), (metrics[0], metrics[1] + 0.05))
    return fig


def build_figure_5_5(context: dict[str, object]) -> plt.Figure:
    """Typical-day power balance."""

    dispatch = context["problem1_dispatch"].copy()
    hours = dispatch["hour"].to_numpy()

    fig, ax = plt.subplots(figsize=(6.5, 4.0))
    ax.plot(hours, dispatch["P_wind_mw"], color=COLORS["wind"], label="风电", linewidth=1.6)
    ax.plot(hours, dispatch["P_pv_mw"], color=COLORS["pv"], label="光伏", linewidth=1.6)
    ax.plot(hours, dispatch["P_RE_mw"], color=COLORS["re"], label="新能源总出力", linewidth=2.0)
    ax.plot(hours, dispatch["P_total_mw"], color=COLORS["load"], label="园区总负荷", linewidth=2.0)
    ax.fill_between(
        hours,
        dispatch["P_RE_mw"],
        dispatch["P_total_mw"],
        where=dispatch["P_total_mw"] > dispatch["P_RE_mw"],
        color=COLORS["buy"],
        alpha=0.16,
        label="购电缺口",
    )
    ax.fill_between(
        hours,
        dispatch["P_total_mw"],
        dispatch["P_RE_mw"],
        where=dispatch["P_RE_mw"] > dispatch["P_total_mw"],
        color=COLORS["sell"],
        alpha=0.15,
        label="上网余量",
    )
    ax.annotate(
        "中午风光高峰",
        xy=(12, float(dispatch.loc[dispatch["hour"] == 12, "P_RE_mw"].iloc[0])),
        xytext=(8.3, 54.0),
        fontsize=8.2,
        color=COLORS["muted"],
        arrowprops={"arrowstyle": "->", "lw": 0.8, "color": COLORS["muted"]},
    )
    ax.annotate(
        "夜间购电",
        xy=(2, float(dispatch.loc[dispatch["hour"] == 2, "P_total_mw"].iloc[0])),
        xytext=(3.5, 33.5),
        fontsize=8.2,
        color=COLORS["muted"],
        arrowprops={"arrowstyle": "->", "lw": 0.8, "color": COLORS["muted"]},
    )
    ax.set_xlim(0, 23)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("时间 / h")
    ax.set_ylabel("功率 / MW")
    style_axes(ax, "y")
    ax.legend(ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.12))
    return fig


def build_figure_5_6(context: dict[str, object]) -> plt.Figure:
    """Green metrics versus thresholds."""

    metrics = context["problem1_metrics"].iloc[0]
    labels = ["R1\n自发自用比例", "R2\n总用电绿电比例", "R3\n新能源上网比例"]
    actual = np.array(
        [metrics["self_use_ratio"], metrics["green_power_ratio"], metrics["sell_ratio"]], dtype=float
    )
    thresholds = np.array(
        [
            metrics["self_use_ratio_threshold"],
            metrics["green_power_ratio_threshold"],
            metrics["sell_ratio_threshold"],
        ],
        dtype=float,
    )
    passes = [bool(metrics["self_use_ratio_pass"]), bool(metrics["green_power_ratio_pass"]), bool(metrics["sell_ratio_pass"])]
    colors = [COLORS["green_ok"] if ok else COLORS["bad"] for ok in passes]

    x = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(6.5, 4.0))
    ax.bar(x, thresholds * 100, width=0.58, color="white", edgecolor=COLORS["line_gray"], linewidth=1.0, label="阈值")
    ax.bar(x, actual * 100, width=0.40, color=colors, alpha=0.90, label="计算值")
    for idx, (a, t, ok) in enumerate(zip(actual, thresholds, passes, strict=True)):
        sign = "≥" if idx < 2 else "≤"
        ax.text(idx, a * 100 + 2.8, f"{a * 100:.2f}%", ha="center", va="bottom", fontsize=8.3)
        ax.text(idx, t * 100 - 3.0, f"{sign}{t * 100:.0f}%", ha="center", va="top", fontsize=7.8, color=COLORS["muted"])
        ax.text(
            idx,
            3,
            "达标" if ok else "未达标",
            ha="center",
            va="bottom",
            fontsize=8.0,
            color=COLORS["green_ok"] if ok else COLORS["bad"],
        )
    ax.set_ylim(0, max(actual.max(), thresholds.max()) * 125)
    ax.set_ylabel("比例 / %")
    ax.set_xticks(x, labels)
    style_axes(ax, "y")
    ax.legend(loc="upper right")
    return fig


def build_problem2_flowchart() -> plt.Figure:
    """Problem-two flowchart."""

    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    labels = [
        ("设定日产量序列\n72→63→54→45→36 吨", 0.05, 0.70, COLORS["soft_blue"]),
        ("扩容到 72 吨/日额定功率", 0.25, 0.70, COLORS["soft_orange"]),
        ("计算各小时边际成本 MC(t)", 0.45, 0.70, COLORS["soft_green"]),
        ("按 MC 从低到高排序", 0.65, 0.70, COLORS["soft_purple"]),
        ("选取前 Ton 个时段开机", 0.25, 0.42, COLORS["soft_gray"]),
        ("计算购电/售电与绿电指标", 0.50, 0.42, COLORS["soft_orange"]),
        ("遍历 24 场景并汇总全年结果", 0.35, 0.14, COLORS["soft_green"]),
    ]
    centers = [add_box(ax, x, y, 0.18, 0.10, text, fc, fontsize=8.5) for text, x, y, fc in labels]
    for first, second in zip(centers[:3], centers[1:4], strict=True):
        add_arrow(ax, (first[0] + 0.09, first[1]), (second[0] - 0.09, second[1]))
    add_arrow(ax, (centers[3][0], centers[3][1] - 0.07), (centers[4][0] + 0.02, centers[4][1] + 0.07))
    add_arrow(ax, (centers[4][0] + 0.10, centers[4][1]), (centers[5][0] - 0.10, centers[5][1]))
    add_arrow(ax, (centers[5][0] - 0.06, centers[5][1] - 0.07), (centers[6][0] + 0.06, centers[6][1] + 0.07))
    return fig


def build_figure_6_8(context: dict[str, object]) -> plt.Figure:
    """Problem-two gantt schedule."""

    summary = context["problem2_typical"].copy().sort_values("target_ammonia_tpd", ascending=False)
    colors = ["#7D8EA8", "#94A5BC", "#ACBCCF", "#C7D2DF", "#DCE4EC"]
    fig, ax = plt.subplots(figsize=(7.2, 4.0))

    y_positions = np.arange(len(summary))[::-1]
    for idx, (_, row) in enumerate(summary.iterrows()):
        y = y_positions[idx]
        target = int(row["target_ammonia_tpd"])
        hours = parse_hour_list(row["selected_hours"])
        segments = contiguous_segments(np.isin(np.arange(24), hours).astype(int))
        ax.broken_barh([(0, 24)], (y - 0.32, 0.64), facecolors=COLORS["soft_gray"], edgecolors="none")
        if segments:
            ax.broken_barh(
                [(start, end - start) for start, end in segments],
                (y - 0.32, 0.64),
                facecolors=colors[idx],
                edgecolors="white",
                linewidth=0.8,
            )
        ax.text(24.35, y, f"{int(row['on_hours'])} h", va="center", fontsize=8.2, color=COLORS["muted"])
        ax.text(-1.1, y, f"{target} 吨/日", va="center", ha="right", fontsize=8.7, color=COLORS["ink"])

    ax.set_xlim(0, 26)
    ax.set_ylim(-0.8, len(summary) - 0.2)
    ax.set_xticks(np.arange(0, 25, 3))
    ax.set_yticks([])
    ax.set_xlabel("时间 / h")
    ax.text(24.35, len(summary) - 0.25, "开机时长", fontsize=8.3, color=COLORS["muted"])
    style_axes(ax, "")
    ax.grid(axis="x", color=COLORS["grid"], linewidth=0.6)
    return fig


def build_figure_6_9(context: dict[str, object]) -> plt.Figure:
    """Problem-two cost versus production."""

    summary = context["problem2_typical"].copy().sort_values("target_ammonia_tpd")
    x = summary["target_ammonia_tpd"].to_numpy()
    y = summary["cost_per_ton_yuan_per_t"].to_numpy()

    fig, ax = plt.subplots(figsize=(6.5, 4.0))
    ax.plot(x, y, color=COLORS["re"], marker="o", markersize=4.5)
    ax.fill_between(x, y.min() - 120, y, color=COLORS["soft_orange"], alpha=0.6)
    min_idx = int(np.argmin(y))
    ax.scatter([x[min_idx]], [y[min_idx]], color=COLORS["green_ok"], s=40, zorder=5)
    ax.annotate(
        f"最低成本 {y[min_idx]:.2f} 元/t",
        xy=(x[min_idx], y[min_idx]),
        xytext=(x[min_idx] + 2.0, y[min_idx] + 420),
        fontsize=8.1,
        color=COLORS["muted"],
        arrowprops={"arrowstyle": "->", "lw": 0.8, "color": COLORS["muted"]},
    )
    for xi, yi in zip(x, y, strict=True):
        ax.text(xi, yi + 120, f"{yi:.0f}", ha="center", fontsize=7.8)
    ax.set_xlabel("日产量 / 吨")
    ax.set_ylabel("吨氨成本 / (元/t)")
    ax.set_xticks(x)
    style_axes(ax, "y")
    return fig


def build_figure_6_10(context: dict[str, object]) -> plt.Figure:
    """Problem-two annual cost boxplot."""

    data = [context["problem2_scenarios"][target]["cost_per_ton_yuan_per_t"].to_numpy() for target in TARGETS]
    fig, ax = plt.subplots(figsize=(6.7, 4.0))
    box = ax.boxplot(
        data,
        patch_artist=True,
        widths=0.55,
        showmeans=True,
        meanprops={"marker": "o", "markerfacecolor": COLORS["ink"], "markeredgecolor": "white", "markersize": 4},
        medianprops={"color": COLORS["ink"], "linewidth": 1.2},
    )
    fills = ["#DCE4EC", "#CAD7E5", "#F6E1C6", "#F2CFB0", "#EDBC92"]
    for patch, color in zip(box["boxes"], fills, strict=True):
        patch.set(facecolor=color, edgecolor="#A8B4C1", linewidth=0.9)
    for whisker in box["whiskers"]:
        whisker.set(color="#A8B4C1", linewidth=0.9)
    for cap in box["caps"]:
        cap.set(color="#A8B4C1", linewidth=0.9)
    ax.set_xticks(range(1, len(TARGETS) + 1), [str(target) for target in TARGETS])
    ax.set_xlabel("日产量 / 吨")
    ax.set_ylabel("吨氨成本 / (元/t)")
    style_axes(ax, "y")
    return fig


def build_figure_6_11(context: dict[str, object]) -> plt.Figure:
    """Problem-two annual sorted cost distribution."""

    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    palette = ["#334E68", "#4C78A8", "#6C8EBF", "#C46B22", "#D98E33"]
    for color, target in zip(palette, TARGETS, strict=True):
        frame = context["problem2_scenarios"][target].sort_values("cost_per_ton_yuan_per_t").reset_index(drop=True)
        x = np.arange(1, len(frame) + 1) * REPRESENTATIVE_DAYS
        y = frame["cost_per_ton_yuan_per_t"].to_numpy()
        ax.step(x, y, where="mid", color=color, linewidth=1.5, label=f"{target} 吨/日")
    ax.set_xlabel("累计代表天数 / 天")
    ax.set_ylabel("吨氨成本 / (元/t)")
    ax.set_xlim(REPRESENTATIVE_DAYS, REPRESENTATIVE_DAYS * 24)
    style_axes(ax, "y")
    ax.legend(ncol=2, loc="upper left")
    return fig


def build_problem3_flowchart() -> plt.Figure:
    """Problem-three flowchart."""

    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    labels = [
        ("设定日产量目标", 0.08, 0.74, COLORS["soft_blue"]),
        ("连续负荷率 α(t)\n∈[0.1, 1.0]", 0.30, 0.74, COLORS["soft_orange"]),
        ("构建线性/MILP 模型", 0.52, 0.74, COLORS["soft_green"]),
        ("功率平衡与产量约束", 0.74, 0.74, COLORS["soft_purple"]),
        ("SciPy / MILP 求解", 0.22, 0.42, COLORS["soft_gray"]),
        ("逐场景统计 R1/R2/R3", 0.46, 0.42, COLORS["soft_orange"]),
        ("与问题二比较", 0.70, 0.42, COLORS["soft_green"]),
        ("输出全年成本与合规性分布", 0.39, 0.12, "#FFFFFF"),
    ]
    centers = [add_box(ax, x, y, 0.18, 0.10, text, fc, fontsize=8.5) for text, x, y, fc in labels]
    for first, second in zip(centers[:3], centers[1:4], strict=True):
        add_arrow(ax, (first[0] + 0.09, first[1]), (second[0] - 0.09, second[1]))
    add_arrow(ax, (centers[3][0], centers[3][1] - 0.07), (centers[4][0], centers[4][1] + 0.07))
    add_arrow(ax, (centers[4][0] + 0.10, centers[4][1]), (centers[5][0] - 0.10, centers[5][1]))
    add_arrow(ax, (centers[5][0] + 0.10, centers[5][1]), (centers[6][0] - 0.10, centers[6][1]))
    add_arrow(ax, (centers[5][0], centers[5][1] - 0.07), (centers[7][0], centers[7][1] + 0.07))
    add_arrow(ax, (centers[6][0], centers[6][1] - 0.07), (centers[7][0] + 0.08, centers[7][1] + 0.07))
    return fig


def build_figure_7_13(context: dict[str, object]) -> plt.Figure:
    """Problem-three representative continuous dispatch."""

    dispatch = context["problem3_dispatch"][63].copy()
    dispatch = dispatch.loc[dispatch["scenario_id"] == "typical"].reset_index(drop=True)
    hours = dispatch["hour"].to_numpy()
    alpha = dispatch["r"].to_numpy() * 100.0
    net = dispatch["P_sell_mw"].to_numpy() - dispatch["P_buy_mw"].to_numpy()

    fig, ax = plt.subplots(figsize=(6.7, 4.2))
    ax.plot(hours, dispatch["P_RE_mw"], color=COLORS["re"], label="新能源总出力", linewidth=1.9)
    ax.plot(hours, dispatch["P_total_mw"], color=COLORS["load"], label="园区总负荷", linewidth=1.8)
    ax.bar(hours, net, color=np.where(net >= 0, COLORS["sell"], COLORS["buy"]), alpha=0.26, width=0.8, label="净交换功率")
    ax.set_xlim(-0.5, 23.5)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("时间 / h")
    ax.set_ylabel("功率 / MW")
    style_axes(ax, "y")

    ax2 = ax.twinx()
    ax2.plot(hours, alpha, color=COLORS["storage"], linewidth=1.7, linestyle="--", marker="o", markersize=2.8, label="负荷率 α(t)")
    ax2.set_ylabel("负荷率 / %")
    ax2.set_ylim(0, 110)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_linewidth(0.8)
    ax2.tick_params(length=3.0, width=0.8, colors=COLORS["ink"])

    handles1, labels1 = ax.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(handles1 + handles2, labels1 + labels2, loc="upper center", bbox_to_anchor=(0.5, 1.14), ncol=2)
    ax.text(0.02, 0.96, "代表场景：典型风光日，日产量 63 吨", transform=ax.transAxes, va="top", fontsize=8.3, color=COLORS["muted"])
    return fig


def build_figure_7_14(context: dict[str, object]) -> plt.Figure:
    """Problem-three cost reduction versus problem two."""

    p2 = context["problem2_annual"].set_index("target_ammonia_tpd")
    p3 = context["problem3_annual"].set_index("target_ammonia_tpd")

    labels = [f"{target} 吨/日" for target in TARGETS]
    cost2 = np.array([p2.loc[target, "annual_cost_per_ton_yuan_per_t"] for target in TARGETS], dtype=float)
    cost3 = np.array([p3.loc[target, "annual_cost_per_ton_yuan_per_t"] for target in TARGETS], dtype=float)
    amount = cost2 - cost3
    ratio = amount / cost2 * 100

    fig, ax = plt.subplots(figsize=(6.6, 4.0))
    y = np.arange(len(TARGETS))
    ax.barh(y, ratio, color=[COLORS["green_ok"] if value > 0 else COLORS["line_gray"] for value in ratio], alpha=0.88)
    for yi, r, a in zip(y, ratio, amount, strict=True):
        ax.text(r + 0.35, yi, f"{r:.1f}%（-{a:.0f} 元/t）", va="center", fontsize=8.0, color=COLORS["ink"])
    ax.set_yticks(y, labels)
    ax.set_xlabel("成本降低比例 / %")
    style_axes(ax, "x")
    return fig


def build_figure_7_15(context: dict[str, object]) -> plt.Figure:
    """Compliance comparison between discrete and continuous dispatch."""

    fig, axes = plt.subplots(2, 1, figsize=(6.8, 5.2), sharex=True)
    datasets = [
        ("离散调节（问题二）", context["problem2_annual"], axes[0]),
        ("连续调节（问题三）", context["problem3_annual"], axes[1]),
    ]
    categories = [
        ("all_satisfied_scenarios", "全部满足", COLORS["green_ok"]),
        ("partial_satisfied_scenarios", "部分满足", COLORS["partial"]),
        ("none_satisfied_scenarios", "全部不满足", COLORS["bad"]),
    ]

    for title, frame, ax in datasets:
        x = np.arange(len(TARGETS))
        bottom = np.zeros(len(TARGETS))
        ordered = frame.set_index("target_ammonia_tpd").loc[TARGETS].reset_index()
        for column, label, color in categories:
            values = ordered[column].to_numpy(dtype=float)
            ax.bar(x, values, bottom=bottom, color=color, width=0.62, label=label)
            for xi, base, value in zip(x, bottom, values, strict=True):
                if value > 0:
                    ax.text(xi, base + value / 2, f"{int(value)}", ha="center", va="center", fontsize=7.8, color="white")
            bottom += values
        ax.set_ylabel("场景数")
        ax.set_ylim(0, 24.8)
        ax.text(0.02, 0.92, title, transform=ax.transAxes, fontsize=8.7, color=COLORS["ink"], va="top")
        style_axes(ax, "y")
    axes[1].set_xticks(np.arange(len(TARGETS)), [str(target) for target in TARGETS])
    axes[1].set_xlabel("日产量 / 吨")
    axes[0].legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.24))
    return fig


def build_problem4_flowchart() -> plt.Figure:
    """Problem-four flowchart."""

    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    s1 = add_box(ax, 0.08, 0.76, 0.18, 0.10, "离网模式设定\nPbuy=Psell=0", COLORS["soft_blue"], fontsize=8.5)
    s2 = add_box(ax, 0.32, 0.76, 0.18, 0.10, "构造 24 个风光场景", COLORS["soft_orange"], fontsize=8.5)
    s3 = add_box(ax, 0.56, 0.76, 0.18, 0.10, "无储能最大产量求解", COLORS["soft_green"], fontsize=8.5)
    s4 = add_diamond(ax, (0.83, 0.81), 0.18, 0.12, "弃电是否显著？", COLORS["soft_gray"], fontsize=8.3)
    s5 = add_box(ax, 0.14, 0.44, 0.20, 0.10, "统计产量、弃电、缺电与成本", "#FFFFFF", fontsize=8.5)
    s6 = add_box(ax, 0.42, 0.44, 0.20, 0.10, "识别最大弃电场景", COLORS["soft_orange"], fontsize=8.5)
    s7 = add_box(ax, 0.70, 0.44, 0.20, 0.10, "储能容量搜索\nSOC 约束调度", COLORS["soft_purple"], fontsize=8.5)
    s8 = add_box(ax, 0.36, 0.14, 0.28, 0.10, "比较离网无储能 / 经济最优储能 / 联网参考", COLORS["soft_green"], fontsize=8.5)

    for first, second in [(s1, s2), (s2, s3)]:
        add_arrow(ax, (first[0] + 0.09, first[1]), (second[0] - 0.09, second[1]))
    add_arrow(ax, (s3[0] + 0.09, s3[1]), (s4[0] - 0.10, s4[1]))
    add_arrow(ax, (s4[0] - 0.02, s4[1] - 0.08), (s7[0], s7[1] + 0.07))
    add_arrow(ax, (s4[0] - 0.10, s4[1] - 0.02), (s5[0] + 0.08, s5[1] + 0.07), connectionstyle="arc3,rad=0.12")
    add_arrow(ax, (s5[0] + 0.10, s5[1]), (s6[0] - 0.10, s6[1]))
    add_arrow(ax, (s6[0] + 0.10, s6[1]), (s7[0] - 0.10, s7[1]))
    add_arrow(ax, (s6[0], s6[1] - 0.07), (s8[0], s8[1] + 0.07))
    add_arrow(ax, (s7[0], s7[1] - 0.07), (s8[0] + 0.08, s8[1] + 0.07))
    ax.text(0.78, 0.66, "是", fontsize=8.0, color=COLORS["muted"])
    ax.text(0.55, 0.64, "否", fontsize=8.0, color=COLORS["muted"])
    return fig


def build_figure_8_17(context: dict[str, object]) -> plt.Figure:
    """Off-grid production comparison across 24 scenarios."""

    without_storage = scenario_sort(context["problem4_without_storage"])
    with_storage = scenario_sort(context["problem4_with_storage_economic"])

    labels = [f"S{i + 1}" for i in range(len(without_storage))]
    x = np.arange(len(labels))
    width = 0.38

    fig, ax = plt.subplots(figsize=(8.0, 4.2))
    ax.bar(x - width / 2, without_storage["daily_ammonia_t"], width=width, color="#C9D4E2", label="无储能")
    ax.bar(x + width / 2, with_storage["daily_ammonia_t"], width=width, color="#D39A4B", label="经济最优储能")
    ax.axhline(72, color=COLORS["line_gray"], linestyle="--", linewidth=0.9)
    ax.text(len(labels) - 0.6, 72.8, "72 吨/日上限", ha="right", fontsize=8.0, color=COLORS["muted"])

    diff = with_storage["daily_ammonia_t"].to_numpy() - without_storage["daily_ammonia_t"].to_numpy()
    best_idx = int(np.argmax(with_storage["daily_ammonia_t"].to_numpy()))
    improve_idx = int(np.argmax(diff))
    ax.annotate(
        f"最高产量 {with_storage.iloc[best_idx]['daily_ammonia_t']:.1f} 吨",
        xy=(best_idx + width / 2, with_storage.iloc[best_idx]["daily_ammonia_t"]),
        xytext=(best_idx - 2.0, with_storage.iloc[best_idx]["daily_ammonia_t"] + 8.5),
        fontsize=8.0,
        color=COLORS["muted"],
        arrowprops={"arrowstyle": "->", "lw": 0.8, "color": COLORS["muted"]},
    )
    ax.annotate(
        f"提升最大场景 +{diff[improve_idx]:.1f} 吨",
        xy=(improve_idx + width / 2, with_storage.iloc[improve_idx]["daily_ammonia_t"]),
        xytext=(improve_idx + 1.0, with_storage.iloc[improve_idx]["daily_ammonia_t"] + 10.0),
        fontsize=8.0,
        color=COLORS["muted"],
        arrowprops={"arrowstyle": "->", "lw": 0.8, "color": COLORS["muted"]},
    )

    ax.set_xlabel("场景编号")
    ax.set_ylabel("日产氨量 / 吨")
    ax.set_xticks(x[::2], labels[::2])
    style_axes(ax, "y")
    ax.legend(loc="upper right")
    return fig


def build_figure_8_18(context: dict[str, object]) -> plt.Figure:
    """Storage SOC and charge/discharge power for the max-curtailment case."""

    dispatch = context["problem4_max_dispatch_economic"].copy()
    battery_capacity = float(dispatch["SOC_mwh"].max() / 0.9) if dispatch["SOC_mwh"].max() > 0 else 10.0
    hours = dispatch["hour"].to_numpy()
    soc_pct = dispatch["SOC_mwh"].to_numpy() / battery_capacity * 100.0
    p_charge = dispatch["P_charge_mw"].to_numpy()
    p_discharge = dispatch["P_discharge_mw"].to_numpy()

    fig, ax = plt.subplots(figsize=(6.8, 4.1))
    ax.fill_between(hours, soc_pct, color=COLORS["storage"], alpha=0.18)
    ax.plot(hours, soc_pct, color=COLORS["storage"], linewidth=1.8, label="SOC")
    ax.axhline(10, color=COLORS["line_gray"], linestyle="--", linewidth=0.8)
    ax.axhline(90, color=COLORS["line_gray"], linestyle="--", linewidth=0.8)
    ax.set_ylabel("SOC / %")
    ax.set_xlabel("时间 / h")
    ax.set_xlim(-0.5, 23.5)
    ax.set_xticks(range(0, 24, 2))
    ax.set_ylim(0, 100)
    style_axes(ax, "y")

    ax2 = ax.twinx()
    ax2.bar(hours, p_charge, width=0.75, color=COLORS["charge"], alpha=0.55, label="充电功率")
    ax2.bar(hours, -p_discharge, width=0.75, color=COLORS["discharge"], alpha=0.55, label="放电功率")
    ymax = max(np.max(p_charge), np.max(p_discharge), 1.0) * 1.35
    ax2.set_ylim(-ymax, ymax)
    ax2.set_ylabel("充放电功率 / MW")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_linewidth(0.8)
    ax2.tick_params(length=3.0, width=0.8)

    handles1, labels1 = ax.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(handles1 + handles2, labels1 + labels2, loc="upper center", bbox_to_anchor=(0.5, 1.13), ncol=3)
    return fig


def build_figure_8_19(context: dict[str, object]) -> plt.Figure:
    """Storage capacity sweep: production and cost."""

    sweep = context["problem4_capacity_sweep"].copy().sort_values("battery_capacity_mwh")
    fig, ax = plt.subplots(figsize=(6.8, 4.2))
    ax.plot(
        sweep["battery_capacity_mwh"],
        sweep["avg_daily_ammonia_t"],
        color=COLORS["storage"],
        marker="o",
        markersize=3.3,
        linewidth=1.7,
        label="日产氨量",
    )
    ax.set_xlabel("储能容量 / MWh")
    ax.set_ylabel("日产氨量 / 吨")
    style_axes(ax, "y")

    ax2 = ax.twinx()
    ax2.plot(
        sweep["battery_capacity_mwh"],
        sweep["cost_per_ton_yuan_per_t"],
        color=COLORS["buy"],
        marker="s",
        markersize=3.0,
        linewidth=1.6,
        label="吨氨成本",
    )
    ax2.set_ylabel("吨氨成本 / (元/t)")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_linewidth(0.8)
    ax2.tick_params(length=3.0, width=0.8)

    econ = sweep.loc[sweep["is_economic_optimum_positive"]].iloc[0]
    tech = sweep.loc[sweep["is_technical_optimum"]].iloc[0]
    ax.scatter([econ["battery_capacity_mwh"]], [econ["avg_daily_ammonia_t"]], color=COLORS["green_ok"], s=45, zorder=6)
    ax2.scatter([econ["battery_capacity_mwh"]], [econ["cost_per_ton_yuan_per_t"]], color=COLORS["green_ok"], s=30, zorder=6)
    ax.scatter([tech["battery_capacity_mwh"]], [tech["avg_daily_ammonia_t"]], color=COLORS["re"], s=42, zorder=6)
    ax.annotate(
        f"经济最优 {int(econ['battery_capacity_mwh'])} MWh",
        xy=(econ["battery_capacity_mwh"], econ["avg_daily_ammonia_t"]),
        xytext=(econ["battery_capacity_mwh"] + 18, econ["avg_daily_ammonia_t"] + 1.0),
        fontsize=8.0,
        color=COLORS["muted"],
        arrowprops={"arrowstyle": "->", "lw": 0.8, "color": COLORS["muted"]},
    )
    ax.annotate(
        f"技术最优 {int(tech['battery_capacity_mwh'])} MWh",
        xy=(tech["battery_capacity_mwh"], tech["avg_daily_ammonia_t"]),
        xytext=(tech["battery_capacity_mwh"] - 52, tech["avg_daily_ammonia_t"] - 2.1),
        fontsize=8.0,
        color=COLORS["muted"],
        arrowprops={"arrowstyle": "->", "lw": 0.8, "color": COLORS["muted"]},
    )

    handles1, labels1 = ax.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(handles1 + handles2, labels1 + labels2, loc="upper center", bbox_to_anchor=(0.5, 1.12), ncol=2)
    return fig


def build_figure_8_20(context: dict[str, object]) -> plt.Figure:
    """Radar chart for grid/off-grid mode comparison."""

    mode_summary = context["problem4_mode_summary"]
    offgrid_no = mode_summary_by_capacity(mode_summary, 0.0)
    offgrid_with = mode_summary_by_capacity(mode_summary, 10.0)
    grid_ref = grid_reference_summary(context["problem4_grid_reference_economic"])

    mode_rows = {
        "联网运行": {
            "cost_per_ton_yuan_per_t": grid_ref["cost_per_ton_yuan_per_t"],
            "annual_ammonia_t": grid_ref["annual_ammonia_t"],
            "annual_capacity_utilization_ratio": grid_ref["annual_capacity_utilization_ratio"],
            "green_score": grid_ref["weighted_green_power_ratio"],
            "load_served_ratio": grid_ref["load_served_ratio"],
            "investment_capacity_mwh": grid_ref["investment_capacity_mwh"],
        },
        "离网无储能": {
            "cost_per_ton_yuan_per_t": float(offgrid_no["cost_per_ton_yuan_per_t"]),
            "annual_ammonia_t": float(offgrid_no["annual_ammonia_t"]),
            "annual_capacity_utilization_ratio": float(offgrid_no["annual_capacity_utilization_ratio"]),
            "green_score": float(offgrid_no["annual_re_utilization_ratio"]),
            "load_served_ratio": float(offgrid_no["annual_load_served_ratio"]),
            "investment_capacity_mwh": float(offgrid_no["battery_capacity_mwh"]),
        },
        "离网有储能": {
            "cost_per_ton_yuan_per_t": float(offgrid_with["cost_per_ton_yuan_per_t"]),
            "annual_ammonia_t": float(offgrid_with["annual_ammonia_t"]),
            "annual_capacity_utilization_ratio": float(offgrid_with["annual_capacity_utilization_ratio"]),
            "green_score": float(offgrid_with["annual_re_utilization_ratio"]),
            "load_served_ratio": float(offgrid_with["annual_load_served_ratio"]),
            "investment_capacity_mwh": float(offgrid_with["battery_capacity_mwh"]),
        },
    }

    dimensions = [
        ("成本经济性", "cost_per_ton_yuan_per_t", "min"),
        ("年产量", "annual_ammonia_t", "max"),
        ("产能利用率", "annual_capacity_utilization_ratio", "max"),
        ("绿电消纳能力", "green_score", "max"),
        ("运行稳定性", "load_served_ratio", "max"),
        ("投资需求", "investment_capacity_mwh", "min"),
    ]
    labels = [item[0] for item in dimensions]

    values_matrix: dict[str, list[float]] = {}
    for name, row in mode_rows.items():
        scores = []
        for _, key, preference in dimensions:
            raw = np.array([mode_rows[mode][key] for mode in mode_rows], dtype=float)
            lo, hi = raw.min(), raw.max()
            if math.isclose(lo, hi):
                score = 1.0
            elif preference == "max":
                score = (row[key] - lo) / (hi - lo)
            else:
                score = (hi - row[key]) / (hi - lo)
            scores.append(score)
        values_matrix[name] = scores

    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    angles += angles[:1]

    fig = plt.figure(figsize=(5.8, 5.8))
    ax = fig.add_subplot(111, polar=True)
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    ax.set_xticks(angles[:-1], labels)
    ax.set_ylim(0, 1.0)
    ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_yticklabels(["0.2", "0.4", "0.6", "0.8", "1.0"], fontsize=7.8)
    ax.grid(color=COLORS["grid"], linewidth=0.7)
    ax.spines["polar"].set_color(COLORS["grid"])

    fills = {
        "联网运行": ("#4C78A8", 0.18),
        "离网无储能": ("#AEBFD3", 0.22),
        "离网有储能": ("#D39A4B", 0.18),
    }
    for name, scores in values_matrix.items():
        values = scores + scores[:1]
        color, alpha = fills[name]
        ax.plot(angles, values, color=color, linewidth=1.6, label=name)
        ax.fill(angles, values, color=color, alpha=alpha)
    ax.legend(loc="upper right", bbox_to_anchor=(1.23, 1.14))
    return fig


def build_figure_8_16() -> plt.Figure:
    """Alias to keep naming symmetric."""

    return build_problem4_flowchart()


def build_figure_6_7() -> plt.Figure:
    """Alias to keep naming symmetric."""

    return build_problem2_flowchart()


def build_figure_7_12() -> plt.Figure:
    """Alias to keep naming symmetric."""

    return build_problem3_flowchart()


def build_figure_5_3() -> plt.Figure:
    """Alias to keep naming symmetric."""

    return build_problem1_flowchart()


def build_figure_8_17_alias(context: dict[str, object]) -> plt.Figure:
    """Compatibility alias."""

    return build_figure_8_17(context)


def export_all_figures(context: dict[str, object]) -> dict[str, dict[str, str]]:
    """Generate and save all final paper figures."""

    builders = {
        "fig1_1_technical_route": lambda: build_figure_1_1(),
        "fig2_2_energy_flow_topology": lambda: build_figure_2_2(),
        "fig5_3_problem1_flowchart": lambda: build_figure_5_3(),
        "fig5_4_power_balance_framework": lambda: build_figure_5_4(),
        "fig5_5_problem1_power_balance": lambda: build_figure_5_5(context),
        "fig5_6_green_metrics_threshold": lambda: build_figure_5_6(context),
        "fig6_7_problem2_flowchart": lambda: build_figure_6_7(),
        "fig6_8_problem2_schedule_gantt": lambda: build_figure_6_8(context),
        "fig6_9_problem2_cost_vs_production": lambda: build_figure_6_9(context),
        "fig6_10_problem2_cost_boxplot": lambda: build_figure_6_10(context),
        "fig6_11_problem2_annual_cost_distribution": lambda: build_figure_6_11(context),
        "fig7_12_problem3_flowchart": lambda: build_figure_7_12(),
        "fig7_13_problem3_continuous_dispatch": lambda: build_figure_7_13(context),
        "fig7_14_problem3_cost_reduction": lambda: build_figure_7_14(context),
        "fig7_15_problem3_compliance_comparison": lambda: build_figure_7_15(context),
        "fig8_16_problem4_flowchart": lambda: build_figure_8_16(),
        "fig8_17_problem4_offgrid_production": lambda: build_figure_8_17_alias(context),
        "fig8_18_problem4_storage_soc": lambda: build_figure_8_18(context),
        "fig8_19_problem4_storage_capacity_cost": lambda: build_figure_8_19(context),
        "fig8_20_grid_vs_offgrid_radar": lambda: build_figure_8_20(context),
    }

    saved: dict[str, dict[str, str]] = {}
    for spec in FIGURE_SPECS:
        paths = save_paper_figure(builders[spec.stem](), spec.stem)
        saved[spec.stem] = {"png": str(paths["png"]), "svg": str(paths["svg"])}
    return saved


def main() -> int:
    """Run the final figure generation stage."""

    ensure_report_directories()
    backup_existing_figures()
    configure_paper_style()
    clean_figure_directories()
    context = load_pipeline_context()
    saved = export_all_figures(context)

    payload = {
        "figure_count": len(saved),
        "output_png_dir": str(PNG_DIR),
        "output_svg_dir": str(SVG_DIR),
        "figures": saved,
    }
    save_json(payload, PROJECT_ROOT / "reports" / "checks" / "figure_generation_summary.json")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

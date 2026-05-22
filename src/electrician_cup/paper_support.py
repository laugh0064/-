"""Shared helpers for final paper figures, tables, and validation outputs."""

from __future__ import annotations

import json
import shutil
import warnings
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from electrician_cup.constants import BASE_PARAMETERS, PROCESSED_DIR, REPORTS_DIR, RESULTS_DIR


PNG_DIR = REPORTS_DIR / "figures"
SVG_DIR = REPORTS_DIR / "figures_svg"
TABLE_DIR = REPORTS_DIR / "tables"
PAPER_DIR = REPORTS_DIR / "paper"
CHECK_DIR = REPORTS_DIR / "checks"
FIGURE_BACKUP_DIR = REPORTS_DIR / "figures_old"

REPRESENTATIVE_DAYS = int(BASE_PARAMETERS["representative_days_per_scene"])
REPRESENTATIVE_YEAR_DAYS = int(BASE_PARAMETERS["representative_year_days"])


@dataclass(frozen=True)
class FigureSpec:
    """Metadata for one final paper figure."""

    stem: str
    paper_no: str
    title: str
    chart_type: str


@dataclass(frozen=True)
class TableSpec:
    """Metadata for one final paper table."""

    stem: str
    paper_no: str
    title: str


FIGURE_SPECS = [
    FigureSpec("fig1_1_technical_route", "图 1-1", "整体技术路线图", "分层流程图"),
    FigureSpec("fig2_2_energy_flow_topology", "图 2-2", "绿电直连型电氢氨园区能量流拓扑结构", "能量流拓扑图"),
    FigureSpec("fig5_3_problem1_flowchart", "图 5-3", "问题一求解流程图", "流程图"),
    FigureSpec("fig5_4_power_balance_framework", "图 5-4", "功率平衡数学模型框架", "模型框架图"),
    FigureSpec("fig5_5_problem1_power_balance", "图 5-5", "典型日功率平衡曲线", "时间序列功率平衡图"),
    FigureSpec("fig5_6_green_metrics_threshold", "图 5-6", "绿电直连指标与阈值对比", "分组柱状图"),
    FigureSpec("fig6_7_problem2_flowchart", "图 6-7", "问题二求解流程图", "流程图"),
    FigureSpec("fig6_8_problem2_schedule_gantt", "图 6-8", "各产量下最优开机时段安排", "甘特图"),
    FigureSpec("fig6_9_problem2_cost_vs_production", "图 6-9", "不同日产量下吨氨成本变化趋势", "折线图"),
    FigureSpec("fig6_10_problem2_cost_boxplot", "图 6-10", "24 种风光场景下各产量吨氨成本分布", "箱线图"),
    FigureSpec("fig6_11_problem2_annual_cost_distribution", "图 6-11", "全年吨氨成本分布曲线", "排序分布图"),
    FigureSpec("fig7_12_problem3_flowchart", "图 7-12", "问题三求解流程图", "流程图"),
    FigureSpec("fig7_13_problem3_continuous_dispatch", "图 7-13", "典型场景连续调度功率曲线与负荷率", "双轴时间序列图"),
    FigureSpec("fig7_14_problem3_cost_reduction", "图 7-14", "连续调节相对离散调节的成本降低比例", "横向条形图"),
    FigureSpec("fig7_15_problem3_compliance_comparison", "图 7-15", "离散调节与连续调节绿电指标合格情况对比", "分面堆叠柱图"),
    FigureSpec("fig8_16_problem4_flowchart", "图 8-16", "问题四求解流程图", "流程图"),
    FigureSpec("fig8_17_problem4_offgrid_production", "图 8-17", "离网运行各场景产量对比", "并列柱状图"),
    FigureSpec("fig8_18_problem4_storage_soc", "图 8-18", "最大弃电场景储能 SOC 变化与充放电功率", "双轴图"),
    FigureSpec("fig8_19_problem4_storage_capacity_cost", "图 8-19", "储能容量与产量及吨氨成本的关系", "双轴曲线图"),
    FigureSpec("fig8_20_grid_vs_offgrid_radar", "图 8-20", "离网与联网运行模式多维度经济性对比", "雷达图"),
]

TABLE_SPECS = [
    TableSpec("table4_1_symbols", "表 4-1", "主要符号说明"),
    TableSpec("table5_2_problem1_indicators", "表 5-2", "问题一典型日运行指标计算结果"),
    TableSpec("table6_3_problem2_typical_day", "表 6-3", "问题二各产量下最优生产方案汇总（典型日）"),
    TableSpec("table6_4_problem2_annual", "表 6-4", "问题二 24 场景全年分析结果"),
    TableSpec("table7_5_problem3_annual", "表 7-5", "问题三各产量 24 场景调度结果汇总"),
    TableSpec("table7_6_problem2_vs_problem3", "表 7-6", "问题二与问题三全年吨氨成本对比"),
    TableSpec("table8_7_grid_offgrid_comparison", "表 8-7", "离网与联网运行模式经济性对比"),
]


def ensure_report_directories() -> dict[str, Path]:
    """Create report directories used by the paper-support pipeline."""

    for path in [PNG_DIR, SVG_DIR, TABLE_DIR, PAPER_DIR, CHECK_DIR, FIGURE_BACKUP_DIR]:
        path.mkdir(parents=True, exist_ok=True)
    return {
        "png": PNG_DIR,
        "svg": SVG_DIR,
        "tables": TABLE_DIR,
        "paper": PAPER_DIR,
        "checks": CHECK_DIR,
        "backup": FIGURE_BACKUP_DIR,
    }


def backup_existing_figures() -> Path:
    """Back up legacy figure outputs once before generating the paper figures."""

    ensure_report_directories()
    backup_dir = FIGURE_BACKUP_DIR / "legacy_before_paper_assets"
    if backup_dir.exists():
        return backup_dir
    backup_dir.mkdir(parents=True, exist_ok=True)
    if PNG_DIR.exists():
        for file_path in PNG_DIR.glob("*"):
            if file_path.is_file():
                shutil.copy2(file_path, backup_dir / file_path.name)
    if SVG_DIR.exists():
        for file_path in SVG_DIR.glob("*"):
            if file_path.is_file():
                shutil.copy2(file_path, backup_dir / file_path.name)
    return backup_dir


def detect_chinese_font() -> str:
    """Return the first available Chinese-capable font name."""

    candidates = [
        "Microsoft YaHei",
        "SimHei",
        "Noto Sans CJK SC",
        "Source Han Sans SC",
        "WenQuanYi Micro Hei",
        "PingFang SC",
        "Heiti SC",
        "DejaVu Sans",
    ]
    available = {font.name for font in fm.fontManager.ttflist}
    for candidate in candidates:
        if candidate in available:
            return candidate
    warnings.warn("未检测到可用中文字体，将退回 matplotlib 默认字体，图中文字可能显示异常。")
    return "DejaVu Sans"


def configure_paper_style() -> str:
    """Apply a restrained publication-style matplotlib theme."""

    font_name = detect_chinese_font()
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = [font_name, "Arial", "Helvetica", "DejaVu Sans"]
    plt.rcParams["font.size"] = 9
    plt.rcParams["axes.labelsize"] = 10
    plt.rcParams["axes.titlesize"] = 10
    plt.rcParams["xtick.labelsize"] = 8.8
    plt.rcParams["ytick.labelsize"] = 8.8
    plt.rcParams["legend.fontsize"] = 8.2
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["svg.fonttype"] = "none"
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["axes.linewidth"] = 0.8
    plt.rcParams["axes.spines.top"] = False
    plt.rcParams["axes.spines.right"] = False
    plt.rcParams["grid.linewidth"] = 0.5
    plt.rcParams["grid.alpha"] = 0.18
    plt.rcParams["legend.frameon"] = False
    plt.rcParams["figure.facecolor"] = "white"
    plt.rcParams["axes.facecolor"] = "white"
    plt.rcParams["savefig.facecolor"] = "white"
    plt.rcParams["savefig.edgecolor"] = "white"
    plt.rcParams["patch.linewidth"] = 0.8
    return font_name


def save_paper_figure(fig: plt.Figure, stem: str) -> dict[str, Path]:
    """Save one figure to final PNG and SVG output directories."""

    ensure_report_directories()
    png_path = PNG_DIR / f"{stem}.png"
    svg_path = SVG_DIR / f"{stem}.svg"
    fig.savefig(png_path, dpi=300, bbox_inches="tight")
    fig.savefig(svg_path, bbox_inches="tight")
    plt.close(fig)
    return {"png": png_path, "svg": svg_path}


def load_csv(path: Path) -> pd.DataFrame:
    """Load a CSV file with a clear missing-file error."""

    if not path.exists():
        raise FileNotFoundError(f"缺少结果文件: {path}")
    return pd.read_csv(path)


def load_pipeline_context() -> dict[str, Any]:
    """Load processed datasets and model outputs used by the paper asset scripts."""

    context: dict[str, Any] = {}
    context["load_profile"] = load_csv(PROCESSED_DIR / "attachment1_load_profile.csv")
    context["typical_re_profile"] = load_csv(PROCESSED_DIR / "attachment2_typical_re_profile.csv")
    context["wind_scenarios"] = load_csv(PROCESSED_DIR / "attachment3_wind_scenarios.csv")
    context["pv_scenarios"] = load_csv(PROCESSED_DIR / "attachment4_pv_scenarios.csv")
    context["buy_price_hourly"] = load_csv(PROCESSED_DIR / "attachment7_buy_price_hourly.csv")
    context["sell_price_table"] = load_csv(PROCESSED_DIR / "attachment8_sell_price_table.csv")

    context["problem1_dispatch"] = load_csv(RESULTS_DIR / "problem1" / "hourly_dispatch.csv")
    context["problem1_daily"] = load_csv(RESULTS_DIR / "problem1" / "daily_summary.csv")
    context["problem1_metrics"] = load_csv(RESULTS_DIR / "problem1" / "green_metrics.csv")

    context["problem2_typical"] = load_csv(RESULTS_DIR / "problem2" / "typical_summary.csv")
    context["problem2_annual"] = load_csv(RESULTS_DIR / "problem2" / "summary.csv")
    context["problem2_dispatch"] = {
        target: load_csv(RESULTS_DIR / "problem2" / f"dispatch_{target}.csv")
        for target in [72, 63, 54, 45, 36]
    }
    context["problem2_scenarios"] = {
        target: load_csv(RESULTS_DIR / "problem2" / f"scenario_summary_{target}.csv")
        for target in [72, 63, 54, 45, 36]
    }

    context["problem3_typical"] = load_csv(RESULTS_DIR / "problem3" / "representative_summary.csv")
    context["problem3_annual"] = load_csv(RESULTS_DIR / "problem3" / "summary.csv")
    context["problem3_dispatch"] = {
        target: load_csv(RESULTS_DIR / "problem3" / f"dispatch_{target}.csv")
        for target in [72, 63, 54, 45, 36]
    }
    context["problem3_scenarios"] = {
        target: load_csv(RESULTS_DIR / "problem3" / f"scenario_summary_{target}.csv")
        for target in [72, 63, 54, 45, 36]
    }

    context["problem4_without_storage"] = load_csv(RESULTS_DIR / "problem4" / "offgrid_without_storage.csv")
    context["problem4_with_storage_technical"] = load_csv(
        RESULTS_DIR / "problem4" / "offgrid_with_storage_technical.csv"
    )
    context["problem4_with_storage_economic"] = load_csv(
        RESULTS_DIR / "problem4" / "offgrid_with_storage_economic.csv"
    )
    context["problem4_capacity_sweep"] = load_csv(RESULTS_DIR / "problem4" / "storage_capacity_sweep.csv")
    context["problem4_storage_sizing"] = load_csv(RESULTS_DIR / "problem4" / "storage_sizing.csv")
    context["problem4_mode_summary"] = load_csv(RESULTS_DIR / "problem4" / "annual_mode_summary.csv")
    context["problem4_grid_reference_economic"] = load_csv(
        RESULTS_DIR / "problem4" / "offgrid_grid_reference_economic.csv"
    )
    context["problem4_max_dispatch_without_storage"] = load_csv(
        RESULTS_DIR / "problem4" / "max_curtail_dispatch_without_storage.csv"
    )
    context["problem4_max_dispatch_technical"] = load_csv(
        RESULTS_DIR / "problem4" / "max_curtail_dispatch_technical.csv"
    )
    context["problem4_max_dispatch_economic"] = load_csv(
        RESULTS_DIR / "problem4" / "max_curtail_dispatch_economic.csv"
    )
    return context


def fmt(value: float, digits: int = 2) -> str:
    """Format a float value for tables and paper text."""

    return f"{float(value):.{digits}f}"


def pct(value: float, digits: int = 2) -> str:
    """Format a ratio as a percentage string."""

    return f"{float(value) * 100:.{digits}f}%"


def dataframe_to_markdown(frame: pd.DataFrame) -> str:
    """Render a DataFrame as a GitHub-flavored Markdown table."""

    printable = frame.copy()
    for column in printable.columns:
        printable[column] = printable[column].map(lambda value: "" if pd.isna(value) else value)
    headers = printable.columns.tolist()
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in printable.iterrows():
        lines.append("| " + " | ".join(str(row[col]) for col in headers) + " |")
    return "\n".join(lines)


def dataframe_to_latex(frame: pd.DataFrame) -> str:
    """Render a DataFrame as a plain LaTeX tabular without extra dependencies."""

    printable = frame.copy()
    for column in printable.columns:
        printable[column] = printable[column].map(lambda value: "" if pd.isna(value) else value)
    column_spec = "l" * len(printable.columns)
    lines = [
        f"\\begin{{tabular}}{{{column_spec}}}",
        "\\hline",
        " & ".join(str(column) for column in printable.columns) + r" \\",
        "\\hline",
    ]
    for _, row in printable.iterrows():
        lines.append(" & ".join(str(row[column]) for column in printable.columns) + r" \\")
    lines.extend(["\\hline", "\\end{tabular}"])
    return "\n".join(lines)


def export_table_bundle(frame: pd.DataFrame, stem: str) -> dict[str, Path]:
    """Export a table to Markdown, LaTeX, CSV, and XLSX."""

    ensure_report_directories()
    csv_path = TABLE_DIR / f"{stem}.csv"
    xlsx_path = TABLE_DIR / f"{stem}.xlsx"
    md_path = TABLE_DIR / f"{stem}.md"
    tex_path = TABLE_DIR / f"{stem}.tex"

    frame.to_csv(csv_path, index=False, encoding="utf-8-sig")
    frame.to_excel(xlsx_path, index=False)
    md_path.write_text(dataframe_to_markdown(frame), encoding="utf-8")
    tex_path.write_text(dataframe_to_latex(frame), encoding="utf-8")
    return {"csv": csv_path, "xlsx": xlsx_path, "md": md_path, "tex": tex_path}


def contiguous_segments(values: list[int] | np.ndarray) -> list[tuple[int, int]]:
    """Convert a binary 0/1 sequence into half-open active segments."""

    segments: list[tuple[int, int]] = []
    start: int | None = None
    for idx, value in enumerate(values):
        active = int(value) == 1
        if active and start is None:
            start = idx
        if not active and start is not None:
            segments.append((start, idx))
            start = None
    if start is not None:
        segments.append((start, len(values)))
    return segments


def annual_weighted_ratio(frame: pd.DataFrame, numerator_col: str, denominator_col: str) -> float:
    """Compute a representative-year weighted ratio from scenario summaries."""

    numerator = float((frame[numerator_col] * REPRESENTATIVE_DAYS).sum())
    denominator = float((frame[denominator_col] * REPRESENTATIVE_DAYS).sum())
    return numerator / denominator if denominator > 0 else np.nan


def annualize(value_series: pd.Series) -> float:
    """Annualize a daily quantity under the 24-scenario representative-year assumption."""

    return float((value_series * REPRESENTATIVE_DAYS).sum())


def save_json(payload: dict[str, Any], path: Path) -> None:
    """Save a JSON payload with UTF-8 encoding."""

    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def render_checklist(items: list[dict[str, str]], title: str) -> str:
    """Render a simple Markdown checklist table."""

    frame = pd.DataFrame(items)
    return "\n".join([f"# {title}", "", dataframe_to_markdown(frame)])


def mode_row(frame: pd.DataFrame, mode_name: str) -> pd.Series:
    """Return one named mode row from the annual mode summary."""

    matched = frame.loc[frame["mode"] == mode_name]
    if matched.empty:
        raise KeyError(f"annual_mode_summary 中缺少模式: {mode_name}")
    return matched.iloc[0]


def latest_timestamp() -> str:
    """Return a stable timestamp string for report generation logs."""

    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

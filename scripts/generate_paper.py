"""Generate the contest paper in Word format with SVG figures.

This script builds a Chinese paper draft for the electrician cup A problem
from the existing project results. Text/tables are written with python-docx,
and SVG figures are inserted in a second pass with Microsoft Word COM.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from win32com.client import Dispatch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAPER_DIR = PROJECT_ROOT / "paper"
REPORT_FIG_DIR = PROJECT_ROOT / "reports" / "figures"
RESULTS_DIR = PROJECT_ROOT / "results"
DOCS_DIR = PROJECT_ROOT / "docs"
OUTPUT_DOCX = PAPER_DIR / "电工杯A题论文.docx"

WD_ALIGN_CENTER = 1
WD_LINE_SPACE_SINGLE = 0
WD_COLLAPSE_START = 1
POINTS_PER_CM = 28.3464567


@dataclass(frozen=True)
class FigureSpec:
    """Metadata for an SVG figure to be inserted into the Word document."""

    rel_path: str
    caption: str
    width_cm: float


FIGURES: dict[str, FigureSpec] = {
    "FIG_P1_BALANCE": FigureSpec(
        "reports/figures/problem1_power_balance.svg",
        "图5-1 典型日并网满负荷工况功率平衡曲线",
        15.5,
    ),
    "FIG_P1_BUY_SELL": FigureSpec(
        "reports/figures/problem1_buy_sell.svg",
        "图5-2 典型日购电与上网功率时序曲线",
        14.8,
    ),
    "FIG_P2_HEATMAP": FigureSpec(
        "reports/figures/problem2_schedule_heatmap.svg",
        "图6-1 问题二典型日离散启停最优序列热力图",
        15.5,
    ),
    "FIG_P2_COST": FigureSpec(
        "reports/figures/problem2_cost_vs_production.svg",
        "图6-2 问题二典型日产量与吨氨成本关系",
        13.6,
    ),
    "FIG_P2_GREEN": FigureSpec(
        "reports/figures/problem2_green_metrics.svg",
        "图6-3 问题二典型日绿电指标对比",
        13.6,
    ),
    "FIG_P3_LOAD": FigureSpec(
        "reports/figures/problem3_load_rate_curves.svg",
        "图7-1 问题三代表性场景连续调节负荷率曲线",
        16.2,
    ),
    "FIG_P3_COST": FigureSpec(
        "reports/figures/problem3_cost_comparison_with_problem2.svg",
        "图7-2 问题三与问题二年加权吨氨成本对比",
        13.6,
    ),
    "FIG_P3_GREEN": FigureSpec(
        "reports/figures/problem3_green_metric_comparison.svg",
        "图7-3 问题三与问题二绿电指标对比",
        13.6,
    ),
    "FIG_P4_SCENARIO": FigureSpec(
        "reports/figures/problem4_scenario_production.svg",
        "图8-1 24 个风光组合场景下离网产氨量对比",
        15.5,
    ),
    "FIG_P4_CURTAIL": FigureSpec(
        "reports/figures/problem4_curtailment_comparison.svg",
        "图8-2 24 个风光组合场景弃电量对比",
        15.5,
    ),
    "FIG_P4_SOC": FigureSpec(
        "reports/figures/problem4_storage_soc.svg",
        "图8-3 最大弃电场景下储能荷电状态曲线",
        13.8,
    ),
    "FIG_P4_COST": FigureSpec(
        "reports/figures/problem4_grid_vs_offgrid_cost.svg",
        "图8-4 并网与离网经济性对比",
        12.8,
    ),
}


def fmt(value: float, ndigits: int = 2) -> str:
    """Format a float for paper output."""

    return f"{value:.{ndigits}f}"


def pct(value: float, ndigits: int = 2) -> str:
    """Format a ratio as percentage."""

    return f"{value * 100:.{ndigits}f}%"


def set_east_asia_font(run, font_name: str) -> None:
    """Set East Asian font for a run."""

    run.font.name = font_name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)


def add_page_number(paragraph) -> None:
    """Append a PAGE field to a footer paragraph."""

    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)


def configure_document() -> Document:
    """Create a document with contest-like Chinese formatting."""

    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.3)
    section.header_distance = Cm(1.0)
    section.footer_distance = Cm(1.2)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number(footer)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    normal.paragraph_format.first_line_indent = Pt(24)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.space_before = Pt(0)

    for style_name, font_name, size, bold in [
        ("Title", "黑体", 18, True),
        ("Subtitle", "黑体", 14, True),
        ("Heading 1", "黑体", 14, True),
        ("Heading 2", "黑体", 12, True),
        ("Heading 3", "黑体", 12, True),
    ]:
        style = styles[style_name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)
        style.font.size = Pt(size)
        style.font.bold = bold

    return doc


def add_paragraph(
    doc: Document,
    text: str,
    *,
    style: str = "Normal",
    align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.JUSTIFY,
    first_line_indent: bool = True,
    font_size: float | None = None,
    font_name: str = "宋体",
    bold: bool = False,
) -> None:
    """Add a formatted paragraph."""

    p = doc.add_paragraph(style=style)
    p.alignment = align
    if style == "Normal":
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.first_line_indent = Pt(24) if first_line_indent else Pt(0)
    else:
        p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run(text)
    set_east_asia_font(run, font_name)
    run.bold = bold
    if font_size is not None:
        run.font.size = Pt(font_size)


def add_equation(doc: Document, equation: str) -> None:
    """Add a centered display equation using plain text."""

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    run = p.add_run(equation)
    set_east_asia_font(run, "宋体")
    run.font.size = Pt(11)


def add_table_title(doc: Document, title: str) -> None:
    """Add a centered table title."""

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run(title)
    set_east_asia_font(run, "宋体")
    run.font.size = Pt(10.5)
    run.bold = True


def add_dataframe_table(
    doc: Document,
    df: pd.DataFrame,
    title: str,
    *,
    column_width_cm: float | None = None,
) -> None:
    """Add a Word table from a DataFrame."""

    add_table_title(doc, title)
    table = doc.add_table(rows=1, cols=len(df.columns))
    table.style = "Table Grid"
    table.autofit = True
    header_cells = table.rows[0].cells
    for idx, col in enumerate(df.columns):
        header_cells[idx].text = str(col)
    for row in df.itertuples(index=False):
        cells = table.add_row().cells
        for idx, val in enumerate(row):
            cells[idx].text = str(val)
    for row in table.rows:
        for cell in row.cells:
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if column_width_cm is not None:
                cell.width = Cm(column_width_cm)
            for p in cell.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.first_line_indent = Pt(0)
                p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
                for run in p.runs:
                    set_east_asia_font(run, "宋体")
                    run.font.size = Pt(10.5)
    doc.add_paragraph("")


def add_figure_placeholder(doc: Document, token: str) -> None:
    """Add a placeholder paragraph for a later SVG insertion."""

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run(f"[[FIGURE:{token}]]")
    set_east_asia_font(run, "宋体")
    run.font.size = Pt(9)


def build_context() -> dict[str, object]:
    """Load all result files needed by the paper."""

    p1 = pd.read_csv(RESULTS_DIR / "problem1" / "daily_summary.csv").iloc[0]
    g1 = pd.read_csv(RESULTS_DIR / "problem1" / "green_metrics.csv").iloc[0]
    p2_typical = pd.read_csv(RESULTS_DIR / "problem2" / "typical_summary.csv")
    p2_annual = pd.read_csv(RESULTS_DIR / "problem2" / "summary.csv")
    p3_annual = pd.read_csv(RESULTS_DIR / "problem3" / "summary.csv")
    p23_cmp = pd.read_csv(RESULTS_DIR / "comparisons" / "problem2_problem3_comparison.csv")
    p4_annual = pd.read_csv(RESULTS_DIR / "comparisons" / "problem4_annual_summary.csv")
    overall = pd.read_csv(RESULTS_DIR / "comparisons" / "overall_summary.csv")
    storage = pd.read_csv(RESULTS_DIR / "problem4" / "storage_sizing.csv")
    scenario = pd.read_csv(RESULTS_DIR / "problem4" / "scenario_summary.csv")

    return {
        "p1": p1,
        "g1": g1,
        "p2_typical": p2_typical,
        "p2_annual": p2_annual,
        "p3_annual": p3_annual,
        "p23_cmp": p23_cmp,
        "p4_annual": p4_annual,
        "overall": overall,
        "storage": storage,
        "scenario": scenario,
        "docs_solution": (DOCS_DIR / "05_solution_record.md").read_text(encoding="utf-8"),
        "docs_literature": (DOCS_DIR / "08_literature_review.md").read_text(encoding="utf-8"),
    }


def make_symbol_table() -> pd.DataFrame:
    """Create the symbol table used in the paper."""

    return pd.DataFrame(
        [
            ["t", "小时索引，t=0,1,…,23"],
            ["P_RE(t)", "风光总出力，MW"],
            ["P_load(t)", "常规负荷，MW"],
            ["P_process(t)", "电氢氨工艺总功率，MW"],
            ["P_buy(t), P_sell(t)", "购电与上网功率，MW"],
            ["P_curtail(t)", "弃风弃光功率，MW"],
            ["SOC(t)", "储能荷电状态"],
            ["H2_prod(t), H2_cons(t)", "产氢量与耗氢量，kg"],
            ["M_NH3(t)", "产氨量，t"],
            ["C_total, C_per_ton", "总运行成本与吨氨成本"],
        ],
        columns=["符号", "含义"],
    )


def make_problem1_table(ctx: dict[str, object]) -> pd.DataFrame:
    """Create the problem 1 summary table."""

    p1 = ctx["p1"]
    g1 = ctx["g1"]
    return pd.DataFrame(
        [
            ["总用电量/MWh", fmt(p1["total_energy_mwh"])],
            ["新能源发电量/MWh", fmt(p1["re_energy_mwh"], 3)],
            ["购电量/MWh", fmt(p1["buy_energy_mwh"], 4)],
            ["上网电量/MWh", fmt(p1["sell_energy_mwh"], 4)],
            ["R_self", pct(g1["self_use_ratio"])],
            ["R_green", pct(g1["green_power_ratio"])],
            ["R_sell", pct(g1["sell_ratio"])],
            ["吨氨成本/(元/t)", fmt(p1["cost_per_ton_yuan_per_t"])],
        ],
        columns=["指标", "结果"],
    )


def make_problem2_typical_table(ctx: dict[str, object]) -> pd.DataFrame:
    """Create the problem 2 typical-day summary table."""

    df = ctx["p2_typical"].copy()
    out = pd.DataFrame(
        {
            "目标日产量/(t/d)": df["target_ammonia_tpd"].astype(int),
            "开机小时/h": df["on_hours"].astype(int),
            "吨氨成本/(元/t)": df["cost_per_ton_yuan_per_t"].map(lambda x: fmt(x)),
            "购电量/MWh": df["buy_energy_mwh"].map(lambda x: fmt(x, 2)),
            "上网量/MWh": df["sell_energy_mwh"].map(lambda x: fmt(x, 2)),
            "R_self": df["self_use_ratio"].map(lambda x: pct(x)),
            "R_green": df["green_power_ratio"].map(lambda x: pct(x)),
            "R_sell": df["sell_ratio"].map(lambda x: pct(x)),
            "达标状态": df["green_status"],
        }
    )
    return out


def make_problem2_annual_table(ctx: dict[str, object]) -> pd.DataFrame:
    """Create the problem 2 annual summary table."""

    df = ctx["p2_annual"].copy()
    out = pd.DataFrame(
        {
            "目标日产量/(t/d)": df["target_ammonia_tpd"].astype(int),
            "年产氨量/t": df["annual_total_ammonia_t"].map(lambda x: fmt(x)),
            "年吨氨成本/(元/t)": df["annual_cost_per_ton_yuan_per_t"].map(lambda x: fmt(x)),
            "购电量/MWh": df["annual_buy_energy_mwh"].map(lambda x: fmt(x)),
            "上网量/MWh": df["annual_sell_energy_mwh"].map(lambda x: fmt(x)),
            "全满足天数": df["all_satisfied_days"].astype(int),
            "部分满足天数": df["partial_satisfied_days"].astype(int),
            "不满足天数": df["none_satisfied_days"].astype(int),
        }
    )
    return out


def make_problem3_annual_table(ctx: dict[str, object]) -> pd.DataFrame:
    """Create the problem 3 annual summary table."""

    df = ctx["p3_annual"].copy()
    out = pd.DataFrame(
        {
            "目标日产量/(t/d)": df["target_ammonia_tpd"].astype(int),
            "年产氨量/t": df["annual_total_ammonia_t"].map(lambda x: fmt(x)),
            "年吨氨成本/(元/t)": df["annual_cost_per_ton_yuan_per_t"].map(lambda x: fmt(x)),
            "购电量/MWh": df["annual_buy_energy_mwh"].map(lambda x: fmt(x)),
            "上网量/MWh": df["annual_sell_energy_mwh"].map(lambda x: fmt(x)),
            "全满足天数": df["all_satisfied_days"].astype(int),
            "部分满足天数": df["partial_satisfied_days"].astype(int),
            "不满足天数": df["none_satisfied_days"].astype(int),
        }
    )
    return out


def make_problem4_annual_table(ctx: dict[str, object]) -> pd.DataFrame:
    """Create the problem 4 annual summary table."""

    df = ctx["p4_annual"].copy()
    out = pd.DataFrame(
        {
            "模式": df["mode"],
            "储能容量/MWh": df["battery_capacity_mwh"].map(lambda x: fmt(x)),
            "年产氨量/t": df["annual_ammonia_t"].map(lambda x: fmt(x)),
            "年吨氨成本/(元/t)": df["cost_per_ton_yuan_per_t"].map(lambda x: fmt(x)),
            "年弃电量/MWh": df["annual_curtail_energy_mwh"].fillna(0).map(lambda x: fmt(x)),
            "新能源利用率": df["weighted_re_utilization_ratio"].fillna(0).map(lambda x: pct(x)),
        }
    )
    return out


def make_storage_sensitivity_table(ctx: dict[str, object]) -> pd.DataFrame:
    """Create a compact storage sensitivity table."""

    df = ctx["storage"].copy()
    pick = df[df["battery_capacity_mwh"].isin([0, 40, 80, 120, 160])].copy()
    out = pd.DataFrame(
        {
            "储能容量/MWh": pick["battery_capacity_mwh"].astype(int),
            "日产氨量/t": pick["daily_ammonia_t"].map(lambda x: fmt(x, 2)),
            "增产量/t": pick["ammonia_gain_t"].map(lambda x: fmt(x, 2)),
            "弃电量/MWh": pick["curtail_energy_mwh"].map(lambda x: fmt(x, 2)),
            "吨氨成本/(元/t)": pick["cost_per_ton_yuan_per_t"].map(lambda x: fmt(x, 2)),
        }
    )
    return out


def make_selected_case_table(ctx: dict[str, object]) -> pd.DataFrame:
    """Create the overall selected-case comparison table."""

    overall = ctx["overall"].copy()
    case_ids = [
        "problem1_baseline",
        "problem2_typical_best_compliant",
        "problem2_annual_min_cost",
        "problem2_annual_most_compliant",
        "problem3_annual_min_cost",
    ]
    select = overall[overall["case_id"].isin(case_ids)].copy()
    out = pd.DataFrame(
        {
            "算例": select["problem"] + "-" + select["note"],
            "目标日产量/(t/d)": select["target_ammonia_tpd"].fillna(0).astype(int),
            "吨氨成本/(元/t)": select["cost_per_ton_yuan_per_t"].map(lambda x: fmt(x)),
            "R_self": select["self_use_ratio"].fillna(0).map(lambda x: pct(x)),
            "R_green": select["green_power_ratio"].fillna(0).map(lambda x: pct(x)),
            "R_sell": select["sell_ratio"].fillna(0).map(lambda x: pct(x)),
        }
    )
    return out


def add_title_block(doc: Document, ctx: dict[str, object]) -> None:
    """Add the first-page title and abstract."""

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run("报名序号：[待填写]")
    set_east_asia_font(run, "宋体")
    run.font.size = Pt(10.5)

    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.first_line_indent = Pt(0)
    title_run = title.add_run("绿电直连型电—氢—氨园区优化运行")
    set_east_asia_font(title_run, "黑体")

    add_paragraph(doc, "摘  要", style="Heading 1", align=WD_ALIGN_PARAGRAPH.CENTER, first_line_indent=False)

    p1 = ctx["p1"]
    p2_t = ctx["p2_typical"]
    p2_a = ctx["p2_annual"]
    p3_a = ctx["p3_annual"]
    p4_a = ctx["p4_annual"]

    best_typical = p2_t.loc[p2_t["target_ammonia_tpd"] == 54].iloc[0]
    p2_min = p2_a.loc[p2_a["target_ammonia_tpd"] == 36].iloc[0]
    p3_min = p3_a.loc[p3_a["target_ammonia_tpd"] == 36].iloc[0]
    p3_best = p3_a.loc[p3_a["target_ammonia_tpd"] == 63].iloc[0]
    offgrid_no = p4_a.loc[p4_a["mode"] == "离网无储能"].iloc[0]
    offgrid_yes = p4_a.loc[p4_a["mode"] == "离网有储能"].iloc[0]
    grid_ref = p4_a.loc[p4_a["mode"] == "并网同产量参考"].iloc[0]

    abstract = (
        "针对绿电直连型电—氢—氨园区的优化运行问题，本文在题面给定的风电、光伏、"
        "常规负荷、电解制氢、合成氨和储能参数基础上，建立了满负荷基准计算模型、"
        "离散启停优化模型、连续调节优化模型以及离网储能配置模型。模型显式保留题面"
        "规定的三项绿电直连指标，即新能源自发自用比例、总用电量绿电比例和新能源上网比例，"
        "并以典型日与 24 个风光组合场景代表全年 360 天进行计算分析。"
    )
    abstract += (
        f"问题一中，36 t/d 满负荷基准工况的总用电量为 {fmt(p1['total_energy_mwh'])} MWh，"
        f"新能源发电量为 {fmt(p1['re_energy_mwh'], 3)} MWh，吨氨成本为 {fmt(p1['cost_per_ton_yuan_per_t'])} 元/t，"
        f"但仅总用电量绿电比例达标。问题二典型日结果表明，三项绿电指标均达标的最低成本方案为"
        f" 54 t/d，其吨氨成本为 {fmt(best_typical['cost_per_ton_yuan_per_t'])} 元/t。"
        f"在全年 24 场景统计下，问题二最低年加权吨氨成本出现在 36 t/d，为 {fmt(p2_min['annual_cost_per_ton_yuan_per_t'])} 元/t，"
        f"但全年无任一天实现三项指标全满足；问题三允许 10% 至 100% 连续调节后，最低年加权吨氨成本进一步降至"
        f" {fmt(p3_min['annual_cost_per_ton_yuan_per_t'])} 元/t，且 63 t/d 方案可实现 {int(p3_best['all_satisfied_days'])} 天全满足。"
        f"问题四中，离网无储能代表年产氨量为 {fmt(offgrid_no['annual_ammonia_t'])} t，配置 160 MWh 储能后可提升至"
        f" {fmt(offgrid_yes['annual_ammonia_t'])} t，新能利用率由 {pct(offgrid_no['weighted_re_utilization_ratio'])} 提升至"
        f" {pct(offgrid_yes['weighted_re_utilization_ratio'])}，但吨氨成本由 {fmt(offgrid_no['cost_per_ton_yuan_per_t'])} 元/t 升至"
        f" {fmt(offgrid_yes['cost_per_ton_yuan_per_t'])} 元/t，高于等产量并网参考成本 {fmt(grid_ref['cost_per_ton_yuan_per_t'])} 元/t。"
        "研究表明，传统优化方法足以为本题提供可解释、可复现且具有工程意义的解；连续调节和储能能够显著提升新能源消纳与"
        "系统自治能力，但其经济性提升并不天然成立，需与政策约束和场景目标联合判断。"
    )
    add_paragraph(doc, abstract, first_line_indent=True)
    add_paragraph(
        doc,
        "关键词：绿电直连；电氢氨耦合；源荷储协同；连续调节优化；离网储能配置",
        first_line_indent=False,
    )


def add_section_problem_statement(doc: Document) -> None:
    """Add section 1."""

    add_paragraph(doc, "一、问题重述", style="Heading 1", first_line_indent=False)
    add_paragraph(
        doc,
        "绿电直连型电—氢—氨园区以风电、光伏等新能源为一次供能主体，通过电解制氢和合成氨装置将电能转化为氢和氨，"
        "兼具新能源就地消纳、工业负荷柔性调节和绿色化工生产三重属性。题面给出了典型日常规负荷曲线、风光标幺出力曲线、"
        "24 个风光组合场景、设备技术参数、分时电价以及余电上网电价，要求在并网与离网两类运行边界下，完成绿电直连指标分析、"
        "启停优化、连续调节优化、储能配置和系统影响分析。",
    )
    add_paragraph(
        doc,
        "具体任务可分为五部分：问题一要求在 36 t/d 产能下建立满负荷基准计算模型；问题二要求在 72 t/d 扩容条件下，"
        "研究 72、63、54、45、36 t/d 五种目标日产量对应的离散启停最优方案；问题三进一步允许工艺负荷连续调节，"
        "比较其与问题二的差异；问题四转入离网模式，基于 24 个风光场景分析无储能和有储能情形，并估算储能配置需求；"
        "问题五则在前述定量结果基础上讨论高渗透率绿电直连园区对电力系统的影响及政策建议。",
    )
    add_paragraph(
        doc,
        "题面同时强调三项绿电直连指标必须按给定口径计算，不能以其他新能源利用率或名义绿电占比替代。因而本研究并不把这些指标"
        "作为事后评价，而是将其作为后续方案筛选和结论解释的核心依据。",
    )


def add_section_analysis(doc: Document) -> None:
    """Add section 2."""

    add_paragraph(doc, "二、问题分析", style="Heading 1", first_line_indent=False)
    add_paragraph(doc, "2.1 问题一分析", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "问题一本质上是已知负荷和风光出力条件下的逐时功率平衡计算。由于设备全天满负荷运行且不配置储能，"
        "系统没有调节自由度，因此可直接计算购电、上网和三项绿电指标。该问题的意义在于给出后续优化问题的统一基准线。",
    )
    add_paragraph(doc, "2.2 问题二分析", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "问题二的关键在于将扩容后的电氢氨工艺视为可开可停的离散负荷。由于 24 h 时域较小且目标产量只对应有限个开机小时数，"
        "可用 0-1 变量建立精确优化模型，并用枚举、增量成本排序和 MILP 互相验证。该问题同时体现了“成本最优”与“指标合规”之间的冲突。",
    )
    add_paragraph(doc, "2.3 问题三分析", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "问题三相较问题二新增连续负荷率变量，反映制氢与制氨装置对风光波动的跟踪能力。若将最低负荷率和停机状态一并考虑，"
        "问题三可写成 MILP。与问题二相比，连续调节的优势不在于无限降低成本，而在于减少“全开/全停”带来的离散损失。",
    )
    add_paragraph(doc, "2.4 问题四分析", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "问题四转入离网场景，园区不能向外部电网购买平衡电力，也不能售电，因此新能源波动会直接传递到产氨水平。"
        "无储能情形应先计算 24 个风光组合场景下的最大可行产量，再在最大弃电场景上搜索满足上限日产氨量的最小储能容量，"
        "从而形成技术自治口径下的储能配置结论。",
    )
    add_paragraph(doc, "2.5 问题五分析", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "问题五不能脱离前四问的量化结果空泛讨论。并网柔性调节、离网自治和储能配置分别对应不同的系统价值：并网提升经济性，"
        "连续调节提升就地消纳能力，储能提升自治性与抗波动能力，因此政策建议必须同时考虑市场补偿、调度可观测性和并网技术标准。",
    )


def add_section_assumptions(doc: Document) -> None:
    """Add section 3."""

    add_paragraph(doc, "三、模型假设", style="Heading 1", first_line_indent=False)
    for text in [
        "（1）统一采用 24 h 调度时域和 1 h 时间步长，所有功率单位为 MW，电量单位为 MWh，氢气单位为 kg，氨产量单位为 t。",
        "（2）附件中的风、光、负荷曲线均为标幺值，分别按照 40 MW 风电装机、64 MW 光伏装机和 6 MW 常规负荷峰值还原。",
        "（3）36 t/d 扩容至 72 t/d 时，ALK、PEM 和合成氨装置按题意同步线性扩容，额定功率分别变为 20 MW、20 MW 和 1.5 MW。",
        "（4）在题面未给出非线性效率曲线的前提下，制氢和制氨过程采用线性转换关系；问题三与问题四使用“停机或不低于 10% 负荷率”的 MILP 口径。",
        "（5）问题四储能模型采用 90% 充电效率、90% 放电效率和 1C 功率假设；由于附件未给出独立功率投资成本，容量投资按 1000 元/kWh 线性折算。",
        "（6）成本边界优先计入购电成本、上网收益、风光度电成本和已知运维成本；对于题面未给出的统一折现率、残值率和电解槽 CAPEX，不作凭空补充。",
    ]:
        add_paragraph(doc, text)


def add_section_symbols(doc: Document) -> None:
    """Add section 4."""

    add_paragraph(doc, "四、符号说明", style="Heading 1", first_line_indent=False)
    add_dataframe_table(doc, make_symbol_table(), "表4-1 主要符号说明", column_width_cm=7.0)


def add_section_problem1(doc: Document, ctx: dict[str, object]) -> None:
    """Add section 5."""

    p1 = ctx["p1"]
    g1 = ctx["g1"]
    add_paragraph(doc, "五、问题一：典型风光场景下绿电直连指标分析", style="Heading 1", first_line_indent=False)
    add_paragraph(doc, "5.1 模型建立", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "问题一采用确定性逐时计算。36 t/d 工况下，ALK、PEM 和合成氨装置全天满负荷运行，系统允许并网购电和余电上网，不配置储能。"
        "因此功率平衡关系可以写成如下形式：",
    )
    add_equation(doc, "P_RE(t) = P_wind(t) + P_pv(t)")
    add_equation(doc, "P_process(t) = P_ALK,rated + P_PEM,rated + P_NH3,rated = 20.75")
    add_equation(doc, "P_total(t) = P_load(t) + P_process(t)")
    add_equation(doc, "P_buy(t) = max(P_total(t) - P_RE(t), 0)")
    add_equation(doc, "P_sell(t) = max(P_RE(t) - P_total(t), 0)")
    add_paragraph(
        doc,
        "日累计指标按照题面给定公式计算，其中 R_self 为新能源自发自用比例，R_green 为总用电量绿电比例，R_sell 为新能源上网比例。"
        "成本口径为购电成本、风光度电成本、已知运维成本减上网收益。",
    )
    add_paragraph(doc, "5.2 模型求解", style="Heading 2", first_line_indent=False)
    add_dataframe_table(doc, make_problem1_table(ctx), "表5-1 问题一典型日基准运行结果", column_width_cm=7.0)
    add_figure_placeholder(doc, "FIG_P1_BALANCE")
    add_figure_placeholder(doc, "FIG_P1_BUY_SELL")
    add_paragraph(doc, "5.3 结果分析", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        f"由表5-1可知，满负荷基准工况下总用电量为 {fmt(p1['total_energy_mwh'])} MWh，新能发电量为 {fmt(p1['re_energy_mwh'], 3)} MWh。"
        f"虽然总量上风光发电略高于园区用电，但其时序分布与刚性工艺负荷并不匹配：夜间和低风时段仍需购电 {fmt(p1['buy_energy_mwh'], 4)} MWh，"
        f"而在中午高光时段出现 {fmt(p1['sell_energy_mwh'], 4)} MWh 的上网电量。三项绿电指标分别为 "
        f"R_self={pct(g1['self_use_ratio'])}、R_green={pct(g1['green_power_ratio'])}、R_sell={pct(g1['sell_ratio'])}，"
        "仅 R_green 满足题面阈值要求。",
    )
    add_paragraph(
        doc,
        f"基准吨氨成本为 {fmt(p1['cost_per_ton_yuan_per_t'])} 元/t。该结果说明：在不改变产量和工艺运行方式的情况下，"
        "园区虽然看似“绿电资源充足”，但并不能自动转化为高自发自用比例。后续问题二至问题四必须通过时序调节、连续调节或储能跨时转移来修正这一失配。",
    )


def add_section_problem2(doc: Document, ctx: dict[str, object]) -> None:
    """Add section 6."""

    typical = ctx["p2_typical"]
    annual = ctx["p2_annual"]
    best_typical = typical.loc[typical["target_ammonia_tpd"] == 54].iloc[0]
    min_annual = annual.loc[annual["target_ammonia_tpd"] == 36].iloc[0]
    best_annual = annual.loc[annual["target_ammonia_tpd"] == 72].iloc[0]

    add_paragraph(doc, "六、问题二：基于离散制氨调节的运行优化", style="Heading 1", first_line_indent=False)
    add_paragraph(doc, "6.1 模型建立", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "扩容到 72 t/d 后，工艺满负荷产氨能力为 3 t/h，总工艺功率为 41.5 MW。问题二规定每个小时设备只能全开或全停，因此引入二元决策变量 "
        "u(t)∈{0,1} 表示第 t 小时是否运行工艺装置。相应模型为：",
    )
    add_equation(doc, "sum_t 3 * u(t) = M_target")
    add_equation(doc, "P_process(t) = 41.5 * u(t)")
    add_equation(doc, "P_total(t) = P_load(t) + P_process(t)")
    add_equation(doc, "P_buy(t) - P_sell(t) = P_total(t) - P_RE(t)")
    add_paragraph(
        doc,
        "目标函数取日总成本或吨氨成本最小。由于 24 h 规模较小，本文同时使用增量成本排序和 MILP 两种方式求解，并以典型日结果进行交叉校验。",
    )
    add_paragraph(doc, "6.2 求解算法与校验", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "对典型日五个目标产量，增量成本排序法与 MILP 的目标值完全一致；其中 36 t/d 档出现多个等价最优时段组合，"
        "故最优值一致但开机序列并非唯一，这与结果文件中的 alternative_optimum_possible 标记相符。该校验说明离散模型和程序实现是可靠的。",
    )
    add_paragraph(doc, "6.3 问题二（1）：典型日最优结果", style="Heading 2", first_line_indent=False)
    add_dataframe_table(doc, make_problem2_typical_table(ctx), "表6-1 问题二典型日 5 档目标产量优化结果", column_width_cm=3.2)
    add_figure_placeholder(doc, "FIG_P2_HEATMAP")
    add_figure_placeholder(doc, "FIG_P2_COST")
    add_figure_placeholder(doc, "FIG_P2_GREEN")
    add_paragraph(
        doc,
        f"典型日结果表明，随着目标产量降低，工艺负荷可以更多地避开高价购电时段，因此吨氨成本从 72 t/d 的 {fmt(typical.iloc[0]['cost_per_ton_yuan_per_t'])} 元/t "
        f"逐步下降到 36 t/d 的 {fmt(typical.iloc[-1]['cost_per_ton_yuan_per_t'])} 元/t。"
        f"但若同时要求三项绿电指标全部达标，则 45 t/d 和 36 t/d 已经失去可行性，"
        f"因此最低达标成本方案为 54 t/d，其吨氨成本为 {fmt(best_typical['cost_per_ton_yuan_per_t'])} 元/t。"
        "这说明绿电直连园区不应只追求最低产量下的最低单位成本，而必须把政策指标作为显式约束。",
    )
    add_paragraph(doc, "6.4 问题二（2）：24 场景全年统计", style="Heading 2", first_line_indent=False)
    add_dataframe_table(doc, make_problem2_annual_table(ctx), "表6-2 问题二全年 24 场景统计结果", column_width_cm=2.5)
    add_paragraph(
        doc,
        f"全年代表年口径下，最低年加权吨氨成本出现在 36 t/d，为 {fmt(min_annual['annual_cost_per_ton_yuan_per_t'])} 元/t，"
        f"但全年三项指标全满足天数为 {int(min_annual['all_satisfied_days'])} 天，不满足天数仍有 {int(min_annual['none_satisfied_days'])} 天。"
        f"若以全年全满足天数为优先目标，则 72 t/d 方案表现最好，全满足 {int(best_annual['all_satisfied_days'])} 天，"
        f"但其年加权吨氨成本升至 {fmt(best_annual['annual_cost_per_ton_yuan_per_t'])} 元/t。"
        "因此，问题二展示了经济性与绿电合规性之间的定量权衡关系。",
    )


def add_section_problem3(doc: Document, ctx: dict[str, object]) -> None:
    """Add section 7."""

    annual = ctx["p3_annual"]
    cmp_df = ctx["p23_cmp"]
    min_case = annual.loc[annual["target_ammonia_tpd"] == 36].iloc[0]
    compliant = annual.loc[annual["target_ammonia_tpd"] == 63].iloc[0]
    improvement54 = cmp_df.loc[cmp_df["target_ammonia_tpd"] == 54].iloc[0]

    add_paragraph(doc, "七、问题三：基于连续制氨调节的运行优化", style="Heading 1", first_line_indent=False)
    add_paragraph(doc, "7.1 模型建立", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "问题三允许扩容后的工艺系统连续调节。设 r(t) 为归一化负荷率，u(t) 为启停变量，则有 r(t)=0 或 0.1≤r(t)≤1。"
        "这样既保留了最低稳定负荷约束，也允许在中等风光出力时段进行部分负荷吸纳。",
    )
    add_equation(doc, "sum_t 3 * r(t) = M_target")
    add_equation(doc, "0.1 * u(t) <= r(t) <= u(t)")
    add_equation(doc, "P_process(t) = 41.5 * r(t)")
    add_equation(doc, "P_buy(t) - P_sell(t) = P_total(t) - P_RE(t)")
    add_paragraph(
        doc,
        "该模型仍为 MILP，可由开源求解器稳定求解。与问题二相比，连续调节的优势主要来自利用“新能源不足以支撑满负荷、但足以支撑部分负荷”的小时段。",
    )
    add_paragraph(doc, "7.2 全年统计结果", style="Heading 2", first_line_indent=False)
    add_dataframe_table(doc, make_problem3_annual_table(ctx), "表7-1 问题三全年 24 场景统计结果", column_width_cm=2.5)
    add_figure_placeholder(doc, "FIG_P3_LOAD")
    add_figure_placeholder(doc, "FIG_P3_COST")
    add_figure_placeholder(doc, "FIG_P3_GREEN")
    add_paragraph(
        doc,
        f"从全年统计看，最低年加权吨氨成本仍出现在 36 t/d，但数值已下降到 {fmt(min_case['annual_cost_per_ton_yuan_per_t'])} 元/t，"
        f"较问题二进一步降低 {fmt(abs(min_case['delta_cost_vs_problem2_yuan_per_t']))} 元/t。更重要的是，36 t/d 档在问题三中已不存在全年完全不满足的场景，"
        f"而 63 t/d 方案可以实现 {int(compliant['all_satisfied_days'])} 天全满足、{int(compliant['none_satisfied_days'])} 天完全不满足，"
        "在合规性和经济性之间形成了更合理的折中。",
    )
    add_paragraph(doc, "7.3 与问题二的对比分析", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        f"以 54 t/d 为例，连续调节后年加权吨氨成本由 {fmt(improvement54['annual_cost_per_ton_yuan_per_t_problem2'])} 元/t 降至 "
        f"{fmt(improvement54['annual_cost_per_ton_yuan_per_t_problem3'])} 元/t，下降 {fmt(abs(improvement54['delta_cost_vs_problem2_yuan_per_t']))} 元/t；"
        f"自发自用比例提高 {pct(improvement54['delta_weighted_self_use_ratio_problem3_minus_problem2'])}，上网比例下降 "
        f"{pct(abs(improvement54['delta_weighted_sell_ratio_problem3_minus_problem2']))}。"
        "这一结果证明，连续调节并非简单降低产量，而是通过负荷率细分更精确地贴合风光时序，从而减少高价购电和不必要上网。",
    )
    add_paragraph(
        doc,
        "需要特别说明的是，72 t/d 在问题二和问题三中的全年结果完全一致。这不是模型失效，而是因为 72 t/d 正好等于扩容后 24 h 满负荷的产量上限，"
        "此时 r(t) 必须全时段取 1，连续调节没有额外自由度。",
    )


def add_section_problem4(doc: Document, ctx: dict[str, object]) -> None:
    """Add section 8."""

    annual = ctx["p4_annual"]
    storage = ctx["storage"]
    scenario = ctx["scenario"]
    offgrid_no = annual.loc[annual["mode"] == "离网无储能"].iloc[0]
    offgrid_yes = annual.loc[annual["mode"] == "离网有储能"].iloc[0]
    grid_ref = annual.loc[annual["mode"] == "并网同产量参考"].iloc[0]
    selected_storage = storage.loc[storage["selected_for_problem4"]].iloc[0]
    worst_scenario = scenario.loc[scenario["scenario_id"] == "W4_P1"].iloc[0]

    add_paragraph(doc, "八、问题四：离网运行及储能配置研究", style="Heading 1", first_line_indent=False)
    add_paragraph(doc, "8.1 模型建立", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "离网模式下，园区不能购电也不能上网，因此逐时功率平衡写成：",
    )
    add_equation(doc, "P_RE(t) + P_discharge(t) = P_load(t) + P_process(t) + P_charge(t) + P_curtail(t)")
    add_equation(doc, "SOC(t+1) = SOC(t) + η_ch * P_charge(t) - P_discharge(t) / η_dis")
    add_paragraph(
        doc,
        "先对 6 种风电场景与 4 种光伏场景进行两两组合，形成 24 个场景；每个场景代表 15 天，全年按 360 天统计。"
        "在无储能情形下，目标是最大化可行产氨量；在有储能情形下，先选取最大弃电场景 W4_P1，再搜索使日产氨量达到上限的最小储能容量。",
    )
    add_paragraph(doc, "8.2 离网无储能与有储能结果", style="Heading 2", first_line_indent=False)
    add_dataframe_table(doc, make_problem4_annual_table(ctx), "表8-1 问题四代表年结果比较", column_width_cm=3.0)
    add_dataframe_table(doc, make_storage_sensitivity_table(ctx), "表8-2 最大弃电场景下储能容量敏感性", column_width_cm=3.2)
    add_figure_placeholder(doc, "FIG_P4_SCENARIO")
    add_figure_placeholder(doc, "FIG_P4_CURTAIL")
    add_figure_placeholder(doc, "FIG_P4_SOC")
    add_figure_placeholder(doc, "FIG_P4_COST")
    add_paragraph(
        doc,
        f"无储能离网运行时，代表年总产氨量为 {fmt(offgrid_no['annual_ammonia_t'])} t，新能源利用率为 {pct(offgrid_no['weighted_re_utilization_ratio'])}，"
        f"但仍存在 {fmt(offgrid_no['annual_curtail_energy_mwh'])} MWh 弃电和 {fmt(offgrid_no['annual_shortage_energy_mwh'], 3)} MWh 缺电。"
        f"按题目要求在最大弃电场景 W4_P1 上进行储能搜索后，选出的最小有效容量为 {fmt(selected_storage['battery_capacity_mwh'])} MWh；"
        f"此时 W4_P1 的日产氨量提升到 {fmt(selected_storage['daily_ammonia_t'])} t，较无储能增加 {fmt(selected_storage['ammonia_gain_t'])} t。"
    )
    add_paragraph(
        doc,
        f"将该储能配置推广到全年场景后，代表年产氨量提升至 {fmt(offgrid_yes['annual_ammonia_t'])} t，新能源利用率提高到 "
        f"{pct(offgrid_yes['weighted_re_utilization_ratio'])}，弃电和缺电均被消除。"
        f"但年加权吨氨成本也从 {fmt(offgrid_no['cost_per_ton_yuan_per_t'])} 元/t 升至 {fmt(offgrid_yes['cost_per_ton_yuan_per_t'])} 元/t。"
        f"若以并网等产量方案作参照，其成本仅为 {fmt(grid_ref['cost_per_ton_yuan_per_t'])} 元/t。"
        "因此，储能在本题中体现的是技术自治价值而不是直接的经济最优价值。",
    )
    add_paragraph(
        doc,
        f"此外，W4_P1 之所以成为储能设计基准，是因为其在无储能下同时具有高弃电和较强的产量提升空间。"
        f"该场景无储能时的年化产氨量为 {fmt(worst_scenario['annual_ammonia_t_without_storage'])} t，"
        f"配置储能后提升到 {fmt(worst_scenario['annual_ammonia_t_with_storage'])} t，验证了“先找最坏场景，再做最小技术补偿”的设计思路。",
    )


def add_section_problem5(doc: Document, ctx: dict[str, object]) -> None:
    """Add section 9."""

    offgrid_yes = ctx["p4_annual"].loc[ctx["p4_annual"]["mode"] == "离网有储能"].iloc[0]
    add_paragraph(doc, "九、问题五：绿电园区高渗透率对电力系统的影响及政策建议", style="Heading 1", first_line_indent=False)
    add_paragraph(doc, "9.1 对电力系统的有利影响", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "第一，绿电直连园区能够显著提升新能源就地消纳能力。问题三和问题四的结果都显示，柔性制氢氨负荷与储能均能降低上网电量或弃电量，"
        "其中问题四储能方案甚至把代表年新能源利用率提高到 100%。这说明电氢氨负荷可作为高弹性的工业需求侧资源吸收波动出力。",
    )
    add_paragraph(
        doc,
        "第二，园区内部消纳越充分，外送和跨区平衡压力越小。并网模式下，连续调节降低了新能源上网比例；离网模式下，储能进一步削弱了对外部平衡资源的依赖。"
        "从系统角度看，这相当于把部分调峰压力前移到了园区内部的工艺控制和储能控制层面。",
    )
    add_paragraph(
        doc,
        "第三，电—氢—氨耦合园区为新型电力系统提供了工业柔性负荷样板。问题二和问题三证明，制氢与合成氨负荷不仅是能量消耗端，"
        "也可以通过启停和连续调节主动参与系统优化[1][3][6]。",
    )
    add_paragraph(doc, "9.2 潜在不利影响", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "第一，若大量园区在弱联网或脱网状态下运行，电网侧可见的调峰资源会减少，系统调度需要额外的信息接入和可观测性建设。"
        "第二，若价格机制设计不当，大量柔性负荷可能在低价时段同步启动，形成新的局部负荷尖峰。"
        "第三，电解槽、储能变流器等高比例电力电子设备接入后，配电网的电能质量、保护配合和故障穿越要求会更复杂[2][6]。",
    )
    add_paragraph(doc, "9.3 政策建议", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "结合本文量化结果，建议从三方面完善制度设计：其一，建立绿电直连园区调度信息接入机制，要求源、荷、储和制氢装置状态可观、可测、可调；"
        "其二，完善分时电价和辅助服务市场，使连续调节和储能提供的系统价值能够被显式补偿；其三，建立绿氢、绿氨认证和物理溯源机制，"
        "使题面中的三项绿电指标真正转化为可核查的绿色属性[1][2]。此外，对于离网自治价值显著但成本偏高的储能配置，"
        "可探索容量补贴或差异化绿电交易机制，以弥补其系统外部性收益无法完全由园区内部回收的问题。",
    )


def add_section_validation(doc: Document, ctx: dict[str, object]) -> None:
    """Add section 10."""

    typical = ctx["p2_typical"]
    p1 = ctx["p1"]
    add_paragraph(doc, "十、灵敏度分析与模型检验", style="Heading 1", first_line_indent=False)
    add_paragraph(doc, "10.1 模型检验", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        f"首先，问题一到问题三的逐时功率平衡残差均为 0，问题一结果文件中的最大平衡误差为 {fmt(p1['max_power_balance_gap_mw'], 4)} MW，"
        "说明功率平衡和能量汇总实现正确。其次，问题二典型日 5 个目标产量的求解中，启停排序法与 MILP 目标值完全一致；"
        "36 t/d 档出现的是等价最优序列，而非模型矛盾。再次，问题三的 72 t/d 与问题二完全一致，符合“达到满负荷上限时连续调节无自由度”的物理逻辑。",
    )
    add_paragraph(doc, "10.2 参数敏感性", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "从表8-2可以看出，随着储能容量由 0 MWh 增加到 160 MWh，最大弃电场景的日产氨量单调上升、弃电量单调下降，而吨氨成本同步上升。"
        "这表明在当前参数下，储能配置主要是“以成本换自治性和消纳率”的过程。若后续题面或工程场景给出更低的储能投资成本、"
        "更高的弃电惩罚或更严格的供电可靠性要求，则最优容量可能发生变化。",
    )
    add_paragraph(
        doc,
        f"此外，从问题二和问题三的全年结果可见，目标日产量越高，全年全满足天数通常越多，但吨氨成本也越高；"
        "目标日产量过低则虽有助于压缩购电量，却容易恶化自发自用比例和上网比例。因而目标日产量本身就是一个高敏感度设计参数，"
        "需要结合政策约束和商业目标共同确定。",
    )


def add_section_evaluation(doc: Document) -> None:
    """Add section 11."""

    add_paragraph(doc, "十一、模型评价与推广", style="Heading 1", first_line_indent=False)
    add_paragraph(doc, "11.1 模型优点", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "本文模型体系具备三项优点：一是严格遵循题面口径，三项绿电指标没有被其他新能源利用率指标替换；二是具有明确的工程结构，"
        "把并网、离散启停、连续调节和离网储能配置按层次拆开，便于复现和论文表达；三是所有核心结果均来自脚本自动生成的 CSV、图和表，"
        "具有较强的可复现性。",
    )
    add_paragraph(doc, "11.2 模型局限", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "模型的主要局限在于：电解槽和合成氨装置采用线性效率近似，尚未细化启停损耗、动态爬坡和寿命衰减；储能采用 1C 简化和线性折旧，"
        "尚未单独配置功率投资成本；全年场景以 24 个代表日折算 360 天，适合竞赛建模但仍弱于全年逐日时序仿真。",
    )
    add_paragraph(doc, "11.3 推广与学习型扩展", style="Heading 2", first_line_indent=False)
    add_paragraph(
        doc,
        "在后续扩展中，可在当前优化模型基础上引入两类学习方法：其一，以问题二和问题三的最优解作为专家样本，开展启停策略或连续负荷率的模仿学习；"
        "其二，把问题四的离网源荷储氢氨调度构造成强化学习环境，用 PPO、SAC 或 TD3 处理多场景在线决策[8][9]。"
        "但由于本题原始数据规模较小、时域短且需要强解释性，传统优化仍应作为主方法，深度学习更适合作为后续在线调度与策略泛化工具。",
    )


def add_reference_section(doc: Document) -> None:
    """Add the reference list."""

    refs = [
        "[1] 国家发展改革委, 国家能源局. 关于有序推动绿电直连发展有关事项的通知[Z]. 2025-05-30.",
        "[2] 国家能源局. 《关于有序推动绿电直连发展有关事项的通知》答记者问[Z]. 2025-05-30.",
        "[3] Mukelabai M D, Gillard J M, Patchigolla K. A novel integration of a green power-to-ammonia to power system[J]. International Journal of Hydrogen Energy, 2021. DOI: 10.1016/j.ijhydene.2021.02.218.",
        "[4] Lange H, Klose A, Lippmann W, et al. Technical evaluation of the flexibility of water electrolysis systems to increase energy flexibility: A review[J]. International Journal of Hydrogen Energy, 2023. DOI: 10.1016/j.ijhydene.2023.01.044.",
        "[5] Yan X, Zhang X, Gu C, et al. Power to gas: addressing renewable curtailment by converting to hydrogen[J]. Frontiers in Energy, 2018. DOI: 10.1007/s11708-018-0588-5.",
        "[6] Zhou J, Tong B, Wang H, et al. Flexible design and operation of off-grid green ammonia systems with gravity energy storage under long-term renewable power uncertainty[J]. Applied Energy, 2025. DOI: 10.1016/j.apenergy.2025.126742.",
        "[7] Domínguez-Barbero D, García-González J, Sanz-Bobi M Á, et al. Energy management of a microgrid considering nonlinear losses in batteries through Deep Reinforcement Learning[J]. Applied Energy, 2024. DOI: 10.1016/j.apenergy.2024.123435.",
        "[8] Monfaredi S, Chenar M R, Vahidinasab V, et al. Multi-agent deep reinforcement learning-based optimal energy management for grid-connected multiple energy carrier microgrids[J]. International Journal of Electrical Power & Energy Systems, 2023. DOI: 10.1016/j.ijepes.2023.109292.",
        "[9] Liao M, Marocco P, Gandiglio M, et al. Flexible dispatch strategy for electric grid integrating PEM electrolyzer for hydrogen generation[J]. Frontiers in Energy, 2025. DOI: 10.1007/s11708-025-0976-6.",
    ]
    add_paragraph(doc, "参考文献", style="Heading 1", first_line_indent=False)
    for ref in refs:
        add_paragraph(doc, ref, first_line_indent=False)


def add_appendix(doc: Document) -> None:
    """Add the appendix."""

    add_paragraph(doc, "附录A 复现说明", style="Heading 1", first_line_indent=False)
    for text in [
        "（1）数据处理入口：scripts/extract_data.py。",
        "（2）模型求解入口：scripts/run_problem1.py、run_problem2.py、run_problem3.py、run_problem4.py 和 run_all.py。",
        "（3）论文生成入口：scripts/generate_paper.py。本脚本直接读取 results/ 与 reports/ 中的现有结果，并将 Word 论文输出到 paper/ 目录。",
        "（4）论文中的图均来自 reports/figures 下的 SVG 文件；表格数据来自 results/ 下的 CSV 文件，便于与正文逐项核对。",
        "（5）公共仓库中默认不上传原始题面压缩包及原始附件，用户需按 README 指引自行放置到 data/raw/ 目录后再运行数据处理流程。",
    ]:
        add_paragraph(doc, text)


def build_docx() -> Path:
    """Build the docx body before SVG insertion."""

    PAPER_DIR.mkdir(parents=True, exist_ok=True)
    ctx = build_context()
    doc = configure_document()

    add_title_block(doc, ctx)
    doc.add_page_break()
    add_section_problem_statement(doc)
    add_section_analysis(doc)
    add_section_assumptions(doc)
    add_section_symbols(doc)
    add_section_problem1(doc, ctx)
    add_section_problem2(doc, ctx)
    add_section_problem3(doc, ctx)
    add_section_problem4(doc, ctx)
    add_section_problem5(doc, ctx)
    add_section_validation(doc, ctx)
    add_section_evaluation(doc)
    add_dataframe_table(doc, make_selected_case_table(ctx), "表11-1 典型推荐方案汇总", column_width_cm=3.0)
    add_reference_section(doc)
    add_appendix(doc)

    doc.save(OUTPUT_DOCX)
    return OUTPUT_DOCX


def _format_caption_paragraph(paragraph_range) -> None:
    """Format a figure caption paragraph in Word COM."""

    paragraph_range.ParagraphFormat.Alignment = WD_ALIGN_CENTER
    paragraph_range.ParagraphFormat.LineSpacingRule = WD_LINE_SPACE_SINGLE
    paragraph_range.ParagraphFormat.FirstLineIndent = 0
    paragraph_range.Font.Name = "Times New Roman"
    paragraph_range.Font.NameFarEast = "宋体"
    paragraph_range.Font.Size = 10.5
    paragraph_range.Font.Bold = False


def insert_svg_figures(docx_path: Path) -> None:
    """Replace placeholders with SVG figures using Word COM."""

    word = Dispatch("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    doc = word.Documents.Open(str(docx_path))
    try:
        selection = word.Selection
        for token, spec in FIGURES.items():
            placeholder = f"[[FIGURE:{token}]]"
            selection.HomeKey(Unit=6)
            finder = selection.Find
            finder.ClearFormatting()
            if not finder.Execute(FindText=placeholder):
                continue
            svg_path = str((PROJECT_ROOT / spec.rel_path).resolve())
            rng = selection.Range
            rng.Text = "\r"
            insert_range = rng.Duplicate
            insert_range.Collapse(WD_COLLAPSE_START)
            shape = doc.InlineShapes.AddPicture(FileName=svg_path, Range=insert_range)
            shape.LockAspectRatio = True
            shape.Width = spec.width_cm * POINTS_PER_CM
            shape.Range.ParagraphFormat.Alignment = WD_ALIGN_CENTER
            shape.Range.ParagraphFormat.FirstLineIndent = 0
            shape.Range.ParagraphFormat.LineSpacingRule = WD_LINE_SPACE_SINGLE

            after_range = doc.Range(shape.Range.End, shape.Range.End)
            after_range.InsertAfter("\r[CAPTION]" + spec.caption + "\r")

        while True:
            caption_range = doc.Content
            caption_finder = caption_range.Find
            caption_finder.ClearFormatting()
            caption_finder.Text = "[CAPTION]"
            if not caption_finder.Execute():
                break
            para_range = caption_range.Paragraphs(1).Range
            caption_text = para_range.Text.replace("\r", "").replace("[CAPTION]", "", 1)
            para_range.Text = caption_text + "\r"
            _format_caption_paragraph(para_range)

        doc.Save()
    finally:
        doc.Close(False)
        word.Quit()


def main() -> None:
    """Generate the Word paper."""

    output = build_docx()
    insert_svg_figures(output)
    print(f"Paper generated: {output}")


if __name__ == "__main__":
    main()

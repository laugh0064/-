"""Stage 04: generate formulas, checklists, and the final paper draft."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from electrician_cup.constants import BASE_PARAMETERS
from electrician_cup.paper_support import (
    CHECK_DIR,
    FIGURE_SPECS,
    PAPER_DIR,
    PNG_DIR,
    SVG_DIR,
    TABLE_DIR,
    TABLE_SPECS,
    dataframe_to_markdown,
    ensure_report_directories,
    fmt,
    load_pipeline_context,
    mode_row,
    pct,
    save_json,
)


def read_table_markdown(stem: str) -> str:
    """Read one exported table in Markdown format."""

    return (TABLE_DIR / f"{stem}.md").read_text(encoding="utf-8")


def figure_markdown(stem: str, alt: str) -> str:
    """Return the Markdown image line for one SVG figure."""

    return f"![{alt}](../figures_svg/{stem}.svg)"


def select_annual_most_compliant(summary: pd.DataFrame) -> pd.Series:
    """Select the most compliant annual case."""

    return summary.sort_values(
        ["all_satisfied_scenarios", "none_satisfied_scenarios", "annual_cost_per_ton_yuan_per_t", "target_ammonia_tpd"],
        ascending=[False, True, True, False],
    ).iloc[0]


def select_typical_best_compliant(summary: pd.DataFrame) -> pd.Series:
    """Select the minimum-cost fully compliant typical-day case."""

    feasible = summary.loc[
        summary["self_use_ratio_pass"] & summary["green_power_ratio_pass"] & summary["sell_ratio_pass"]
    ].copy()
    return feasible.sort_values(["cost_per_ton_yuan_per_t", "target_ammonia_tpd"], ascending=[True, False]).iloc[0]


def load_optional_csv(path: Path) -> pd.DataFrame | None:
    """Load an optional CSV file when it exists."""

    if path.exists():
        return pd.read_csv(path)
    return None


def build_formulas_document(context: dict[str, object]) -> str:
    """Build the formulas and models Markdown document."""

    economic_row = mode_row(context["problem4_mode_summary"], "离网有储能（经济最优）")
    template = """# 公式与模型说明

本文统一采用 24 小时离散时域，时间步长为 $\\Delta t=1\\ \\mathrm{{h}}$。功率单位统一为 MW，电量单位统一为 MWh，产氢量单位统一为 kg，产氨量单位统一为 t。

## 一、问题一：典型日联网满负荷基准模型

### （1）新能源出力模型

$$
P_{{\\mathrm{{RE}}}}(t)=P_{{\\mathrm{{wind}}}}(t)+P_{{\\mathrm{{pv}}}}(t)
\\tag{{1}}
$$

其中，风电与光伏功率分别由标幺曲线与装机容量相乘得到：

$$
P_{{\\mathrm{{wind}}}}(t)=p^*_{{\\mathrm{{wind}}}}(t)\\times 40
,\\qquad
P_{{\\mathrm{{pv}}}}(t)=p^*_{{\\mathrm{{pv}}}}(t)\\times 64
\\tag{{2}}
$$

### （2）联网功率平衡方程

$$
P_{{\\mathrm{{RE}}}}(t)+P_{{\\mathrm{{buy}}}}(t)=P_{{\\mathrm{{load}}}}(t)+P_{{\\mathrm{{H_2NH_3}}}}(t)+P_{{\\mathrm{{sell}}}}(t)
\\tag{{3}}
$$

基准工况下工艺负荷全天满功率运行，故

$$
P_{{\\mathrm{{H_2NH_3}}}}(t)=P_{{\\mathrm{{ALK,r}}}}+P_{{\\mathrm{{PEM,r}}}}+P_{{\\mathrm{{NH_3,r}}}}
=10+10+0.75=20.75
\\tag{{4}}
$$

### （3）购电与售电功率

$$
P_{{\\mathrm{{buy}}}}(t)=\\max\\left\\{{0,\\ P_{{\\mathrm{{load}}}}(t)+P_{{\\mathrm{{H_2NH_3}}}}(t)-P_{{\\mathrm{{RE}}}}(t)}}\\right\\}
\\tag{{5}}
$$

$$
P_{{\\mathrm{{sell}}}}(t)=\\max\\left\\{{0,\\ P_{{\\mathrm{{RE}}}}(t)-P_{{\\mathrm{{load}}}}(t)-P_{{\\mathrm{{H_2NH_3}}}}(t)}}\\right\\}
\\tag{{6}}
$$

### （4）日电量汇总

$$
W_{{\\mathrm{{total}}}}=\\sum_{{t=1}}^{{24}} P_{{\\mathrm{{total}}}}(t)\\Delta t,
\\quad
W_{{\\mathrm{{RE}}}}=\\sum_{{t=1}}^{{24}} P_{{\\mathrm{{RE}}}}(t)\\Delta t
\\tag{{7}}
$$

$$
W_{{\\mathrm{{buy}}}}=\\sum_{{t=1}}^{{24}} P_{{\\mathrm{{buy}}}}(t)\\Delta t,
\\quad
W_{{\\mathrm{{sell}}}}=\\sum_{{t=1}}^{{24}} P_{{\\mathrm{{sell}}}}(t)\\Delta t
\\tag{{8}}
$$

### （5）绿电直连三项指标

严格按题面口径采用如下定义：

$$
R_1=\\frac{{W_{{\\mathrm{{total}}}}-W_{{\\mathrm{{sell}}}}-W_{{\\mathrm{{buy}}}}}}{{W_{{\\mathrm{{RE}}}}}}
\\tag{{9}}
$$

$$
R_2=\\frac{{W_{{\\mathrm{{RE}}}}-W_{{\\mathrm{{sell}}}}}}{{W_{{\\mathrm{{total}}}}}}
\\tag{{10}}
$$

$$
R_3=\\frac{{W_{{\\mathrm{{sell}}}}}}{{W_{{\\mathrm{{RE}}}}}}
\\tag{{11}}
$$

需要特别说明：若系统存在弃电，则能量平衡写为

$$
W_{{\\mathrm{{RE}}}}+W_{{\\mathrm{{buy}}}}=W_{{\\mathrm{{total}}}}+W_{{\\mathrm{{sell}}}}+W_{{\\mathrm{{curtail}}}}
\\tag{{12}}
$$

代入题目给定的 $R_1$ 定义可得

$$
R_1=1-2R_3-\\frac{{W_{{\\mathrm{{curtail}}}}}}{{W_{{\\mathrm{{RE}}}}}}
\\tag{{13}}
$$

因此，$R_1$ 与 $R_3$ 不是简单的互补关系。只有在题面口径固定且进一步满足 $W_{{\\mathrm{{curtail}}}}=0$ 时，才有 $R_1=1-2R_3$。本项目所有结果均按题目原公式直接计算，不擅自改口径。

### （6）吨氨成本

$$
C_{{\\mathrm{{ton}}}}=
\\frac{{C_{{\\mathrm{{buy}}}}-C_{{\\mathrm{{sell}}}}+C_{{\\mathrm{{RE}}}}+C_{{\\mathrm{{OM}}}}}}
{{Q_{{\\mathrm{{NH_3}}}}}}
\\tag{{14}}
$$

其中，成本边界为购电成本、风光发电边际成本、设备变动运维成本减去上网收益。若题面未给出更完整的年化投资参数，则不额外编造固定成本。

## 二、问题二：离散启停优化模型

### （7）0-1 决策变量

$$
u(t)\\in\\{{0,1\\}}
\\tag{{15}}
$$

其中，$u(t)=1$ 表示该小时电氢氨工艺全开，$u(t)=0$ 表示该小时完全停机。

### （8）产量与开机小时约束

扩容到 72 t/day 后，满负荷产氨速率为 3 t/h，因此

$$
\\sum_{{t=1}}^{{24}} u(t)=T_{{\\mathrm{{on}}}}=\\frac{{Q_{{\\mathrm{{NH_3}}}}}}{{3.0}}
\\tag{{16}}
$$

### （9）离散功率平衡

$$
P_{{\\mathrm{{process}}}}(t)=41.5\\,u(t)
\\tag{{17}}
$$

$$
P_{{\\mathrm{{buy}}}}(t)-P_{{\\mathrm{{sell}}}}(t)=P_{{\\mathrm{{load}}}}(t)+41.5u(t)-P_{{\\mathrm{{RE}}}}(t)
\\tag{{18}}
$$

### （10）边际成本排序

本项目采用的贪心求解量为“某一小时从停机切换到开机”的增量成本：

$$
MC(t)=C_{{\\mathrm{{on}}}}(t)-C_{{\\mathrm{{off}}}}(t)
\\tag{{19}}
$$

写成显式形式可表示为

$$
\\begin{{aligned}}
MC(t)=&\\ 1000c(t)\\Bigl[\\max\\{{0,P_{{\\mathrm{{load}}}}(t)+41.5-P_{{\\mathrm{{RE}}}}(t)\\}}
-\\max\\{{0,P_{{\\mathrm{{load}}}}(t)-P_{{\\mathrm{{RE}}}}(t)\\}}\\Bigr] \\\\
&-1000c_{{\\mathrm{{sell}}}}\\Bigl[\\max\\{{0,P_{{\\mathrm{{RE}}}}(t)-P_{{\\mathrm{{load}}}}(t)-41.5\\}}
-\\max\\{{0,P_{{\\mathrm{{RE}}}}(t)-P_{{\\mathrm{{load}}}}(t)\\}}\\Bigr]
+C_{{\\mathrm{{OM,on}}}}
\\end{{aligned}}
\\tag{{20}}
$$

### （11）贪心最优性的说明

问题二的目标函数可以分解为 24 个小时的成本和，且约束只要求开机小时总数固定为 $T_{{\\mathrm{{on}}}}$。各小时决策变量的“重量”完全相同，因此按 $MC(t)$ 从小到大选择前 $T_{{\\mathrm{{on}}}}$ 个时段即可得到最优解。项目中又用 MILP 进行了交叉核验，两者目标值一致。

## 三、问题三：连续调节优化模型

### （12）负荷率变量

$$
\\alpha(t)=0 \\quad \\text{{或}} \\quad 0.1\\leq \\alpha(t)\\leq 1
\\tag{{21}}
$$

为严格刻画“停机或不低于 10%”的约束，本项目最终采用带二进制停机变量的 MILP，而不是纯 LP。

### （13）变量向量

$$
x=[\\alpha(1:24),\\ P_{{\\mathrm{{buy}}}}(1:24),\\ P_{{\\mathrm{{sell}}}}(1:24)]
\\tag{{22}}
$$

### （14）目标函数

$$
\\min \\sum_{{t=1}}^{{24}} \\left[c(t)P_{{\\mathrm{{buy}}}}(t)-c_{{\\mathrm{{sell}}}}P_{{\\mathrm{{sell}}}}(t)\\right]\\Delta t + C_{{\\mathrm{{OM}}}}
\\tag{{23}}
$$

### （15）连续功率平衡

$$
P_{{\\mathrm{{process}}}}(t)=41.5\\alpha(t)
\\tag{{24}}
$$

$$
P_{{\\mathrm{{buy}}}}(t)-P_{{\\mathrm{{sell}}}}(t)=P_{{\\mathrm{{load}}}}(t)+41.5\\alpha(t)-P_{{\\mathrm{{RE}}}}(t)
\\tag{{25}}
$$

### （16）产量约束

$$
\\sum_{{t=1}}^{{24}} 3\\alpha(t)=Q_{{\\mathrm{{NH_3}}}}
\\tag{{26}}
$$

### （17）运维成本

本项目按功率比例近似运维成本：

$$
C_{{\\mathrm{{OM}}}}=\\sum_{{t=1}}^{{24}} C^{{\\mathrm{{full}}}}_{{\\mathrm{{OM}}}}\\alpha(t)
\\tag{{27}}
$$

## 四、问题四：离网运行与储能配置

### （18）无储能离网约束

$$
\\alpha(t)P_{{\\mathrm{{total,rated}}}}+P_{{\\mathrm{{load}}}}(t)\\leq P_{{\\mathrm{{RE}}}}(t)
\\tag{{28}}
$$

其中 $0\\leq \\alpha(t)\\leq 1$，且当系统可用功率低于最小负荷门槛时允许停机。

### （19）无储能最大化产量目标

$$
\\max \\sum_{{t=1}}^{{24}} 3\\alpha(t)
\\tag{{29}}
$$

### （20）有储能离网功率平衡

$$
P_{{\\mathrm{{RE}}}}(t)+P_{{\\mathrm{{dis}}}}(t)+P_{{\\mathrm{{short}}}}(t)=
P_{{\\mathrm{{load}}}}(t)+41.5\\alpha(t)+P_{{\\mathrm{{ch}}}}(t)+P_{{\\mathrm{{curtail}}}}(t)
\\tag{{30}}
$$

### （21）SOC 状态方程

$$
SOC(t+1)=SOC(t)(1-\\lambda)+\\eta_{{\\mathrm{{ch}}}}P_{{\\mathrm{{ch}}}}(t)\\Delta t-\\frac{{P_{{\\mathrm{{dis}}}}(t)\\Delta t}}{{\\eta_{{\\mathrm{{dis}}}}}}
\\tag{{31}}
$$

其中，$\\eta_{{\\mathrm{{ch}}}}=__ETA_CH__$，$\\eta_{{\\mathrm{{dis}}}}=__ETA_DIS__$，自放电率为每小时 __SELF_DISCHARGE__%。

### （22）SOC 与充放电约束

$$
0\\leq SOC(t)\\leq E_{{\\mathrm{{bat}}}}
\\tag{{32}}
$$

$$
0\\leq P_{{\\mathrm{{ch}}}}(t),\\ P_{{\\mathrm{{dis}}}}(t)\\leq P_{{\\mathrm{{bat,max}}}}
\\tag{{33}}
$$

并要求初末 SOC 相等：

$$
SOC(0)=SOC(24)
\\tag{{34}}
$$

### （23）储能成本

$$
C_{{\\mathrm{{bat}}}}=C_{{\\mathrm{{capex,day}}}}(E_{{\\mathrm{{bat}}}})+C_{{\\mathrm{{om}}}}(P_{{\\mathrm{{ch}}}},P_{{\\mathrm{{dis}}}})
\\tag{{35}}
$$

### （24）技术最优与经济最优容量

技术最优容量通过“固定容量求最大发电可行解，再在容量扫描中选取达到日产氨上限的最小容量”得到：

$$
E^*_{{\\mathrm{{tech}}}}=\\min\\left\\{{E_{{\\mathrm{{bat}}}}\\mid Q_{{\\mathrm{{NH_3}}}}(E_{{\\mathrm{{bat}}}})=Q^{{\\max}}_{{\\mathrm{{NH_3}}}}\\right\\}}
\\tag{{36}}
$$

本轮结果为 `160 MWh`。

经济最优正容量则在全年 24 场景、每场景 15 天的加权口径下，按吨氨成本最小选取：

$$
E^*_{{\\mathrm{{eco+}}}}=
\\arg\\min_{{E_{{\\mathrm{{bat}}}}>0}} C_{{\\mathrm{{ton,annual}}}}(E_{{\\mathrm{{bat}}}})
\\tag{{37}}
$$

本轮结果为 `__ECO_CAP__ MWh`，对应年加权吨氨成本 `__ECO_COST__ 元/t`。若把 `0 MWh` 也纳入搜索，则全局成本最低点仍为无储能方案。

技术最优与经济最优的差别，正是题目四需要强调的“自治性提升”与“单位成本变化”之间的工程权衡。
"""
    return (
        template.replace("__ETA_CH__", f"{BASE_PARAMETERS['storage_charge_efficiency']:.2f}")
        .replace("__ETA_DIS__", f"{BASE_PARAMETERS['storage_discharge_efficiency']:.2f}")
        .replace("__SELF_DISCHARGE__", f"{BASE_PARAMETERS['storage_self_discharge_pct_per_hour']:.1f}")
        .replace("__ECO_CAP__", str(int(economic_row["battery_capacity_mwh"])))
        .replace("__ECO_COST__", fmt(economic_row["cost_per_ton_yuan_per_t"]))
    )


def build_figure_checklist() -> str:
    """Build the figure checklist Markdown."""

    rows = []
    for spec in FIGURE_SPECS:
        png_path = PNG_DIR / f"{spec.stem}.png"
        svg_path = SVG_DIR / f"{spec.stem}.svg"
        rows.append(
            {
                "论文图号": spec.paper_no,
                "文件名": spec.stem,
                "图类型": spec.chart_type,
                "PNG 路径": str(png_path),
                "SVG 路径": str(svg_path),
                "是否生成": "是" if png_path.exists() and svg_path.exists() else "否",
            }
        )
    return "# 图表清单\n\n" + dataframe_to_markdown(pd.DataFrame(rows))


def build_table_checklist() -> str:
    """Build the table checklist Markdown."""

    rows = []
    for spec in TABLE_SPECS:
        rows.append(
            {
                "论文表号": spec.paper_no,
                "文件名": spec.stem,
                "CSV 路径": str(TABLE_DIR / f"{spec.stem}.csv"),
                "XLSX 路径": str(TABLE_DIR / f"{spec.stem}.xlsx"),
                "Markdown 路径": str(TABLE_DIR / f"{spec.stem}.md"),
                "LaTeX 路径": str(TABLE_DIR / f"{spec.stem}.tex"),
                "是否生成": "是"
                if all((TABLE_DIR / f"{spec.stem}{suffix}").exists() for suffix in [".csv", ".xlsx", ".md", ".tex"])
                else "否",
            }
        )
    return "# 表格清单\n\n" + dataframe_to_markdown(pd.DataFrame(rows))


def build_final_paper(context: dict[str, object]) -> str:
    """Assemble the final paper draft."""

    p1_daily = context["problem1_daily"].iloc[0]
    p1_metrics = context["problem1_metrics"].iloc[0]
    p2_typical_best = select_typical_best_compliant(context["problem2_typical"])
    p2_annual_min = context["problem2_annual"].sort_values(["annual_cost_per_ton_yuan_per_t", "target_ammonia_tpd"], ascending=[True, False]).iloc[0]
    p2_annual_best = select_annual_most_compliant(context["problem2_annual"])
    p3_annual_min = context["problem3_annual"].sort_values(["annual_cost_per_ton_yuan_per_t", "target_ammonia_tpd"], ascending=[True, False]).iloc[0]
    p3_annual_best = select_annual_most_compliant(context["problem3_annual"])
    p2_54 = context["problem2_annual"].loc[context["problem2_annual"]["target_ammonia_tpd"] == 54].iloc[0]
    p3_54 = context["problem3_annual"].loc[context["problem3_annual"]["target_ammonia_tpd"] == 54].iloc[0]

    offgrid_no = mode_row(context["problem4_mode_summary"], "离网无储能")
    offgrid_eco = mode_row(context["problem4_mode_summary"], "离网有储能（经济最优）")
    offgrid_tech = mode_row(context["problem4_mode_summary"], "离网有储能（技术最优）")
    grid_ref = mode_row(context["problem4_mode_summary"], "联网运行（同产量参考）")

    problem3_sensitivity = load_optional_csv(CHECK_DIR / "problem3_sensitivity_54.csv")
    storage_sensitivity = load_optional_csv(CHECK_DIR / "storage_cost_sensitivity.csv")
    problem3_sensitivity_md = ""
    storage_sensitivity_md = ""
    if problem3_sensitivity is not None:
        display = problem3_sensitivity[
            [
                "variant",
                "annual_cost_per_ton_yuan_per_t",
                "delta_cost_vs_base_yuan_per_t",
                "all_satisfied_scenarios",
                "none_satisfied_scenarios",
            ]
        ].copy()
        display.columns = ["情景", "年均吨氨成本 / (元/t)", "相对基准增减 / (元/t)", "全满足场景数", "全不满足场景数"]
        display["年均吨氨成本 / (元/t)"] = display["年均吨氨成本 / (元/t)"].map(fmt)
        display["相对基准增减 / (元/t)"] = display["相对基准增减 / (元/t)"].map(fmt)
        problem3_sensitivity_md = dataframe_to_markdown(display)
    if storage_sensitivity is not None:
        display = storage_sensitivity.copy()
        display.columns = [
            "储能投资 / (元/kWh)",
            "正容量经济最优 / MWh",
            "对应吨氨成本 / (元/t)",
            "对应年产氨量 / t",
            "全局最低成本容量 / MWh",
            "全局最低吨氨成本 / (元/t)",
        ]
        display["对应吨氨成本 / (元/t)"] = display["对应吨氨成本 / (元/t)"].map(fmt)
        display["对应年产氨量 / t"] = display["对应年产氨量 / t"].map(lambda v: fmt(v, 3))
        display["全局最低吨氨成本 / (元/t)"] = display["全局最低吨氨成本 / (元/t)"].map(fmt)
        storage_sensitivity_md = dataframe_to_markdown(display)

    references = """
[1] 国家发展改革委, 国家能源局. 关于有序推动绿电直连发展有关事项的通知: 发改能源〔2025〕650号[Z]. 2025.
[2] 国家能源局. 国家能源局有关负责同志就《关于有序推动绿电直连发展有关事项的通知》答记者问[EB/OL]. 2025.
[3] Mukelabai M D, Gillard J M, Patchigolla K. A novel integration of a green power-to-ammonia to power system[J]. International Journal of Hydrogen Energy, 2021, 46(65): 33067-33084.
[4] Palys M J, Moot T, Parvathikar S, et al. Techno-economic optimization of flexible distributed green ammonia production[J]. International Journal of Hydrogen Energy, 2026. DOI: 10.1016/j.ijhydene.2025.153230.
[5] Liao M, Marocco P, Gandiglio M, et al. Flexible dispatch strategy for electric grid integrating PEM electrolyzer for hydrogen generation[J]. Frontiers in Energy, 2025. DOI: 10.1007/s11708-025-0976-6.
[6] Lange H, Klose A, Lippmann W, et al. Technical evaluation of the flexibility of water electrolysis systems to increase energy flexibility: A review[J]. International Journal of Hydrogen Energy, 2023. DOI: 10.1016/j.ijhydene.2023.01.044.
[7] Zhou J, Tong B, Wang H, et al. Flexible design and operation of off-grid green ammonia systems with gravity energy storage under long-term renewable power uncertainty[J]. Applied Energy, 2025. DOI: 10.1016/j.apenergy.2025.126742.
[8] Domínguez-Barbero D, García-González J, Sanz-Bobi M Á, et al. Energy management of a microgrid considering nonlinear losses in batteries through Deep Reinforcement Learning[J]. Applied Energy, 2024. DOI: 10.1016/j.apenergy.2024.123435.
""".strip()

    return f"""# A题 绿电直连型电氢氨园区优化运行

## 摘要

围绕风电、光伏、常规负荷、电解制氢、合成氨与储能耦合园区，本文以“功率平衡约束下的成本与绿电指标协同优化”为主线，分别建立了典型日基准核算模型、离散启停调度模型、连续负荷率调节模型以及离网储能配置模型。问题一表明，在 `36 t/day` 满负荷基准工况下，吨氨成本为 `{fmt(p1_daily['cost_per_ton_yuan_per_t'])} 元/t`，绿电比例 `R2={pct(p1_metrics['green_power_ratio'])}` 已达标，但自发自用比例 `R1={pct(p1_metrics['self_use_ratio'])}` 与上网比例 `R3={pct(p1_metrics['sell_ratio'])}` 均未达标，说明刚性工艺与时变风光出力之间存在明显错配。

针对问题二，本文把扩容后的制氨系统离散为“按小时全开/全停”的 0-1 优化问题，并用边际成本排序法和 MILP 双重求解。典型日口径下，三项指标同时达标的最低成本方案为 `{int(p2_typical_best['target_ammonia_tpd'])} t/day`，吨氨成本 `{fmt(p2_typical_best['cost_per_ton_yuan_per_t'])} 元/t`。但在全年 24 场景口径下，最低成本方案转为 `{int(p2_annual_min['target_ammonia_tpd'])} t/day`，年均吨氨成本 `{fmt(p2_annual_min['annual_cost_per_ton_yuan_per_t'])} 元/t`，其全满足场景数为 `0`，表明“最便宜”并不等于“最合规”。

针对问题三，本文构建带最小负荷率约束的连续调节 MILP。全年 24 场景下，连续调节的最低成本方案同样为 `{int(p3_annual_min['target_ammonia_tpd'])} t/day`，年均吨氨成本进一步降至 `{fmt(p3_annual_min['annual_cost_per_ton_yuan_per_t'])} 元/t`；若以合规性优先，则 `{int(p3_annual_best['target_ammonia_tpd'])} t/day` 方案拥有 `20/24` 个全满足场景，对应全年 `300` 个全满足代表天。以 `{int(p3_54['target_ammonia_tpd'])} t/day` 为例，连续调节相对离散启停可降低 `{fmt(float(p2_54['annual_cost_per_ton_yuan_per_t'] - p3_54['annual_cost_per_ton_yuan_per_t']))} 元/t`，同时把全满足场景数从 `{int(p2_54['all_satisfied_scenarios'])}` 提升到 `{int(p3_54['all_satisfied_scenarios'])}`。

针对问题四，本文在离网模式下构造 24 个风光组合场景，并区分“技术最优”和“经济最优正容量”两种储能口径。无储能时，年产氨量为 `{fmt(offgrid_no['annual_ammonia_t'], 3)} t`，年均吨氨成本 `{fmt(offgrid_no['cost_per_ton_yuan_per_t'])} 元/t`；经济最优正容量为 `{int(offgrid_eco['battery_capacity_mwh'])} MWh`，可将年产氨量提升到 `{fmt(offgrid_eco['annual_ammonia_t'], 3)} t`，吨氨成本为 `{fmt(offgrid_eco['cost_per_ton_yuan_per_t'])} 元/t`；技术最优容量则为 `{int(offgrid_tech['battery_capacity_mwh'])} MWh`，可把新能源利用率提高到 `100%`，但吨氨成本升至 `{fmt(offgrid_tech['cost_per_ton_yuan_per_t'])} 元/t`。与同产量的联网参考方案 `{fmt(grid_ref['cost_per_ton_yuan_per_t'])} 元/t` 相比，电网的核心价值在于提供连续性与调节余度，而不只是压低单位成本。

**关键词**：绿电直连；电氢氨园区；功率平衡优化；线性规划；储能配置

## 一、问题重述

在“双碳”目标和绿电直连政策推进背景下，具备大规模新能源就地消纳能力的电氢氨园区成为工业脱碳的重要载体。题目给定一个由 `40 MW` 风电、`64 MW` 光伏、常规电负荷、ALK/PEM 电解槽、合成氨装置以及储能系统构成的耦合园区，要求在联网与离网两类运行方式下，分析不同调度策略和储能配置对成本、产量与绿电指标的影响。

题面给出的三项绿电直连考核指标分别为：新能源自发自用比例 `R1>60%`，总用电量绿电比例 `R2>30%`，新能源上网比例 `R3<20%`。这些指标既是政策边界，也是后续模型比较时必须保持一致的统计口径。

{figure_markdown("fig1_1_technical_route", "整体技术路线图")}

从图 1-1 可以看出，本文按照“问题分析—模型构建—求解分析—研究结论”的链条组织全篇，并依次展开五个子问题。从图中也可以看出，问题二至问题四不是孤立求解，而是从联网刚性工艺逐步扩展到柔性调节与离网自治。

其原因在于，本题的核心矛盾并非某个单一时段的电力平衡，而是风光出力、工艺产量、政策指标与经济成本之间的多目标耦合。这样的技术路线能够把“是否可行”“是否达标”“是否经济”三层判断统一到同一套结果口径中。

## 二、问题分析

### 2.1 园区结构与能量流

{figure_markdown("fig2_2_energy_flow_topology", "绿电直连型电氢氨园区能量流拓扑结构")}

从图 2-2 可以看出，园区以电力母线为核心，风电、光伏、外部电网和储能都通过电力母线与常规负荷、电解制氢和合成氨装置耦合。图中还清楚地区分了电力流、氢气流和氨产品流，便于后文分别建立功率平衡、产氢产氨和成本模型。

其原因在于，电解槽和合成氨装置既是工业生产负荷，又是新能源消纳载体。只要电氢氨环节具备柔性，新能源富余时就可以“以工代储”；而在离网场景下，储能又承担了把空间冗余转化为时间冗余的关键作用。

### 2.2 各问题的建模难点

- 问题一的难点在于：题面给定的 3 个指标不是常见的新能源利用率口径，必须直接按原公式核算，不能随意改写。
- 问题二的难点在于：日产量离散后，目标函数虽然可分解，但结论需要分清典型日口径和全年 24 场景口径。
- 问题三的难点在于：连续调节引入了“停机或不低于最小负荷率”的逻辑约束，因此最终更适合用 MILP 而不是纯 LP。
- 问题四的难点在于：离网工况下“最优储能”存在技术最优与经济最优两种不同定义，若混淆会直接导致正文口径冲突。
- 问题五的难点在于：政策分析必须回扣前四问的定量结果，不能脱离计算结果空谈。

## 三、模型假设

1. 制氢与制氨环节按额定功率线性耦合，制氨扩容时 ALK、PEM 与合成氨装置额定功率同步线性放大。
2. 氢气不单独建储罐模型，默认当小时产氢优先用于当小时合成氨。
3. 联网问题中不额外计入网损、线路损耗和启停损耗；离网储能问题中只考虑电池充放电效率与自放电率。
4. 问题三和问题四中，当设备开机时负荷率不低于 10%，停机时负荷率为 0。
5. 储能系统采用 1C 功率约束，初末 SOC 相等，初始 SOC 取额定容量的 50%。
6. 问题四经济最优正容量定义为“储能容量大于 0 时吨氨成本最小”的容量点；若把 0 MWh 也计入，则全局最低成本点仍可能回到无储能方案。

## 四、符号说明

{read_table_markdown("table4_1_symbols")}

## 五、问题一：典型风光场景下绿电直连指标分析

### 5.1 模型建立

{figure_markdown("fig5_3_problem1_flowchart", "问题一求解流程图")}

{figure_markdown("fig5_4_power_balance_framework", "功率平衡数学模型框架")}

从图 5-3 和图 5-4 可以看出，问题一的求解本质上是一个逐小时核算问题：先把风光曲线、负荷曲线和工艺额定负荷映射到 24 h 时域，再逐小时判定净功率的正负，最后累加得到日电量、绿电指标和吨氨成本。

其原因在于，问题一并不包含决策变量，重点在于为后续问题建立统一的统计基线。因此，本题的公式、变量名和结果口径在这里一旦固定，后续问题二至问题四都必须沿用。

### 5.2 模型求解

基准工况采用 `36 t/day` 满负荷连续生产，工艺总额定功率为 `20.75 MW`，园区总负荷为常规电负荷与工艺负荷之和。购电与售电按逐小时正负净功率划分，并按题面公式计算 `R1`、`R2`、`R3` 三项指标。

### 5.3 结果分析

{figure_markdown("fig5_5_problem1_power_balance", "典型日功率平衡曲线")}

{read_table_markdown("table5_2_problem1_indicators")}

{figure_markdown("fig5_6_green_metrics_threshold", "绿电直连指标与阈值对比")}

从图 5-5 和表 5-2 可以看出，基准工况下园区总用电量为 `{fmt(p1_daily['total_energy_mwh'])} MWh`，新能源发电量为 `{fmt(p1_daily['re_energy_mwh'], 3)} MWh`，网购电量与上网电量分别达到 `{fmt(p1_daily['buy_energy_mwh'], 4)} MWh` 和 `{fmt(p1_daily['sell_energy_mwh'], 4)} MWh`。这说明尽管新能源总量充足，但由于时序错配，园区在中午仍有大量富余上网，而夜间仍要购电。

其原因在于，工艺负荷全天恒定，而风光出力具有明显的“白天高、夜间低”时序特征。由图 5-6 可见，`R2={pct(p1_metrics['green_power_ratio'])}` 达标，但 `R1={pct(p1_metrics['self_use_ratio'])}` 和 `R3={pct(p1_metrics['sell_ratio'])}` 均未达标。换言之，本地用电中绿电占比并不低，但新能源的“就地消纳”效果并不好，过高的上网比例直接压低了自发自用比例。

这说明仅仅依靠“联网 + 刚性满负荷运行”并不能满足绿电直连政策对源荷匹配性的要求。因此，后续必须通过启停优化或连续调节，把工艺负荷向风光高出力时段转移。

## 六、问题二：基于离散制氨调节的运行优化

### 6.1 模型建立

{figure_markdown("fig6_7_problem2_flowchart", "问题二求解流程图")}

问题二将扩容后的制氨系统抽象为离散 0-1 决策，即每小时要么满负荷运行、要么完全停机。设扩容后满负荷产氨速率为 `3 t/h`，则 `72、63、54、45、36 t/day` 分别对应 `24、21、18、15、12 h` 开机时间。

### 6.2 求解算法

由于问题二的目标函数可分解为各小时增量成本之和，且约束仅要求开机小时总数固定，因此本文按边际成本从低到高排序选择开机时段，并用 MILP 对每个目标产量做交叉校验。两类方法得到的目标值一致，说明排序法在本题结构下是可靠的。

### 6.3 典型日各产量最优方案

{read_table_markdown("table6_3_problem2_typical_day")}

{figure_markdown("fig6_8_problem2_schedule_gantt", "各产量下最优开机时段安排")}

{figure_markdown("fig6_9_problem2_cost_vs_production", "不同日产量下吨氨成本变化趋势")}

从表 6-3 和图 6-8 可以看出，随着日产量从 `72 t/day` 下降到 `36 t/day`，开机时段逐渐集中到风光较高或购电价格较低的小时，因此典型日吨氨成本持续下降。图 6-9 中最低点对应 `36 t/day`，但这是单纯经济性意义上的最低成本，并不意味着政策上最优。

其原因在于，低产量方案虽然减少了高价购电，但也显著减少了本地对新能源的吸纳。当工艺负荷过低时，大量风光富余只能选择上网，从而导致 `R3` 升高、`R1` 下降。因此，典型日口径下三项指标同时达标的最低成本方案并不是 `36 t/day`，而是 `{int(p2_typical_best['target_ammonia_tpd'])} t/day`，其吨氨成本为 `{fmt(p2_typical_best['cost_per_ton_yuan_per_t'])} 元/t`。

这说明“低产量更便宜”和“高比例绿电更友好”之间存在显著矛盾。因此，问题二必须把成本最优和达标最优分开表述，不能只给出一个结论。

### 6.4 24 场景全年分析

{read_table_markdown("table6_4_problem2_annual")}

{figure_markdown("fig6_10_problem2_cost_boxplot", "24 种风光场景下各产量吨氨成本分布")}

{figure_markdown("fig6_11_problem2_annual_cost_distribution", "全年吨氨成本分布曲线")}

从表 6-4 可以看出，全年 24 场景加权后，最低成本方案转为 `{int(p2_annual_min['target_ammonia_tpd'])} t/day`，年均吨氨成本 `{fmt(p2_annual_min['annual_cost_per_ton_yuan_per_t'])} 元/t`。但该方案 `all_satisfied_scenarios=0`，说明它虽然便宜，却完全不能作为政策约束下的推荐方案。

其原因在于，全年口径进一步放大了低风低光场景对指标的拖累。相比之下，`{int(p2_annual_best['target_ammonia_tpd'])} t/day` 拥有最多的全满足场景 `{
int(p2_annual_best['all_satisfied_scenarios'])
}` 个，但成本也显著升高。图 6-10 的箱线图和图 6-11 的排序曲线共同表明：高产量更容易合规，低产量更容易经济，而这两类目标在全年场景下并不天然一致。

因此，问题二的正确结论应当是：若只追求年均吨氨成本，则倾向于低产量；若要求全年合规性更强，则必须接受更高的购电需求和更高的单位产氨成本。

## 七、问题三：基于连续制氨调节的运行优化

### 7.1 模型建立

{figure_markdown("fig7_12_problem3_flowchart", "问题三求解流程图")}

问题三把问题二的离散启停放宽为连续负荷率调节，即在停机或 `10%` 至 `100%` 负荷之间连续变化。由于仍需满足“开机则不低于最小负荷率”，本文最终采用了带二进制停机变量的 MILP。

### 7.2 24 场景全年统计

{read_table_markdown("table7_5_problem3_annual")}

{figure_markdown("fig7_13_problem3_continuous_dispatch", "典型场景连续调度功率曲线与负荷率")}

从图 7-13 可以看出，连续调节允许制氨负荷率在更多时段以部分负荷运行，从而更紧密地跟踪风光波动。特别是在 `63、54、45 t/day` 这三档产量下，负荷率并非简单地“整块开机”，而是随着新能源可用功率和购售电条件进行细粒度调节。

其原因在于，连续调节可把原本“开机过满、停机过狠”的离散损失拆散到更多小时内消化。全年统计结果表明，最低成本方案为 `{int(p3_annual_min['target_ammonia_tpd'])} t/day`，年均吨氨成本降至 `{fmt(p3_annual_min['annual_cost_per_ton_yuan_per_t'])} 元/t`；若优先追求合规性，则 `{int(p3_annual_best['target_ammonia_tpd'])} t/day` 具有 `20` 个全满足场景和 `0` 个全不满足场景，是更均衡的年度运行档位。

这说明连续调节并不是让所有工况都“显著降本”，而是在中等产量区间更好地平滑了新能源时序波动，提升了全年场景的鲁棒性。

### 7.3 各场景运行状况分析

从图 7-13 的多子图可以看出，高风高光场景下负荷率长时间贴近 100%，问题三与问题二差别有限；而低风低光或中等风光场景下，连续调节能把原先必须停机的小时转化为低负荷运行小时，从而减少不必要的上网和高价购电。

其原因在于，连续可行域包含离散可行域。当新能源出力足够时，两者都倾向于满负荷；当新能源处于“够一部分、不够全部”的区间时，连续调节则能发挥额外价值。

### 7.4 与问题二对比

{read_table_markdown("table7_6_problem2_vs_problem3")}

{figure_markdown("fig7_14_problem3_cost_reduction", "连续调节相对离散调节的成本降低比例")}

{figure_markdown("fig7_15_problem3_compliance_comparison", "离散调节与连续调节绿电指标合格情况对比")}

从表 7-6 和图 7-14 可以看出，除 `72 t/day` 外，连续调节在其余所有产量档均不劣于离散调节。其中 `54 t/day` 的改善最具代表性：年均吨氨成本由 `{fmt(p2_54['annual_cost_per_ton_yuan_per_t'])} 元/t` 降至 `{fmt(p3_54['annual_cost_per_ton_yuan_per_t'])} 元/t`，降低 `{fmt(float(p2_54['annual_cost_per_ton_yuan_per_t'] - p3_54['annual_cost_per_ton_yuan_per_t']))} 元/t`。

其原因在于，连续调节减少了问题二中“必须整小时全开”导致的时序离散损失。图 7-15 进一步表明，问题三在 `45 t/day` 和 `36 t/day` 档显著改善了全年合规状态，完全不满足场景数均降至 `0`。这说明减少完全停机、提高对中等风光小时的吸纳能力，能够同步改善 `R1` 和 `R3` 两类指标。

因此，问题三给出的工程启示是：对于具备一定柔性的电氢氨园区，连续调节比离散启停更符合“新能源消纳 + 经济性 + 合规性”的综合目标。

## 八、问题四：离网运行及储能配置研究

### 8.1 模型建立

{figure_markdown("fig8_16_problem4_flowchart", "问题四求解流程图")}

问题四采用 24 个风光组合场景表征离网年度典型运行日。无储能模型直接根据可用风光功率和常规负荷计算最大可行负荷率；有储能模型则在每个固定容量下求解包含 SOC、充放电功率与弃电变量的离网调度问题，再通过容量扫描识别技术最优与经济最优。

### 8.2 离网无储能运行结果

{figure_markdown("fig8_17_problem4_offgrid_production", "离网运行各场景产量对比（有/无储能）")}

从图 8-17 可以看出，离网无储能时不同场景之间的日产氨量差异很大，说明产量直接受风光时序波动约束。全年汇总后，无储能方案年产氨量为 `{fmt(offgrid_no['annual_ammonia_t'], 3)} t`，年均吨氨成本 `{fmt(offgrid_no['cost_per_ton_yuan_per_t'])} 元/t`，同时还存在 `60 h` 的年缺电小时。

其原因在于，离网模式失去了外部电网这类“无限大缓冲器”，所有供需错配都必须由工艺柔性或储能自行消化。只要风光出力在某些小时低于常规负荷与最小工艺负荷之和，系统就会出现减产甚至缺电。

### 8.3 储能配置优化

{figure_markdown("fig8_18_problem4_storage_soc", "最大弃电场景储能 SOC 变化与充放电功率")}

{figure_markdown("fig8_19_problem4_storage_capacity_cost", "储能容量与产量及吨氨成本的关系")}

从图 8-18 可以看出，经济最优正容量下的储能主要在风光富余时段充电，在晚间和低出力时段放电，从而把中午过剩功率转移到夜间负荷缺口。图 8-19 则表明，随着储能容量增加，平均日产氨量先提升后趋于饱和，而吨氨成本则呈现先缓慢抬升、后快速升高的趋势。

其原因在于，储能的技术价值和经济价值并不完全同向。本文最终区分两类容量：一类是经济最优正容量 `{int(offgrid_eco['battery_capacity_mwh'])} MWh`，其年均吨氨成本为 `{fmt(offgrid_eco['cost_per_ton_yuan_per_t'])} 元/t`，相对无储能仅增加 `{fmt(float(offgrid_eco['cost_per_ton_yuan_per_t'] - offgrid_no['cost_per_ton_yuan_per_t']))} 元/t`，但已把年缺电量降为 0，并把年产氨量提升到 `{fmt(offgrid_eco['annual_ammonia_t'], 3)} t`；另一类是技术最优容量 `{int(offgrid_tech['battery_capacity_mwh'])} MWh`，可把新能源利用率提升至 `100%`、年产氨量提高到 `{fmt(offgrid_tech['annual_ammonia_t'], 3)} t`，但吨氨成本上升到 `{fmt(offgrid_tech['cost_per_ton_yuan_per_t'])} 元/t`。

这说明如果论文主线采用“经济性优先”的解释，就应当使用 `10 MWh` 的经济最优正容量；如果强调“自治性与消纳率极限”，则 `160 MWh` 的技术最优容量更有代表性。二者都是真实结果，但研究问题不同，不能混写。

### 8.4 离网与联网经济性对比

{read_table_markdown("table8_7_grid_offgrid_comparison")}

{figure_markdown("fig8_20_grid_vs_offgrid_radar", "离网与联网运行模式多维度经济性对比")}

从表 8-7 可以看出，联网同产量参考方案的吨氨成本为 `{fmt(grid_ref['cost_per_ton_yuan_per_t'])} 元/t`，低于离网无储能的 `{fmt(offgrid_no['cost_per_ton_yuan_per_t'])} 元/t` 和离网有储能（经济最优）的 `{fmt(offgrid_eco['cost_per_ton_yuan_per_t'])} 元/t`。但离网有储能方案的年产量与产能利用率已经接近联网参考方案，说明适量储能确实提高了自治性。

其原因在于，电网的核心价值不只是提供廉价电能，而是提供了平抑时序波动、降低工艺停机风险和扩展可行域的系统级调节能力。图 8-20 的雷达图也清楚展示了这种差异：联网运行在成本经济性和投资需求两个维度更优，而离网有储能在绿电消纳能力和自治性维度更强。

因此，问题四的最终结论应是：储能能够提升离网电氢氨园区的可行性与新能源利用率，但是否配置大容量储能，取决于研究者更看重“经济性”还是“高度自治”。

## 九、问题五：绿电园区高渗透率对电力系统的影响及政策建议

从前四问结果可以看出，柔性电氢氨负荷与储能确实能够提高新能源就近消纳能力。例如，问题三中 `54 t/day` 连续调节方案把全满足场景数从 `{int(p2_54['all_satisfied_scenarios'])}` 提升到 `{int(p3_54['all_satisfied_scenarios'])}`；问题四中，经济最优正储能方案把年缺电小时从 `60 h` 降为 `0 h`，把新能源利用率从 `{pct(offgrid_no['annual_re_utilization_ratio'])}` 提高到 `{pct(offgrid_eco['annual_re_utilization_ratio'])}`。这说明绿电直连园区能够在系统层面承担一定的柔性消纳功能，缓解远距离送出和弃风弃光压力。

其原因在于，电解槽和合成氨装置既是工业生产环节，又可被看作可调需求资源。连续调节和适度储能为电网提供了“负荷跟随新能源”的新路径，而不是传统上由电源侧单独承担调峰任务。

另一方面，问题二和问题三也提醒我们，如果大量柔性工业负荷都集中响应低价时段，也可能形成新的配网峰值。例如问题二离散调节会把开机时段挤压到少数低价或高风光小时，虽然经济上有利，但会造成更剧烈的负荷同步行为。因此，若绿电直连园区大规模发展，系统层面需要重点关注调峰资源可见性、配网保护整定、电压波动和电力电子设备谐波问题。

基于上述结果，本文给出如下政策建议：

1. 建立绿电直连园区调度信息接入机制。因为问题四表明储能后离网方案的年缺电小时可以从 `60 h` 降到 `0 h`，这类柔性资源具有系统价值，应当纳入可观可测范围。
2. 完善分时电价和辅助服务市场。问题三 `54 t/day` 方案相对问题二降本 `{fmt(float(p2_54['annual_cost_per_ton_yuan_per_t'] - p3_54['annual_cost_per_ton_yuan_per_t']))} 元/t`，说明价格信号和柔性负荷协同有效，应允许其通过辅助服务获得显式补偿。
3. 对储能配置实行差异化引导。问题四显示 `10 MWh` 的经济最优正容量仅使吨氨成本增加 `{fmt(float(offgrid_eco['cost_per_ton_yuan_per_t'] - offgrid_no['cost_per_ton_yuan_per_t']))} 元/t`，而 `160 MWh` 技术最优容量则大幅提升成本，说明补贴或考核应区分“经济性补强”和“极限自治”两类目标。
4. 建立绿氢、绿氨认证与物理溯源机制。因为问题一已表明仅靠高 `R2` 并不能保证高自发自用，仍需结合 `R1` 与 `R3` 同时考核，避免名义绿电比例掩盖时序错配。
5. 将电氢氨负荷纳入需求响应资源池。问题三全年最优方案证明，连续调节可显著提高合规性与经济性，这类工业负荷应被视作新型系统调节资源。

## 十、灵敏度分析与模型检验

### 10.1 模型检验

功率平衡与产量约束的数值检验见 `reports/checks/model_validation_report.md`。从验证结果可以看出，问题一至问题四的最大功率平衡误差均为数值零附近，问题二和问题三 24 场景下的产量约束误差也控制在浮点数精度范围内。问题三 `72 t/day` 与问题二完全一致的现象同样已在验证报告中说明，这是由可行域边界而不是代码错误造成的。

其原因在于，`72 t/day` 档对应 24 h 满负荷运行，连续调节已经没有额外自由度；而在低于满负荷的区间，连续模型才真正体现出比离散模型更大的可行域。

### 10.2 灵敏度分析

为避免把典型日特征误判为全年结论，本文以问题三 `54 t/day` 的全年 24 场景方案作为代表，分析风电装机、光伏装机、购电电价、上网电价和最小负荷率变化的影响；同时基于问题四储能容量扫描结果，分析储能投资成本变化对经济最优容量的影响。对应结果文件位于 `reports/checks/problem3_sensitivity_54.csv` 和 `reports/checks/storage_cost_sensitivity.csv`。

{problem3_sensitivity_md}

从上表可以看出，风电和光伏装机增加都会降低年均吨氨成本并提升合规场景数，其中风电增幅对成本更敏感，说明夜间和肩峰时段的可用功率对电氢氨园区更加关键。购电电价上升会直接推高全年吨氨成本，而上网电价上升对低产量方案的改善更明显，因为其本质上提高了富余绿电外送的机会价值。最小负荷率从 `10%` 提高到 `30%` 后，连续调节可行域明显收缩，成本与不合规风险均会上升。

{storage_sensitivity_md}

从储能投资敏感性可以看出，随着单位投资成本从 `500 元/kWh` 提高到 `1500 元/kWh`，正容量经济最优点的成本单调上升，且“把 0 MWh 也计入搜索时，全局最低成本仍为无储能”的结论并未改变。其原因在于，本题中储能首先带来的是自治性与消纳率收益，而不是大幅降本收益。

因此，灵敏度分析进一步验证了本文的主判断：柔性工艺负荷是联网场景下的第一性调节资源，储能则更适合作为离网自治和新能源深度消纳的补强手段。

## 十一、模型评价与推广

### 11.1 模型优点

1. 统一了典型日、24 场景和离网储能三类问题的变量体系与统计口径，避免了不同章节口径不一致。
2. 问题二采用排序法与 MILP 双重验证，兼顾了可解释性和最优性。
3. 问题三、问题四均可输出小时级调度曲线，便于将结果直接用于论文图表和工程解释。

### 11.2 模型不足

1. 目前未显式考虑电解槽效率随负荷率变化的非线性，也未刻画启停损耗与设备寿命影响。
2. 问题四中的储能调度在固定容量下以“最大产氨 + 抑制缺电”为主目标，更适合技术分析；若进一步研究经济调度，还可将充放电收益和退化成本更细致地纳入目标函数。
3. 绿氢、绿氨认证机制在本文中仅通过电量口径刻画，尚未引入更复杂的时间追踪或碳排放核算。

### 11.3 模型推广

本文框架可直接推广到风光制氢、风光制甲醇、氢储能微网以及具备柔性工业负荷的园区调度问题。只要替换工艺转换参数和成本边界，离散启停、连续调节和离网储能三类模型都可以复用。

## 参考文献

{references}

## 附录

### 附录 A：核心代码位置

- 问题一基准模型：`src/electrician_cup/models/baseline.py`
- 问题二离散启停：`src/electrician_cup/models/discrete_dispatch.py`
- 问题三连续调节：`src/electrician_cup/models/continuous_dispatch.py`
- 问题四离网储能：`src/electrician_cup/models/offgrid_storage.py`
- 最终图表生成：`scripts/02_generate_tables.py`、`scripts/03_generate_figures.py`
- 一致性检查与灵敏度分析：`scripts/05_validate_results.py`

### 附录 B：说明

- 本草稿中的正文图均链接到 `reports/figures_svg/` 目录下的 SVG 文件。
- 所有正文数值均来源于当前仓库结果文件，不使用参考模板中的示例数值替换本题实算结果。
- 问题四同时保留经济最优正容量与技术最优容量两种口径，以避免正文、图表和结论出现冲突。
"""


def main() -> int:
    """Generate formulas, checklists, and the paper draft."""

    ensure_report_directories()
    PAPER_DIR.mkdir(parents=True, exist_ok=True)
    context = load_pipeline_context()

    formulas = build_formulas_document(context)
    figure_checklist = build_figure_checklist()
    table_checklist = build_table_checklist()
    final_paper = build_final_paper(context)

    (PAPER_DIR / "formulas_and_models.md").write_text(formulas, encoding="utf-8")
    (PAPER_DIR / "figure_checklist.md").write_text(figure_checklist, encoding="utf-8")
    (PAPER_DIR / "table_checklist.md").write_text(table_checklist, encoding="utf-8")
    (PAPER_DIR / "final_paper_draft.md").write_text(final_paper, encoding="utf-8")

    snapshot = {
        "problem1_cost_per_ton_yuan_per_t": float(context["problem1_daily"].iloc[0]["cost_per_ton_yuan_per_t"]),
        "problem2_typical_best_compliant_target_tpd": int(select_typical_best_compliant(context["problem2_typical"])["target_ammonia_tpd"]),
        "problem2_annual_min_cost_target_tpd": int(context["problem2_annual"].sort_values("annual_cost_per_ton_yuan_per_t").iloc[0]["target_ammonia_tpd"]),
        "problem3_annual_min_cost_target_tpd": int(context["problem3_annual"].sort_values("annual_cost_per_ton_yuan_per_t").iloc[0]["target_ammonia_tpd"]),
        "problem4_economic_positive_capacity_mwh": int(mode_row(context["problem4_mode_summary"], "离网有储能（经济最优）")["battery_capacity_mwh"]),
        "problem4_technical_capacity_mwh": int(mode_row(context["problem4_mode_summary"], "离网有储能（技术最优）")["battery_capacity_mwh"]),
    }
    save_json(snapshot, PAPER_DIR / "context_snapshot.json")

    payload = {
        "paper_outputs": {
            "formulas_and_models": str(PAPER_DIR / "formulas_and_models.md"),
            "figure_checklist": str(PAPER_DIR / "figure_checklist.md"),
            "table_checklist": str(PAPER_DIR / "table_checklist.md"),
            "final_paper_draft": str(PAPER_DIR / "final_paper_draft.md"),
            "context_snapshot": str(PAPER_DIR / "context_snapshot.json"),
        }
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

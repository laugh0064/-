# 电工杯 A 题建模项目

## 项目名称

2026 年电工杯 A 题：绿电直连型电-氢-氨园区优化运行

## 项目说明

本仓库用于完成电工杯 A 题的工程化建模、求解、结果整理与论文支撑。项目目录独立于原始赛题资料目录创建：

- 原始资料目录：`D:\files\电工杯\2026年电工杯竞赛赛题\A题`
- 代码项目目录：`D:\files\电工杯_A题项目`

项目主线坚持“先传统优化、后深度学习扩展”的建模路线：

1. 先完成数据抽取、清洗与标准化。
2. 用确定性计算、枚举/MILP、连续调节优化、离网储能优化完成问题一至问题四。
3. 在传统优化基线稳定后，再为 DQN、PPO、SAC、TD3 等方法预留环境和数据接口。

## 项目目标

- 复现题目附件中的典型日风光、负荷、电价和设备参数。
- 建立体现电力系统、电氢耦合、绿氨生产和源荷储协同调度专业性的优化模型。
- 输出可直接用于论文写作的 CSV、Excel、图表和文字记录。
- 保留完整日志、假设、公式、结果分析和文献综述。

## 项目结构

```text
电工杯_A题项目/
├── README.md
├── LICENSE
├── .gitignore
├── requirements.txt
├── environment.yml
├── pyproject.toml
├── Makefile
├── configs/
│   ├── base.yaml
│   ├── problem1.yaml
│   ├── problem2.yaml
│   ├── problem3.yaml
│   ├── problem4.yaml
│   └── dl_placeholder.yaml
├── data/
│   ├── raw/
│   │   └── README.md
│   ├── interim/
│   └── processed/
├── docs/
│   ├── 00_project_log.md
│   ├── 01_problem_understanding.md
│   ├── 02_data_description.md
│   ├── 03_model_assumptions.md
│   ├── 04_mathematical_models.md
│   ├── 05_solution_record.md
│   ├── 06_results_analysis.md
│   ├── 07_deep_learning_plan.md
│   ├── 08_literature_review.md
│   └── paper_outline.md
├── notebooks/
├── reports/
│   ├── figures/
│   ├── logs/
│   └── tables/
├── results/
│   ├── problem1/
│   ├── problem2/
│   ├── problem3/
│   ├── problem4/
│   └── comparisons/
├── scripts/
│   ├── extract_data.py
│   ├── run_problem1.py
│   ├── run_problem2.py
│   ├── run_problem3.py
│   ├── run_problem4.py
│   ├── run_all.py
│   └── make_report_assets.py
├── src/
│   └── electrician_cup/
│       ├── constants.py
│       ├── data_loader.py
│       ├── preprocessing.py
│       ├── formulas.py
│       ├── metrics.py
│       ├── cost.py
│       ├── validation.py
│       ├── visualization.py
│       ├── models/
│       └── dl/
└── tests/
```

## 环境安装

### 方式一：pip

```bash
pip install -r requirements.txt
```

### 方式二：Conda

```bash
conda env create -f environment.yml
conda activate electrician-cup
```

## 数据放置方式

原始题目压缩包、PDF 和附件默认不上传到公开仓库。请自行将赛题原始文件放到 `data/raw/`，或直接使用外部源目录运行抽取脚本。

推荐命令：

```bash
python scripts/extract_data.py --source-path "D:\files\电工杯\2026年电工杯竞赛赛题\A题"
```

数据策略说明：

- `data/raw/` 已加入 `.gitignore`
- `data/raw/README.md` 保留放置说明
- 原始 PDF、原始 Excel、原始压缩包默认不入库
- 公开仓库只保留清洗后数据、结果文件、图表和文档

## 一键运行方式

### 逐步运行

```bash
python scripts/extract_data.py --source-path "D:\files\电工杯\2026年电工杯竞赛赛题\A题"
python scripts/run_problem1.py
python scripts/run_problem2.py
python scripts/run_problem3.py
python scripts/run_problem4.py
python scripts/make_report_assets.py
```

### 全流程运行

```bash
python scripts/run_all.py
```

### 测试

```bash
pytest -q
```

### Makefile

```bash
make extract
make p1
make p2
make p3
make p4
make assets
make all
make test
```

## 各问题求解说明

### 问题一：满负荷基准运行

- 方法：确定性逐时功率平衡计算
- 特点：工艺负荷全天满负荷、允许购电与上网、不考虑储能
- 输出：`results/problem1/`、`reports/tables/problem1_summary.xlsx`、2 张功率图

### 问题二：离散启停优化

- 方法：增量成本排序 + PuLP-MILP 交叉校验
- 特点：72 t/day 产能下设备按小时全开或全停
- 输出：5 个目标日产量对应的逐时调度表、汇总表和 3 张对比图

### 问题三：连续调节优化

- 方法：带最小负荷率约束的 MILP
- 特点：`r(t)=0` 或 `0.1 <= r(t) <= 1`
- 输出：5 个目标日产量的连续调节结果、问题二/三对比图和汇总表

### 问题四：离网运行与储能配置

- 方法：24 场景离网分析 + 最大弃电场景储能容量搜索 + 固定容量场景复算
- 特点：严格满足 `P_buy(t)=0`、`P_sell(t)=0`
- 输出：场景汇总、无储能/有储能结果、储能定容表和 4 张对比图

### 深度学习扩展

- 当前仅保留设计文档和占位代码
- 重点预留问题二的 DQN、问题三的 PPO/SAC/TD3、问题四的离网 DRL 环境
- 不作为当前主求解器

## 关键输出文件

### 结果目录

- `results/problem1/hourly_dispatch.csv`
- `results/problem1/daily_summary.csv`
- `results/problem1/green_metrics.csv`
- `results/problem2/summary.csv`
- `results/problem3/summary.csv`
- `results/problem4/scenario_summary.csv`
- `results/problem4/offgrid_without_storage.csv`
- `results/problem4/offgrid_with_storage.csv`
- `results/problem4/storage_sizing.csv`
- `results/comparisons/overall_summary.csv`

### 报告目录

- `reports/figures/`：论文图件，PNG + SVG 双格式
- `reports/tables/problem1_summary.xlsx`
- `reports/tables/overall_comparison.xlsx`
- `reports/tables/overall_summary.md`

### 文档目录

- `docs/00_project_log.md`：全过程日志
- `docs/03_model_assumptions.md`：假设、参数边界与缺失说明
- `docs/04_mathematical_models.md`：公式与模型表达
- `docs/05_solution_record.md`：问题一到问题四详细求解记录
- `docs/06_results_analysis.md`：结果与政策影响分析
- `docs/07_deep_learning_plan.md`：深度学习扩展设计
- `docs/08_literature_review.md`：文献综述
- `docs/paper_outline.md`：论文大纲

## 当前代表性结论

- 问题一在 `36 t/day` 满负荷运行下，吨氨成本为 `4322.34 元/t`，但仅 `R_green` 达标，`R_self` 与 `R_sell` 不达标。
- 问题二中，成本最低的离散方案是 `36 t/day`，但不满足政策指标；满足三项绿电指标的最低成本方案是 `54 t/day`。
- 问题三中，连续调节对 `63/54/45 t/day` 产量档有明显改进，其中 `54 t/day` 的吨氨成本降至 `4528.14 元/t`，自发自用比例提升至 `85.37%`。
- 问题四中，无储能离网代表年产氨量 `9781.56 t`，加装 `160 MWh` 储能后提升至 `10543.21 t`，但年加权吨氨成本由 `4056.31 元/t` 上升到 `4917.20 元/t`。

## GitHub 数据与版权说明

- 当前远程仓库：`git@github.com:laugh0064/-.git`
- 仓库默认公开，因此不提交原始赛题压缩包、PDF、附件原始 Excel
- 若后续确需共享原始数据，应先确认版权和公开权限，再修改 `.gitignore` 与 README 策略
- 严禁提交密钥、Token、账户密码、SSH 私钥等敏感信息

## 后续深度学习扩展计划

- 使用 `dataset_generation.py` 对风电、光伏、负荷和电价做场景增强
- 用传统优化器生成专家样本，支持模仿学习或 offline RL
- 构建离网电-氢-氨-储能强化学习环境，研究在线滚动调度与多场景泛化

## 论文撰写支持说明

本项目已经按论文复现链路组织：

- 题意理解、假设、公式、结果、分析、文献、论文大纲分文件保存
- 所有关键结果均由脚本直接生成，不依赖手工修改 Excel
- 图表和表格命名规范，可直接用于正文、附录和答辩展示
## 2026-05-22 题面一致性修订

- 问题二已严格拆分为：
  - 典型日离散启停优化 `results/problem2/typical_summary.csv`
  - 全年 24 场景离散启停统计 `results/problem2/summary.csv`
- 问题三已按全年 24 场景重新统计，核心结果以 `results/problem3/summary.csv` 为准。
- 问题四的储能配置口径已明确为：
  - 在最大弃电场景下，使日产氨量达到上限的最小储能容量；
  - 当前结果为 `160 MWh`，详见 `results/problem4/storage_sizing.csv` 和 `results/comparisons/problem4_annual_summary.csv`。
- 全流程结果请以 `python scripts/run_all.py` 重新生成的 `results/comparisons/overall_summary.csv` 为最终汇总口径。

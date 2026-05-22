# 项目日志

## 2026-05-22 10:15
### 完成内容
- 确认当前 `D:\files\电工杯` 为赛题资料目录而非代码仓库。
- 确认 A 题原始资料位于 `D:\files\电工杯\2026年电工杯竞赛赛题\A题`。
- 新建独立项目目录 `D:\files\电工杯_A题项目` 并克隆远程空仓库。
- 初始化项目结构、环境文件、文档骨架和基础配置占位。

### 修改文件
- README.md
- LICENSE
- .gitignore
- requirements.txt
- pyproject.toml
- environment.yml
- Makefile
- configs/*
- data/raw/README.md
- docs/*
- src/electrician_cup/*

### 建模决策
- 代码工程与题目资料目录分离，避免污染原始赛题文件。
- 原始 PDF 与原始附件默认不推送到公开仓库。

### 遇到的问题
- 当前资料目录不是 Git 仓库，且需要与代码工程隔离。

### 解决方式
- 采用独立项目目录并直接克隆用户提供的 GitHub 空仓库。

### 下一步计划
- 读取 A 题 PDF 与 8 个附件，建立可复现的数据抽取流程。

## 2026-05-22 10:28
### 完成内容
- 实现 `scripts/extract_data.py`，支持从外部目录复制或从 `data/raw` 直接扫描原始赛题资料。
- 实现 `src/electrician_cup/data_loader.py`、`preprocessing.py`、`validation.py`。
- 将附件 1 至附件 8 解析为标准化 CSV，写入 `data/processed/`。
- 自动生成 `docs/02_data_description.md`、`raw_file_inventory.csv`、`data_quality_summary.csv`。
- 使用 `pypdf` 完成本地题面文本抽取，供后续题意整理使用。
- 新增数据处理测试并通过 `python -m pytest -q`。

### 修改文件
- README.md
- .gitignore
- requirements.txt
- pyproject.toml
- environment.yml
- scripts/extract_data.py
- src/electrician_cup/constants.py
- src/electrician_cup/data_loader.py
- src/electrician_cup/preprocessing.py
- src/electrician_cup/validation.py
- docs/02_data_description.md
- data/processed/*
- tests/conftest.py
- tests/test_data_loader.py

### 建模决策
- 原始 PDF 和 Excel 复制到 `data/raw/A题` 供本地复现，但继续保持 Git 忽略。
- 附件 1 至附件 4 统一标准化为 `hour=0..23` 的 1 小时粒度时间序列。
- 附件 5 至附件 8 采用“结构化整理优先，参数解释后置”的策略，先保留原始文本和值提取结果。

### 遇到的问题
- PowerShell 默认编码导致中文列名和文档预览乱码。
- `pytest` 初始未安装，导致测试命令无法运行。
- 处理清单中原先包含绝对路径，不适合公开仓库。

### 解决方式
- 全部抽取与文档写出统一使用 UTF-8 编码。
- 按项目依赖安装 `pytest`、`pypdf` 等基础库。
- 将清单与 manifest 中的路径改为项目相对路径。

### 下一步计划
- 基于题面正文和附件参数整理问题理解、变量体系和统一假设。

## 2026-05-22 10:36
### 完成内容
- 基于题面 PDF 与附件参数完成 `docs/01_problem_understanding.md`。
- 在 `docs/03_model_assumptions.md` 中统一时间尺度、单位、线性扩容规则、绿电指标口径和成本边界。
- 在 `docs/04_mathematical_models.md` 中登记变量体系和基础关系式。
- 将额定参数、政策阈值和代表天数写入 `configs/base.yaml` 与 `src/electrician_cup/constants.py`。
- 新增 `formulas.py`、`metrics.py` 以及对应测试。

### 修改文件
- configs/base.yaml
- configs/problem2.yaml
- configs/problem3.yaml
- configs/problem4.yaml
- docs/01_problem_understanding.md
- docs/03_model_assumptions.md
- docs/04_mathematical_models.md
- src/electrician_cup/constants.py
- src/electrician_cup/formulas.py
- src/electrician_cup/metrics.py
- tests/test_metrics.py

### 建模决策
- 采用题面与附件一致的线性电-氢-氨转换口径，不提前引入非线性效率曲线。
- 将问题二至问题四的“全年”统一解释为 24 场景 × 15 天 = 360 天代表年。
- 对缺失的 CAPEX 参数和歧义成本单位采取“保留原文、后续单列说明”的策略。

### 遇到的问题
- 附件 6 中合成氨装置投资成本单位存在歧义。
- 电解槽只给出运维和效率，没有直接给出投资成本。

### 解决方式
- 在配置和文档中显式保留原始单位，并将其列为成本边界限制条件。
- 先锁定可直接使用的运行成本参数，为问题一到问题三的基准结果服务。

### 下一步计划
- 实现问题一的满负荷基准运行模型，输出功率曲线、日电量、绿电指标和吨氨成本。

## 2026-05-22 10:46
### 完成内容
- 实现 `src/electrician_cup/models/baseline.py`，完成问题一满负荷基准运行模型。
- 实现 `cost.py`、`visualization.py`，支持运行成本核算和论文图表输出。
- 实现 `scripts/run_problem1.py`，自动生成问题一结果文件、Excel 表和 PNG/SVG 图。
- 新增成本和功率平衡测试，累计 `11` 个测试全部通过。
- 将问题一的建模思路、公式、结果和论文表述写入 `docs/05_solution_record.md`。

### 修改文件
- src/electrician_cup/cost.py
- src/electrician_cup/visualization.py
- src/electrician_cup/models/baseline.py
- scripts/run_problem1.py
- src/electrician_cup/validation.py
- tests/test_cost.py
- tests/test_power_balance.py
- docs/05_solution_record.md
- results/problem1/*
- reports/tables/problem1_summary.xlsx
- reports/figures/problem1_*.png
- reports/figures/problem1_*.svg

### 建模决策
- 问题一采用“运行成本口径”，不纳入缺失或歧义 CAPEX。
- 上网电价按附件 8 的统一值 `0.3779 元/kWh` 处理。
- 风光度电成本按实际发电电量计入，而非仅按自用电量计入。

### 遇到的问题
- 新能源总发电量高于总负荷，但仍会发生购电与上网并存，容易被误判为公式错误。

### 解决方式
- 逐小时显式构造 `P_buy(t)` 与 `P_sell(t)`，并记录功率平衡误差列验证时序一致性。

### 下一步计划
- 实现问题二离散启停模型，先用枚举法精确求解典型场景，再与优化器结果交叉校验。

## 2026-05-22 10:58
### 完成内容
- 实现 `src/electrician_cup/models/discrete_dispatch.py` 和 `scripts/run_problem2.py`。
- 完成典型风光场景下 5 个目标日产量的离散启停优化。
- 同时给出增量成本精确解和 PuLP-MILP 校验解，并处理购售电互斥约束。
- 生成问题二的调度 CSV、汇总表和 3 张论文图。
- 将问题二的模型、结果和解释写入 `docs/05_solution_record.md`。

### 修改文件
- src/electrician_cup/models/discrete_dispatch.py
- scripts/run_problem2.py
- results/problem2/*
- reports/figures/problem2_*.png
- reports/figures/problem2_*.svg
- docs/05_solution_record.md

### 建模决策
- 典型场景下的问题二可分解为按小时独立叠加的线性成本选择问题，因此采用增量成本排序法直接得到全局最优。
- 使用 PuLP 复核时加入购售电互斥二进制变量，避免出现“低价买电高价卖电”的无界套利假象。
- 对出现多重最优解的 `36 t/day` 档，仅要求最优目标值一致，不强行要求开机序列完全相同。

### 遇到的问题
- 初始 MILP 未限制同一时段不能同时购电和售电，导致模型无界。

### 解决方式
- 增加并网方向二进制变量和大 M 约束，强制同一小时只能处于购电或上网状态之一。

### 下一步计划
- 实现问题三连续调节优化模型，并与问题二离散启停结果做系统对比。

## 2026-05-22 11:09
### 完成内容
- 实现 `src/electrician_cup/models/continuous_dispatch.py` 与 `scripts/run_problem3.py`。
- 完成典型场景下 5 个目标日产量的连续调节优化。
- 生成问题三的调度 CSV、汇总表和 3 张对比图。
- 将问题三模型、结果和与问题二的差异写入 `docs/05_solution_record.md`。

### 修改文件
- src/electrician_cup/models/continuous_dispatch.py
- scripts/run_problem3.py
- results/problem3/*
- reports/figures/problem3_*.png
- reports/figures/problem3_*.svg
- docs/05_solution_record.md

### 建模决策
- 采用严格版 MILP：`u(t)` 二进制 + `r(t)` 连续 + 最小负荷率 `10%`。
- 连续调节不再使用离散启停的排序法，而是直接用 MILP 捕捉分段线性边际成本。
- 对购售电依旧施加互斥约束，保持与问题二一致的物理边界。

### 遇到的问题
- 部分目标产量下的最优解会出现极小数值误差，如 `18.00000001` 等效满负荷小时。

### 解决方式
- 保留求解精度用于 CSV 复现，在文档解释中统一按工程近似值表述。

### 下一步计划
- 实现问题四离网运行与储能配置模型，先完成无储能离网场景分析。

## 2026-05-22 11:27
### 完成内容
- 实现 `src/electrician_cup/models/offgrid_storage.py` 与 `scripts/run_problem4.py`。
- 完成 24 个风光组合场景的离网无储能分析。
- 针对最大弃电场景 `W4_P1` 完成储能容量搜索，并选得 `160 MWh` 方案。
- 在固定储能容量下完成 24 场景有储能离网调度。
- 构建并网等产量连续调节参考模型，用于离网/并网经济性对比。
- 生成问题四的场景结果 CSV、储能搜索表和 4 张论文图。
- 将问题四建模假设、结果和解释写入 `docs/03_model_assumptions.md` 与 `docs/05_solution_record.md`。

### 修改文件
- src/electrician_cup/models/offgrid_storage.py
- scripts/run_problem4.py
- results/problem4/*
- reports/figures/problem4_*.png
- reports/figures/problem4_*.svg
- docs/03_model_assumptions.md
- docs/05_solution_record.md

### 建模决策
- 无储能离网场景先满足常规负荷，再利用剩余新能源驱动工艺负荷。
- 储能优化采用“优先消除缺电、再最大化产氨、再降低弃电”的目标权重。
- 储能容量选择标准为：在最大弃电场景中，达到最大日产氨量时取最小容量。
- 并网经济性比较采用“相同场景、相同日产氨量”的连续调节参考模型。

### 遇到的问题
- 储能附件未给出功率容量投资与功率上限，需要补充工程化假设。
- 并网参考子模型初版遗漏了工艺运维常量，运行时报错。

### 解决方式
- 显式引入 1C 假设，并将其写入建模假设文档。
- 修正并网参考子模型常量定义后重新完成整套求解。

### 下一步计划
- 补充深度学习扩展设计、结果分析、论文大纲与文献综述，并做最终汇总与推送准备。

## 2026-05-22 11:35
### 完成内容
- 完成 `docs/07_deep_learning_plan.md` 的深度学习扩展设计。
- 完成 `src/electrician_cup/dl/env_design.md` 环境设计文档。
- 新增场景增强脚本 `dataset_generation.py`。
- 新增 RL 环境与策略占位代码。
- 更新 `configs/dl_placeholder.yaml`。

### 修改文件
- docs/07_deep_learning_plan.md
- configs/dl_placeholder.yaml
- src/electrician_cup/dl/README.md
- src/electrician_cup/dl/env_design.md
- src/electrician_cup/dl/dataset_generation.py
- src/electrician_cup/dl/rl_env_placeholder.py
- src/electrician_cup/dl/policy_placeholder.py

### 建模决策
- 深度学习只作为扩展层，不替代传统优化主流程。
- 优先采用“优化器生成专家样本 + 模仿学习/强化学习”路线。

### 遇到的问题
- 需要在不引入额外重依赖的前提下保留环境和策略接口。

### 解决方式
- 使用纯 Python 占位接口与 dataclass，避免当前阶段引入 gym 或深度学习框架依赖。

### 下一步计划
- 完成结果分析、论文大纲与文献综述，并准备最终汇总脚本。

## 2026-05-22 12:05
### 完成内容
- 新增 `scripts/run_all.py`，打通问题一到问题四的全流程运行入口。
- 新增 `scripts/make_report_assets.py`，生成问题二/三对比、问题四年化汇总和总览表。
- 新增 `src/electrician_cup/models/optimization_utils.py`，补充最小必要的汇总与选择工具函数。
- 补齐 `notebooks/` 下 6 个展示型 notebook 占位文件。
- 完成 `README.md` 扩展版、`docs/08_literature_review.md` 定稿和 `docs/paper_outline.md` 定稿。

### 修改文件
- scripts/run_all.py
- scripts/make_report_assets.py
- src/electrician_cup/models/optimization_utils.py
- notebooks/01_data_check.ipynb
- notebooks/02_problem1_baseline.ipynb
- notebooks/03_problem2_discrete_dispatch.ipynb
- notebooks/04_problem3_continuous_dispatch.ipynb
- notebooks/05_problem4_offgrid_storage.ipynb
- notebooks/06_deep_learning_exploration.ipynb
- README.md
- docs/08_literature_review.md
- docs/paper_outline.md
- Makefile

### 建模决策
- 报告汇总脚本只做结果重组与年化统计，不改动既有模型求解逻辑。
- 文献综述删除了“待正式引用前补全”的占位条目，改为完整可核验文献。
- notebook 仅承担展示与探索角色，核心逻辑仍全部放在 `src/` 与 `scripts/`。

### 遇到的问题
- 原收尾阶段缺少总控脚本和统一对比表，README 也不足以支撑完整复现。
- 部分文献条目此前仍含“待核验”备注，不适合直接进入最终论文材料。

### 解决方式
- 新增 `run_all.py` 与 `make_report_assets.py`，并将汇总表导出为 CSV、Excel 和 Markdown。
- 用可核验的期刊页与官方页面信息替换不完整文献记录。

### 下一步计划
- 运行全流程脚本与测试，检查生成物和 Git 状态，完成阶段提交与最终推送。

## 2026-05-22 12:24
### 完成内容
- 修复 `SVG` 图和 `Excel` 表导出中的非确定性元数据问题。
- 在 `src/electrician_cup/visualization.py` 中固定 `svg.hashsalt` 与导出元数据。
- 在问题一 Excel 导出和总览 Excel 导出中固定工作簿创建时间。
- 连续两次执行 `python scripts/run_all.py`，校验 `PNG/SVG/XLSX` 共 `26` 个文件哈希完全一致。
- 重新执行 `python -m pytest -q`，`11` 个测试全部通过。

### 修改文件
- src/electrician_cup/visualization.py
- src/electrician_cup/models/baseline.py
- scripts/make_report_assets.py
- reports/figures/*.png
- reports/figures/*.svg
- reports/tables/problem1_summary.xlsx
- reports/tables/overall_comparison.xlsx

### 建模决策
- 将“结果可复现”扩展为“数值一致且导出文件字节稳定”，避免图表和 Excel 因时间戳导致重复提交噪声。
- 不改变任何模型目标、约束和求解逻辑，只修正导出层的确定性。

### 遇到的问题
- 首次重跑后，`SVG` 与 `XLSX` 文件因日期元数据和内部随机哈希而发生无意义变动。

### 解决方式
- 固定 `SVG` 的 hash salt 和日期元数据。
- 固定 `Excel` 工作簿的创建时间，并重新导出全部图表与表格。
- 用两轮全流程运行后的文件哈希比对验证导出稳定性。

### 下一步计划
- 提交最终修复，检查工作区并推送到 GitHub 远程仓库。
## 2026-05-22 15:05
### 完成内容
- 按题面重新核对并修正问题二、问题三和问题四的结果口径。
- 问题二改为“典型日子问题 + 全年 24 场景子问题”双层输出。
- 问题三改为全年 24 场景统计，并确认 `72 t/day` 档与问题二一致属于模型必然结果。
- 修正问题四年度统计口径，补充储能选型规则说明，并重跑全部结果。
- 重写结果汇总脚本，生成新的 `problem2_problem3_comparison.csv`、`problem4_annual_summary.csv` 和 `overall_summary.csv`。

### 修改文件
- src/electrician_cup/models/optimization_utils.py
- src/electrician_cup/models/discrete_dispatch.py
- src/electrician_cup/models/continuous_dispatch.py
- src/electrician_cup/models/offgrid_storage.py
- src/electrician_cup/visualization.py
- scripts/make_report_assets.py
- scripts/run_all.py
- docs/03_model_assumptions.md
- docs/05_solution_record.md
- docs/06_results_analysis.md
- docs/paper_outline.md
- README.md
- results/problem2/*
- results/problem3/*
- results/problem4/*
- results/comparisons/*

### 建模决策
- 问题二和问题三的正式比较以全年 24 场景、360 天代表年口径为准。
- 问题四储能配置采用“最大弃电场景下，使日产氨量达到上限的最小储能容量”作为正式口径。
- 对于题面未给出的储能功率投资参数，继续保留 1C 工程化假设，不额外虚构参数。

### 遇到的问题
- 原汇总脚本仍按旧版典型日字段读取问题二、问题三结果。
- 问题四年度汇总中存在缺电小时未年化、负荷满足率加权口径不正确的问题。
- 并行运行问题二和问题三时，问题三会早于问题二读取 `typical_summary.csv`。

### 解决方式
- 重写 `scripts/make_report_assets.py`，分别读取典型日和全年汇总结果。
- 在问题四场景汇总中新增 `load_energy_mwh` 字段，并按全年口径重算负荷满足率和缺电小时。
- 将全流程校验改为顺序执行 `run_problem2 -> run_problem3 -> run_problem4 -> make_report_assets`。

### 下一步计划
- 运行测试并检查 Git 状态。
- 完成最终提交并推送到 GitHub 远程仓库。
## 2026-05-22 15:50
### 完成内容
- 新建 `paper/` 目录并生成论文 Word 初稿 `paper/电工杯A题论文.docx`
- 编写 `scripts/generate_paper.py`，实现从结果 CSV 自动生成正文、表格并通过 Word COM 插入 SVG 图表
- 将问题三、问题四近期修正后的图表纳入论文正文

### 修改文件
- `scripts/generate_paper.py`
- `paper/README.md`
- `paper/电工杯A题论文.docx`
- `reports/figures/problem3_load_rate_curves.*`
- `reports/figures/problem4_curtailment_comparison.*`
- `reports/figures/problem4_grid_vs_offgrid_cost.*`

### 建模决策
- 论文结构按参考 PDF 的竞赛论文章节组织，不直接套用 Nature 类技能模板
- 图表统一使用项目内现成 SVG 文件，避免论文与结果目录脱节
- 由于旧版 `.doc` 模板在当前环境下无法稳定通过 COM 打开，版式按参考 PDF 和竞赛常规中文论文格式重建

### 遇到的问题
- Windows 中文路径与旧 `.doc` 模板导致 Word COM 读取不稳定
- SVG 替换初版存在常量缺失和插图定位偏移问题

### 解决方式
- 通过脚本化重建正文版式，避免依赖不可稳定读取的旧模板
- 将 SVG 插图逻辑改为基于 `Selection.Find` 的原位替换，并使用显式数值常量完成 Word COM 控制

### 下一步计划
- 检查论文细节排版和图表展示效果
- 提交并推送本轮论文与图表修正

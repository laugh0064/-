# 电工杯 A 题建模项目

## 项目名称
2026 年电工杯 A 题：绿电直连型电-氢-氨园区优化运行

## 项目目标
- 基于题目附件完成数据读取、清洗、建模、求解、结果输出与可视化。
- 先使用常规数学建模与优化方法完成问题一至问题四。
- 记录建模假设、参数口径、结果图表、版本迭代与论文支撑材料。
- 预留深度学习扩展模块，但不作为初始主求解方法。

## 当前状态
- 已初始化独立项目仓库：`D:\files\电工杯_A题项目`
- 赛题原始资料目录：`D:\files\电工杯\2026年电工杯竞赛赛题\A题`
- 原始 PDF 与 Excel 附件默认不提交到公开仓库

## 项目结构
```text
电工杯_A题项目/
├── configs/
├── data/
├── docs/
├── notebooks/
├── reports/
├── results/
├── scripts/
├── src/
└── tests/
```

## 环境安装
```bash
pip install -r requirements.txt
```

或使用 Conda：

```bash
conda env create -f environment.yml
conda activate electrician-cup
```

## 数据放置方式
- 原始题目数据请放置到 `data/raw/`
- 若本机已有外部资料目录，可在后续数据抽取脚本中从外部路径复制或解析
- 当前机器可直接使用：
  `D:\files\电工杯\2026年电工杯竞赛赛题\A题`
- `data/raw/` 默认加入 `.gitignore`，仅保留说明文件

## 计划中的运行方式
```bash
python scripts/extract_data.py --source-path "D:\files\电工杯\2026年电工杯竞赛赛题\A题"
python scripts/run_problem1.py
python scripts/run_problem2.py
python scripts/run_problem3.py
python scripts/run_problem4.py
python scripts/run_all.py
```

## 公开仓库数据说明
- 不上传原始压缩包、原始 PDF、原始 Excel 附件
- 仅上传可复现代码、清洗后数据、结果汇总、图表和文档

## 后续扩展
- 深度学习模块将用于问题二至问题四的扩展研究
- 传统优化结果将作为基线与专家样本

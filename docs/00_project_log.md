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

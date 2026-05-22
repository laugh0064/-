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

# 论文输出

- `电工杯A题论文.docx` 由 `scripts/generate_paper.py` 自动生成。
- 生成脚本会读取 `results/` 下的 CSV 结果和 `reports/figures/` 下的 SVG 图表。
- 运行环境需要：
  - Python
  - `python-docx`
  - `pandas`
  - 已安装的 Microsoft Word（用于通过 COM 插入 SVG）

运行命令：

```bash
python scripts/generate_paper.py
```

说明：

- 正文版式依据参考 PDF 的结构和竞赛常规中文论文格式重建。
- 由于当前环境中旧版 `.doc` 模板无法通过 Word COM 稳定读取，封面中的报名序号等信息保留为待填写占位。

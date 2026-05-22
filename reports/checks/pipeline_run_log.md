# 全流程运行日志

- 运行时间：2026-05-22 17:57:41
- 运行目录：`D:\files\电工杯_A题项目`

## 阶段 00：重建处理数据

- 脚本：`scripts/00_prepare_data.py`
- 返回码：`0`

```json
{
  "source_path": "D:\\files\\�繤��\\2026��繤����������\\A��",
  "raw_inventory_path": "D:\\files\\�繤��_A����Ŀ\\data\\processed\\raw_file_inventory.csv",
  "quality_summary_path": "D:\\files\\�繤��_A����Ŀ\\data\\processed\\data_quality_summary.csv",
  "manifest_path": "D:\\files\\�繤��_A����Ŀ\\data\\processed\\processed_manifest.json",
  "missing_attachments": []
}
```

## 阶段 01：运行问题一至问题四模型

- 脚本：`scripts/01_run_all_models.py`
- 返回码：`0`

```json
{
  "problem1_cost_per_ton_yuan_per_t": 4322.337830555556,
  "problem2_typical_cases": 5,
  "problem3_typical_cases": 5,
  "problem4_technical_capacity_mwh": 160.0,
  "problem4_economic_capacity_mwh_positive_only": 10.0,
  "problem4_economic_capacity_mwh_including_zero": 0.0
}
```

## 阶段 02：生成核心表格

- 脚本：`scripts/02_generate_tables.py`
- 返回码：`0`

```json
{
  "table4_1_symbols": {
    "csv": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table4_1_symbols.csv",
    "xlsx": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table4_1_symbols.xlsx",
    "md": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table4_1_symbols.md",
    "tex": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table4_1_symbols.tex"
  },
  "table5_2_problem1_indicators": {
    "csv": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table5_2_problem1_indicators.csv",
    "xlsx": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table5_2_problem1_indicators.xlsx",
    "md": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table5_2_problem1_indicators.md",
    "tex": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table5_2_problem1_indicators.tex"
  },
  "table6_3_problem2_typical_day": {
    "csv": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table6_3_problem2_typical_day.csv",
    "xlsx": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table6_3_problem2_typical_day.xlsx",
    "md": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table6_3_problem2_typical_day.md",
    "tex": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table6_3_problem2_typical_day.tex"
  },
  "table6_4_problem2_annual": {
    "csv": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table6_4_problem2_annual.csv",
    "xlsx": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table6_4_problem2_annual.xlsx",
    "md": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table6_4_problem2_annual.md",
    "tex": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table6_4_problem2_annual.tex"
  },
  "table7_5_problem3_annual": {
    "csv": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table7_5_problem3_annual.csv",
    "xlsx": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table7_5_problem3_annual.xlsx",
    "md": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table7_5_problem3_annual.md",
    "tex": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table7_5_problem3_annual.tex"
  },
  "table7_6_problem2_vs_problem3": {
    "csv": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table7_6_problem2_vs_problem3.csv",
    "xlsx": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table7_6_problem2_vs_problem3.xlsx",
    "md": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table7_6_problem2_vs_problem3.md",
    "tex": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table7_6_problem2_vs_problem3.tex"
  },
  "table8_7_grid_offgrid_comparison": {
    "csv": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table8_7_grid_offgrid_comparison.csv",
    "xlsx": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table8_7_grid_offgrid_comparison.xlsx",
    "md": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table8_7_grid_offgrid_comparison.md",
    "tex": "D:\\files\\�繤��_A����Ŀ\\reports\\tables\\table8_7_grid_offgrid_comparison.tex"
  }
}
```

## 阶段 03：生成最终论文图

- 脚本：`scripts/03_generate_figures.py`
- 返回码：`0`

```json
{
  "figure_count": 20,
  "figures": {
    "fig1_1_technical_route": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig1_1_technical_route.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig1_1_technical_route.svg"
    },
    "fig2_2_energy_flow_topology": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig2_2_energy_flow_topology.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig2_2_energy_flow_topology.svg"
    },
    "fig5_3_problem1_flowchart": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig5_3_problem1_flowchart.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig5_3_problem1_flowchart.svg"
    },
    "fig5_4_power_balance_framework": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig5_4_power_balance_framework.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig5_4_power_balance_framework.svg"
    },
    "fig5_5_problem1_power_balance": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig5_5_problem1_power_balance.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig5_5_problem1_power_balance.svg"
    },
    "fig5_6_green_metrics_threshold": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig5_6_green_metrics_threshold.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig5_6_green_metrics_threshold.svg"
    },
    "fig6_7_problem2_flowchart": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig6_7_problem2_flowchart.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig6_7_problem2_flowchart.svg"
    },
    "fig6_8_problem2_schedule_gantt": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig6_8_problem2_schedule_gantt.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig6_8_problem2_schedule_gantt.svg"
    },
    "fig6_9_problem2_cost_vs_production": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig6_9_problem2_cost_vs_production.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig6_9_problem2_cost_vs_production.svg"
    },
    "fig6_10_problem2_cost_boxplot": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig6_10_problem2_cost_boxplot.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig6_10_problem2_cost_boxplot.svg"
    },
    "fig6_11_problem2_annual_cost_distribution": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig6_11_problem2_annual_cost_distribution.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig6_11_problem2_annual_cost_distribution.svg"
    },
    "fig7_12_problem3_flowchart": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig7_12_problem3_flowchart.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig7_12_problem3_flowchart.svg"
    },
    "fig7_13_problem3_continuous_dispatch": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig7_13_problem3_continuous_dispatch.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig7_13_problem3_continuous_dispatch.svg"
    },
    "fig7_14_problem3_cost_reduction": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig7_14_problem3_cost_reduction.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig7_14_problem3_cost_reduction.svg"
    },
    "fig7_15_problem3_compliance_comparison": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig7_15_problem3_compliance_comparison.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig7_15_problem3_compliance_comparison.svg"
    },
    "fig8_16_problem4_flowchart": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig8_16_problem4_flowchart.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig8_16_problem4_flowchart.svg"
    },
    "fig8_17_problem4_offgrid_production": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig8_17_problem4_offgrid_production.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig8_17_problem4_offgrid_production.svg"
    },
    "fig8_18_problem4_storage_soc": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig8_18_problem4_storage_soc.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig8_18_problem4_storage_soc.svg"
    },
    "fig8_19_problem4_storage_capacity_cost": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig8_19_problem4_storage_capacity_cost.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig8_19_problem4_storage_capacity_cost.svg"
    },
    "fig8_20_grid_vs_offgrid_radar": {
      "png": "D:\\files\\�繤��_A����Ŀ\\reports\\figures\\fig8_20_grid_vs_offgrid_radar.png",
      "svg": "D:\\files\\�繤��_A����Ŀ\\reports\\figures_svg\\fig8_20_grid_vs_offgrid_radar.svg"
    }
  },
  "expected_figure_count": 20
}
```

## 阶段 05：执行一致性检查与灵敏度分析

- 脚本：`scripts/05_validate_results.py`
- 返回码：`0`

```json
{
  "problem3_sensitivity_rows": 12,
  "storage_sensitivity_rows": 5,
  "table_issue_count": 0,
  "reports": {
    "model_validation_report": "D:\\files\\�繤��_A����Ŀ\\reports\\checks\\model_validation_report.md",
    "result_consistency_report": "D:\\files\\�繤��_A����Ŀ\\reports\\checks\\result_consistency_report.md",
    "conflict_report": "D:\\files\\�繤��_A����Ŀ\\reports\\checks\\conflict_report.md",
    "problem3_sensitivity_54": "D:\\files\\�繤��_A����Ŀ\\reports\\checks\\problem3_sensitivity_54.csv",
    "storage_cost_sensitivity": "D:\\files\\�繤��_A����Ŀ\\reports\\checks\\storage_cost_sensitivity.csv"
  }
}
```

## 阶段 04：生成论文草稿与公式文档

- 脚本：`scripts/04_generate_paper_assets.py`
- 返回码：`0`

```json
{
  "paper_outputs": {
    "formulas_and_models": "D:\\files\\�繤��_A����Ŀ\\reports\\paper\\formulas_and_models.md",
    "figure_checklist": "D:\\files\\�繤��_A����Ŀ\\reports\\paper\\figure_checklist.md",
    "table_checklist": "D:\\files\\�繤��_A����Ŀ\\reports\\paper\\table_checklist.md",
    "final_paper_draft": "D:\\files\\�繤��_A����Ŀ\\reports\\paper\\final_paper_draft.md",
    "context_snapshot": "D:\\files\\�繤��_A����Ŀ\\reports\\paper\\context_snapshot.json"
  }
}
```

"""Project-level constants used across data processing and modeling."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"
DOCS_DIR = PROJECT_ROOT / "docs"
REPORTS_DIR = PROJECT_ROOT / "reports"
RESULTS_DIR = PROJECT_ROOT / "results"

TIME_HORIZON_HOURS = 24
TIME_STEP_HOURS = 1

POWER_UNIT = "MW"
ENERGY_UNIT = "MWh"
HYDROGEN_UNIT = "kg"
AMMONIA_UNIT = "t"

RAW_ATTACHMENT_NAMES = {
    "problem_statement_pdf": "A题.pdf",
    "attachment1_load_curve": "附件1：园区典型日常规电负荷标幺功率曲线.xlsx",
    "attachment2_typical_re_curve": "附件2：典型日风电、光伏标幺功率表.xlsx",
    "attachment3_wind_scenarios": "附件3：园区6种场景的风电标幺功率表.xlsx",
    "attachment4_pv_scenarios": "附件4：园区4种场景的光伏标幺功率表.xlsx",
    "attachment5_generation_hydrogen_params": "附件5：风光发电与制氢设备技术参数.xlsx",
    "attachment6_storage_ammonia_params": "附件6：储能设备和合成氨装置技术参数.xlsx",
    "attachment7_buy_price": "附件7：分时电价表.xlsx",
    "attachment8_sell_price": "附件8：风电、光伏余电上网电价.xlsx",
}

PROCESSED_DATASET_FILES = {
    "load_profile": "attachment1_load_profile.csv",
    "typical_re_profile": "attachment2_typical_re_profile.csv",
    "wind_scenarios": "attachment3_wind_scenarios.csv",
    "pv_scenarios": "attachment4_pv_scenarios.csv",
    "generation_hydrogen_params": "attachment5_generation_hydrogen_params.csv",
    "storage_ammonia_params": "attachment6_storage_ammonia_params.csv",
    "buy_price_schedule": "attachment7_buy_price_schedule.csv",
    "buy_price_hourly": "attachment7_buy_price_hourly.csv",
    "sell_price_table": "attachment8_sell_price_table.csv",
    "raw_file_inventory": "raw_file_inventory.csv",
    "data_quality_summary": "data_quality_summary.csv",
    "processed_manifest": "processed_manifest.json",
}

AUTO_SOURCE_CANDIDATES = (
    PROJECT_ROOT.parent / "电工杯" / "2026年电工杯竞赛赛题" / "A题",
    PROJECT_ROOT.parent / "电工杯" / "A题.zip",
    RAW_DIR / "A题",
    RAW_DIR,
)

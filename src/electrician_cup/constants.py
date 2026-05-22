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

BASE_PARAMETERS = {
    "ammonia_capacity_initial_tpd": 36.0,
    "ammonia_capacity_expanded_tpd": 72.0,
    "capacity_scale_factor_expanded": 2.0,
    "conventional_load_peak_mw": 6.0,
    "wind_capacity_mw": 40.0,
    "pv_capacity_mw": 64.0,
    "alk_rated_power_mw": 10.0,
    "alk_hydrogen_rate_kg_per_h": 140.0,
    "alk_efficiency_pct": 70.0,
    "alk_specific_electricity_raw_kwh_per_kg": 50.0,
    "alk_specific_electricity_actual_kwh_per_kg": 71.428571,
    "alk_om_yuan_per_kwh": 0.10,
    "alk_lifetime_years": 30.0,
    "pem_rated_power_mw": 10.0,
    "pem_hydrogen_rate_kg_per_h": 160.0,
    "pem_efficiency_pct": 80.0,
    "pem_specific_electricity_raw_kwh_per_kg": 50.0,
    "pem_specific_electricity_actual_kwh_per_kg": 62.5,
    "pem_om_yuan_per_kwh": 0.15,
    "pem_lifetime_years": 30.0,
    "ammonia_rated_power_mw": 0.75,
    "ammonia_output_t_per_h": 1.5,
    "ammonia_specific_electricity_kwh_per_kg": 0.5,
    "ammonia_specific_electricity_mwh_per_t": 0.5,
    "ammonia_hydrogen_consumption_kg_per_kg": 0.2,
    "ammonia_hydrogen_consumption_kg_per_t": 200.0,
    "ammonia_om_yuan_per_kwh": 0.002,
    "ammonia_investment_yuan_per_kg_h2": 60000.0,
    "ammonia_lifetime_years": 30.0,
    "wind_generation_cost_yuan_per_kwh": 0.15,
    "pv_generation_cost_yuan_per_kwh": 0.12,
    "wind_lifetime_years": 25.0,
    "pv_lifetime_years": 25.0,
    "storage_investment_yuan_per_kwh": 1000.0,
    "storage_om_yuan_per_kwh": 0.01,
    "storage_lifetime_years": 15.0,
    "storage_charge_efficiency": 0.90,
    "storage_discharge_efficiency": 0.90,
    "storage_self_discharge_pct_per_hour": 0.2,
    "buy_price_peak_yuan_per_kwh": 0.8024,
    "buy_price_flat_yuan_per_kwh": 0.6074,
    "buy_price_valley_yuan_per_kwh": 0.3424,
    "sell_price_wind_yuan_per_kwh": 0.3779,
    "sell_price_pv_yuan_per_kwh": 0.3779,
    "representative_days_per_scene": 15,
    "representative_year_days": 360,
}

POLICY_THRESHOLDS = {
    "self_use_ratio_min": 0.60,
    "green_power_ratio_min": 0.30,
    "sell_ratio_max": 0.20,
}

VARIABLE_DEFINITIONS = {
    "P_wind": "风电功率，MW",
    "P_pv": "光伏功率，MW",
    "P_RE": "新能源总功率，MW",
    "P_load": "常规电负荷，MW",
    "P_ALK": "ALK 电解槽功率，MW",
    "P_PEM": "PEM 电解槽功率，MW",
    "P_NH3": "合成氨装置功率，MW",
    "P_process": "电氢氨工艺总功率，MW",
    "P_total": "园区总用电功率，MW",
    "P_buy": "购电功率，MW",
    "P_sell": "上网功率，MW",
    "P_curtail": "弃风弃光功率，MW",
    "P_charge": "储能充电功率，MW",
    "P_discharge": "储能放电功率，MW",
    "SOC": "储能荷电状态",
    "H2_prod": "制氢量，kg",
    "H2_cons": "合成氨耗氢量，kg",
    "M_NH3": "产氨量，t",
    "E_buy": "日购电量，MWh",
    "E_sell": "日上网电量，MWh",
    "E_RE": "日新能源发电量，MWh",
    "E_total": "日总用电量，MWh",
    "C_total": "日运行总成本，元",
    "C_per_ton": "吨氨成本，元/t",
}

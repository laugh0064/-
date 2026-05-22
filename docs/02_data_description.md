# 数据说明

## 原始数据接入概况
- 生成时间：2026-05-22 10:28
- 项目内原始数据目录：`data\raw\A题`
- 已识别原始附件数量：9
- 缺失附件：无

## 原始附件清单
| 附件ID | 文件名 | 类型 | 大小(B) | 路径 |
| --- | --- | --- | --- | --- |
| attachment1_load_curve | 附件1：园区典型日常规电负荷标幺功率曲线.xlsx | .xlsx | 10307 | data\raw\A题\附件1：园区典型日常规电负荷标幺功率曲线.xlsx |
| attachment2_typical_re_curve | 附件2：典型日风电、光伏标幺功率表.xlsx | .xlsx | 10505 | data\raw\A题\附件2：典型日风电、光伏标幺功率表.xlsx |
| attachment3_wind_scenarios | 附件3：园区6种场景的风电标幺功率表.xlsx | .xlsx | 11254 | data\raw\A题\附件3：园区6种场景的风电标幺功率表.xlsx |
| attachment4_pv_scenarios | 附件4：园区4种场景的光伏标幺功率表.xlsx | .xlsx | 10670 | data\raw\A题\附件4：园区4种场景的光伏标幺功率表.xlsx |
| attachment5_generation_hydrogen_params | 附件5：风光发电与制氢设备技术参数.xlsx | .xlsx | 10198 | data\raw\A题\附件5：风光发电与制氢设备技术参数.xlsx |
| attachment6_storage_ammonia_params | 附件6：储能设备和合成氨装置技术参数.xlsx | .xlsx | 10281 | data\raw\A题\附件6：储能设备和合成氨装置技术参数.xlsx |
| attachment7_buy_price | 附件7：分时电价表.xlsx | .xlsx | 10008 | data\raw\A题\附件7：分时电价表.xlsx |
| attachment8_sell_price | 附件8：风电、光伏余电上网电价.xlsx | .xlsx | 9907 | data\raw\A题\附件8：风电、光伏余电上网电价.xlsx |
| problem_statement_pdf | A题.pdf | .pdf | 205629 | data\raw\A题\A题.pdf |

## 处理结果清单
| 数据集 | 输出文件 | 行数 | 列数 | 时间粒度 | 缺失值 | 异常值 |
| --- | --- | --- | --- | --- | --- | --- |
| buy_price_hourly | attachment7_buy_price_hourly.csv | 24 | 3 | 1 h | 0 | 0 |
| buy_price_schedule | attachment7_buy_price_schedule.csv | 3 | 2 | time-band definition | 0 | 0 |
| generation_hydrogen_params | attachment5_generation_hydrogen_params.csv | 20 | 5 | static parameter | 8 | 0 |
| load_profile | attachment1_load_profile.csv | 24 | 3 | 1 h | 0 | 0 |
| pv_scenarios | attachment4_pv_scenarios.csv | 24 | 6 | 1 h | 0 | 0 |
| sell_price_table | attachment8_sell_price_table.csv | 2 | 3 | static parameter | 0 | 0 |
| storage_ammonia_params | attachment6_storage_ammonia_params.csv | 12 | 5 | static parameter | 5 | 0 |
| typical_re_profile | attachment2_typical_re_profile.csv | 24 | 4 | 1 h | 0 | 0 |
| wind_scenarios | attachment3_wind_scenarios.csv | 24 | 8 | 1 h | 0 | 0 |

## 各附件数据口径说明

### buy_price_hourly
- 输出文件：`data/processed/attachment7_buy_price_hourly.csv`
- 字段与单位：hour:h index; price_band:text; buy_price_yuan_per_kwh:yuan/kWh
- 时间粒度：1 h
- 缺失值检查：0 个
- 异常值检查：规则 `buy_price_yuan_per_kwh >= 0`，异常 0 个
- 备注：由附件 7 扩展得到的 24 小时分时电价序列。

### buy_price_schedule
- 输出文件：`data/processed/attachment7_buy_price_schedule.csv`
- 字段与单位：time_period:text; buy_price_yuan_per_kwh:yuan/kWh
- 时间粒度：time-band definition
- 缺失值检查：0 个
- 异常值检查：规则 `buy_price_yuan_per_kwh >= 0`，异常 0 个
- 备注：原始分时电价表。

### generation_hydrogen_params
- 输出文件：`data/processed/attachment5_generation_hydrogen_params.csv`
- 字段与单位：metric:text; component:text; raw_value:text; numeric_values:text; value_numeric:mixed
- 时间粒度：static parameter
- 缺失值检查：8 个
- 异常值检查：规则 `参数表仅做结构化整理，不做统一数值阈值筛查`，异常 0 个
- 备注：包含风电、光伏、碱性电解槽、PEM 电解槽的成本、寿命、效率等参数。

### load_profile
- 输出文件：`data/processed/attachment1_load_profile.csv`
- 字段与单位：hour:h index; period:text; load_pu:p.u.
- 时间粒度：1 h
- 缺失值检查：0 个
- 异常值检查：规则 `0 <= load_pu <= 1`，异常 0 个
- 备注：常规电负荷为标幺值，后续需结合题面峰值 6 MW 还原。

### pv_scenarios
- 输出文件：`data/processed/attachment4_pv_scenarios.csv`
- 字段与单位：hour:h index; period:text; pv_scenario_1:p.u.; pv_scenario_2:p.u.; pv_scenario_3:p.u.; pv_scenario_4:p.u.
- 时间粒度：1 h
- 缺失值检查：0 个
- 异常值检查：规则 `0 <= pv scenario values <= 1`，异常 0 个
- 备注：4 类光伏典型场景。

### sell_price_table
- 输出文件：`data/processed/attachment8_sell_price_table.csv`
- 字段与单位：source_type:text; sell_price_yuan_per_kwh:yuan/kWh; note:text
- 时间粒度：static parameter
- 缺失值检查：0 个
- 异常值检查：规则 `sell_price_yuan_per_kwh >= 0`，异常 0 个
- 备注：风电与光伏余电上网电价。

### storage_ammonia_params
- 输出文件：`data/processed/attachment6_storage_ammonia_params.csv`
- 字段与单位：metric:text; component:text; raw_value:text; numeric_values:text; value_numeric:mixed
- 时间粒度：static parameter
- 缺失值检查：5 个
- 异常值检查：规则 `参数表仅做结构化整理，不做统一数值阈值筛查`，异常 0 个
- 备注：包含储能与合成氨装置投资、运维、寿命和能耗参数。

### typical_re_profile
- 输出文件：`data/processed/attachment2_typical_re_profile.csv`
- 字段与单位：hour:h index; period:text; wind_pu:p.u.; pv_pu:p.u.
- 时间粒度：1 h
- 缺失值检查：0 个
- 异常值检查：规则 `0 <= wind_pu, pv_pu <= 1`，异常 0 个
- 备注：用于问题一典型风光场景。

### wind_scenarios
- 输出文件：`data/processed/attachment3_wind_scenarios.csv`
- 字段与单位：hour:h index; period:text; wind_scenario_1:p.u.; wind_scenario_2:p.u.; wind_scenario_3:p.u.; wind_scenario_4:p.u.; wind_scenario_5:p.u.; wind_scenario_6:p.u.
- 时间粒度：1 h
- 缺失值检查：0 个
- 异常值检查：规则 `0 <= wind scenario values <= 1`，异常 0 个
- 备注：6 类风电典型场景，后续与光伏 4 场景组合为 24 个场景。
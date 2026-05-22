# 数学模型

## 1. 索引与集合

- 时间索引：`t = 0, 1, ..., 23`
- 风电场景索引：`s_w = 1, ..., 6`
- 光伏场景索引：`s_p = 1, ..., 4`
- 组合场景索引：`s = (s_w, s_p)`

## 2. 统一变量定义

### 2.1 功率变量

- `P_wind(t)`：风电功率，MW
- `P_pv(t)`：光伏功率，MW
- `P_RE(t)`：新能源总功率，MW
- `P_load(t)`：常规电负荷，MW
- `P_ALK(t)`：ALK 电解槽功率，MW
- `P_PEM(t)`：PEM 电解槽功率，MW
- `P_NH3(t)`：合成氨装置电功率，MW
- `P_process(t)`：电氢氨工艺总功率，MW
- `P_total(t)`：园区总用电功率，MW
- `P_buy(t)`：购电功率，MW
- `P_sell(t)`：上网功率，MW
- `P_curtail(t)`：弃风弃光功率，MW
- `P_charge(t)`：储能充电功率，MW
- `P_discharge(t)`：储能放电功率，MW

### 2.2 状态与产物流变量

- `SOC(t)`：储能荷电状态
- `H2_prod(t)`：制氢量，kg
- `H2_cons(t)`：合成氨耗氢量，kg
- `M_NH3(t)`：产氨量，t

### 2.3 日尺度统计量

- `E_buy`：日购电量，MWh
- `E_sell`：日上网电量，MWh
- `E_RE`：日新能源发电量，MWh
- `E_total`：日总用电量，MWh
- `C_total`：日运行总成本，元
- `C_per_ton`：吨氨成本，元/t

## 3. 基础关系式

### 3.1 新能源与负荷

- `P_RE(t) = P_wind(t) + P_pv(t)`
- `P_total(t) = P_load(t) + P_process(t)`

### 3.2 制氢与制氨线性关系

基于题面与附件可得：

- `H2_prod_ALK(t) = 14 × P_ALK(t)`，单位 kg/h
- `H2_prod_PEM(t) = 16 × P_PEM(t)`，单位 kg/h
- `H2_prod(t) = H2_prod_ALK(t) + H2_prod_PEM(t)`
- `H2_cons(t) = 200 × M_NH3(t)`，单位 kg
- `P_NH3(t) = 0.5 × M_NH3(t)`，当 `M_NH3(t)` 取每小时产氨量 `t/h` 时，单位 MW

### 3.3 联网功率平衡

- `P_buy(t) - P_sell(t) = P_total(t) - P_RE(t)`
- `P_buy(t) >= 0`
- `P_sell(t) >= 0`

### 3.4 离网功率平衡

- `P_RE(t) + P_discharge(t) = P_load(t) + P_process(t) + P_charge(t) + P_curtail(t)`
- `P_curtail(t) >= 0`

### 3.5 储能状态方程

- `SOC(t+1) = SOC(t) + η_ch * P_charge(t) * Δt - P_discharge(t) * Δt / η_dis`

## 4. 绿电直连指标

- `R_self = (E_total - E_sell - E_buy) / E_RE`
- `R_green = (E_RE - E_sell) / E_total`
- `R_sell = E_sell / E_RE`

## 5. 后续分问题模型

- 问题一：确定性满负荷基准计算模型
- 问题二：离散启停优化模型
- 问题三：连续调节优化模型
- 问题四：离网储能配置与场景优化模型

各问题的目标函数、约束组和求解器将在后续阶段继续补充。

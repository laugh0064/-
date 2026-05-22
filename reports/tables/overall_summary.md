| case_id | problem | time_scope | operation_mode | production_t | cost_per_ton_yuan_per_t | self_use_ratio | green_power_ratio | sell_ratio | policy_compliant | note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| problem1_baseline | 问题一 | 典型日 | 并网满负荷 | 36 | 4322.337831 | 0.281556 | 0.692075 | 0.359222 | False | 36 t/day 满负荷基准工况 |
| problem2_best_compliant | 问题二 | 典型日 | 并网离散启停 | 54 | 4591.272733 | 0.801579 | 0.67298 | 0.099211 | True | 满足三项绿电指标的最低吨氨成本方案 |
| problem3_best_compliant | 问题三 | 典型日 | 并网连续调节 | 54 | 4528.143514 | 0.853693 | 0.692447 | 0.073154 | True | 满足三项绿电指标的最低吨氨成本方案 |
| problem4_without_storage | 问题四 | 代表年 | 离网无储能 | 9781.557398 | 4056.313285 |  |  |  | nan | 24 场景加权代表年结果 |
| problem4_with_storage | 问题四 | 代表年 | 离网 160 MWh 储能 | 10543.20984 | 4917.199693 |  |  |  | nan | 24 场景加权代表年结果 |
| problem4_grid_reference | 问题四 | 代表年 | 并网等产量参考 | 10543.20984 | 3506.3994 |  |  |  | nan | 与离网有储能相同年产量下的并网参考成本 |
# 公式与模型说明

本文统一采用 24 小时离散时域，时间步长为 $\Delta t=1\ \mathrm{{h}}$。功率单位统一为 MW，电量单位统一为 MWh，产氢量单位统一为 kg，产氨量单位统一为 t。

## 一、问题一：典型日联网满负荷基准模型

### （1）新能源出力模型

$$
P_{{\mathrm{{RE}}}}(t)=P_{{\mathrm{{wind}}}}(t)+P_{{\mathrm{{pv}}}}(t)
\tag{{1}}
$$

其中，风电与光伏功率分别由标幺曲线与装机容量相乘得到：

$$
P_{{\mathrm{{wind}}}}(t)=p^*_{{\mathrm{{wind}}}}(t)\times 40
,\qquad
P_{{\mathrm{{pv}}}}(t)=p^*_{{\mathrm{{pv}}}}(t)\times 64
\tag{{2}}
$$

### （2）联网功率平衡方程

$$
P_{{\mathrm{{RE}}}}(t)+P_{{\mathrm{{buy}}}}(t)=P_{{\mathrm{{load}}}}(t)+P_{{\mathrm{{H_2NH_3}}}}(t)+P_{{\mathrm{{sell}}}}(t)
\tag{{3}}
$$

基准工况下工艺负荷全天满功率运行，故

$$
P_{{\mathrm{{H_2NH_3}}}}(t)=P_{{\mathrm{{ALK,r}}}}+P_{{\mathrm{{PEM,r}}}}+P_{{\mathrm{{NH_3,r}}}}
=10+10+0.75=20.75
\tag{{4}}
$$

### （3）购电与售电功率

$$
P_{{\mathrm{{buy}}}}(t)=\max\left\{{0,\ P_{{\mathrm{{load}}}}(t)+P_{{\mathrm{{H_2NH_3}}}}(t)-P_{{\mathrm{{RE}}}}(t)}}\right\}
\tag{{5}}
$$

$$
P_{{\mathrm{{sell}}}}(t)=\max\left\{{0,\ P_{{\mathrm{{RE}}}}(t)-P_{{\mathrm{{load}}}}(t)-P_{{\mathrm{{H_2NH_3}}}}(t)}}\right\}
\tag{{6}}
$$

### （4）日电量汇总

$$
W_{{\mathrm{{total}}}}=\sum_{{t=1}}^{{24}} P_{{\mathrm{{total}}}}(t)\Delta t,
\quad
W_{{\mathrm{{RE}}}}=\sum_{{t=1}}^{{24}} P_{{\mathrm{{RE}}}}(t)\Delta t
\tag{{7}}
$$

$$
W_{{\mathrm{{buy}}}}=\sum_{{t=1}}^{{24}} P_{{\mathrm{{buy}}}}(t)\Delta t,
\quad
W_{{\mathrm{{sell}}}}=\sum_{{t=1}}^{{24}} P_{{\mathrm{{sell}}}}(t)\Delta t
\tag{{8}}
$$

### （5）绿电直连三项指标

严格按题面口径采用如下定义：

$$
R_1=\frac{{W_{{\mathrm{{total}}}}-W_{{\mathrm{{sell}}}}-W_{{\mathrm{{buy}}}}}}{{W_{{\mathrm{{RE}}}}}}
\tag{{9}}
$$

$$
R_2=\frac{{W_{{\mathrm{{RE}}}}-W_{{\mathrm{{sell}}}}}}{{W_{{\mathrm{{total}}}}}}
\tag{{10}}
$$

$$
R_3=\frac{{W_{{\mathrm{{sell}}}}}}{{W_{{\mathrm{{RE}}}}}}
\tag{{11}}
$$

需要特别说明：若系统存在弃电，则能量平衡写为

$$
W_{{\mathrm{{RE}}}}+W_{{\mathrm{{buy}}}}=W_{{\mathrm{{total}}}}+W_{{\mathrm{{sell}}}}+W_{{\mathrm{{curtail}}}}
\tag{{12}}
$$

代入题目给定的 $R_1$ 定义可得

$$
R_1=1-2R_3-\frac{{W_{{\mathrm{{curtail}}}}}}{{W_{{\mathrm{{RE}}}}}}
\tag{{13}}
$$

因此，$R_1$ 与 $R_3$ 不是简单的互补关系。只有在题面口径固定且进一步满足 $W_{{\mathrm{{curtail}}}}=0$ 时，才有 $R_1=1-2R_3$。本项目所有结果均按题目原公式直接计算，不擅自改口径。

### （6）吨氨成本

$$
C_{{\mathrm{{ton}}}}=
\frac{{C_{{\mathrm{{buy}}}}-C_{{\mathrm{{sell}}}}+C_{{\mathrm{{RE}}}}+C_{{\mathrm{{OM}}}}}}
{{Q_{{\mathrm{{NH_3}}}}}}
\tag{{14}}
$$

其中，成本边界为购电成本、风光发电边际成本、设备变动运维成本减去上网收益。若题面未给出更完整的年化投资参数，则不额外编造固定成本。

## 二、问题二：离散启停优化模型

### （7）0-1 决策变量

$$
u(t)\in\{{0,1\}}
\tag{{15}}
$$

其中，$u(t)=1$ 表示该小时电氢氨工艺全开，$u(t)=0$ 表示该小时完全停机。

### （8）产量与开机小时约束

扩容到 72 t/day 后，满负荷产氨速率为 3 t/h，因此

$$
\sum_{{t=1}}^{{24}} u(t)=T_{{\mathrm{{on}}}}=\frac{{Q_{{\mathrm{{NH_3}}}}}}{{3.0}}
\tag{{16}}
$$

### （9）离散功率平衡

$$
P_{{\mathrm{{process}}}}(t)=41.5\,u(t)
\tag{{17}}
$$

$$
P_{{\mathrm{{buy}}}}(t)-P_{{\mathrm{{sell}}}}(t)=P_{{\mathrm{{load}}}}(t)+41.5u(t)-P_{{\mathrm{{RE}}}}(t)
\tag{{18}}
$$

### （10）边际成本排序

本项目采用的贪心求解量为“某一小时从停机切换到开机”的增量成本：

$$
MC(t)=C_{{\mathrm{{on}}}}(t)-C_{{\mathrm{{off}}}}(t)
\tag{{19}}
$$

写成显式形式可表示为

$$
\begin{{aligned}}
MC(t)=&\ 1000c(t)\Bigl[\max\{{0,P_{{\mathrm{{load}}}}(t)+41.5-P_{{\mathrm{{RE}}}}(t)\}}
-\max\{{0,P_{{\mathrm{{load}}}}(t)-P_{{\mathrm{{RE}}}}(t)\}}\Bigr] \\
&-1000c_{{\mathrm{{sell}}}}\Bigl[\max\{{0,P_{{\mathrm{{RE}}}}(t)-P_{{\mathrm{{load}}}}(t)-41.5\}}
-\max\{{0,P_{{\mathrm{{RE}}}}(t)-P_{{\mathrm{{load}}}}(t)\}}\Bigr]
+C_{{\mathrm{{OM,on}}}}
\end{{aligned}}
\tag{{20}}
$$

### （11）贪心最优性的说明

问题二的目标函数可以分解为 24 个小时的成本和，且约束只要求开机小时总数固定为 $T_{{\mathrm{{on}}}}$。各小时决策变量的“重量”完全相同，因此按 $MC(t)$ 从小到大选择前 $T_{{\mathrm{{on}}}}$ 个时段即可得到最优解。项目中又用 MILP 进行了交叉核验，两者目标值一致。

## 三、问题三：连续调节优化模型

### （12）负荷率变量

$$
\alpha(t)=0 \quad \text{{或}} \quad 0.1\leq \alpha(t)\leq 1
\tag{{21}}
$$

为严格刻画“停机或不低于 10%”的约束，本项目最终采用带二进制停机变量的 MILP，而不是纯 LP。

### （13）变量向量

$$
x=[\alpha(1:24),\ P_{{\mathrm{{buy}}}}(1:24),\ P_{{\mathrm{{sell}}}}(1:24)]
\tag{{22}}
$$

### （14）目标函数

$$
\min \sum_{{t=1}}^{{24}} \left[c(t)P_{{\mathrm{{buy}}}}(t)-c_{{\mathrm{{sell}}}}P_{{\mathrm{{sell}}}}(t)\right]\Delta t + C_{{\mathrm{{OM}}}}
\tag{{23}}
$$

### （15）连续功率平衡

$$
P_{{\mathrm{{process}}}}(t)=41.5\alpha(t)
\tag{{24}}
$$

$$
P_{{\mathrm{{buy}}}}(t)-P_{{\mathrm{{sell}}}}(t)=P_{{\mathrm{{load}}}}(t)+41.5\alpha(t)-P_{{\mathrm{{RE}}}}(t)
\tag{{25}}
$$

### （16）产量约束

$$
\sum_{{t=1}}^{{24}} 3\alpha(t)=Q_{{\mathrm{{NH_3}}}}
\tag{{26}}
$$

### （17）运维成本

本项目按功率比例近似运维成本：

$$
C_{{\mathrm{{OM}}}}=\sum_{{t=1}}^{{24}} C^{{\mathrm{{full}}}}_{{\mathrm{{OM}}}}\alpha(t)
\tag{{27}}
$$

## 四、问题四：离网运行与储能配置

### （18）无储能离网约束

$$
\alpha(t)P_{{\mathrm{{total,rated}}}}+P_{{\mathrm{{load}}}}(t)\leq P_{{\mathrm{{RE}}}}(t)
\tag{{28}}
$$

其中 $0\leq \alpha(t)\leq 1$，且当系统可用功率低于最小负荷门槛时允许停机。

### （19）无储能最大化产量目标

$$
\max \sum_{{t=1}}^{{24}} 3\alpha(t)
\tag{{29}}
$$

### （20）有储能离网功率平衡

$$
P_{{\mathrm{{RE}}}}(t)+P_{{\mathrm{{dis}}}}(t)+P_{{\mathrm{{short}}}}(t)=
P_{{\mathrm{{load}}}}(t)+41.5\alpha(t)+P_{{\mathrm{{ch}}}}(t)+P_{{\mathrm{{curtail}}}}(t)
\tag{{30}}
$$

### （21）SOC 状态方程

$$
SOC(t+1)=SOC(t)(1-\lambda)+\eta_{{\mathrm{{ch}}}}P_{{\mathrm{{ch}}}}(t)\Delta t-\frac{{P_{{\mathrm{{dis}}}}(t)\Delta t}}{{\eta_{{\mathrm{{dis}}}}}}
\tag{{31}}
$$

其中，$\eta_{{\mathrm{{ch}}}}=0.90$，$\eta_{{\mathrm{{dis}}}}=0.90$，自放电率为每小时 0.2%。

### （22）SOC 与充放电约束

$$
0\leq SOC(t)\leq E_{{\mathrm{{bat}}}}
\tag{{32}}
$$

$$
0\leq P_{{\mathrm{{ch}}}}(t),\ P_{{\mathrm{{dis}}}}(t)\leq P_{{\mathrm{{bat,max}}}}
\tag{{33}}
$$

并要求初末 SOC 相等：

$$
SOC(0)=SOC(24)
\tag{{34}}
$$

### （23）储能成本

$$
C_{{\mathrm{{bat}}}}=C_{{\mathrm{{capex,day}}}}(E_{{\mathrm{{bat}}}})+C_{{\mathrm{{om}}}}(P_{{\mathrm{{ch}}}},P_{{\mathrm{{dis}}}})
\tag{{35}}
$$

### （24）技术最优与经济最优容量

技术最优容量通过“固定容量求最大发电可行解，再在容量扫描中选取达到日产氨上限的最小容量”得到：

$$
E^*_{{\mathrm{{tech}}}}=\min\left\{{E_{{\mathrm{{bat}}}}\mid Q_{{\mathrm{{NH_3}}}}(E_{{\mathrm{{bat}}}})=Q^{{\max}}_{{\mathrm{{NH_3}}}}\right\}}
\tag{{36}}
$$

本轮结果为 `160 MWh`。

经济最优正容量则在全年 24 场景、每场景 15 天的加权口径下，按吨氨成本最小选取：

$$
E^*_{{\mathrm{{eco+}}}}=
\arg\min_{{E_{{\mathrm{{bat}}}}>0}} C_{{\mathrm{{ton,annual}}}}(E_{{\mathrm{{bat}}}})
\tag{{37}}
$$

本轮结果为 `10 MWh`，对应年加权吨氨成本 `4077.50 元/t`。若把 `0 MWh` 也纳入搜索，则全局成本最低点仍为无储能方案。

技术最优与经济最优的差别，正是题目四需要强调的“自治性提升”与“单位成本变化”之间的工程权衡。

# 统计分析与结果解读 — 作品说明

## 好任务

科研人员要回答的问题很具体：两组之间有没有差异、差异多大、结论有多确定。
现有 AI 或统计脚本能在几秒内给出 p 值，但常见的错法恰恰在 p 值之外：缺失当 0、
异常值直接进均值、三组塞进两样本 t 检验、不验正态与方差齐性、只报 p 不报效应量与
置信区间、多重比较不校正。

这个任务把「描述统计 → 假设检验 → 按数据选检验 → 效应量 → 置信区间 → 可读解释」
做成有据可查、可复跑的流程：选哪个检验由数据本身的假设检查决定，而不是默认。

## 好作品

**Skill**：`stat-report`

- `inventory`：列出所有表（含 SQLite 的 `file::table`）的列、dtype、缺失数、唯一值、
  整行重复数、是否数值型。
- `describe`：按组给 n、缺失、mean、sd、se、median、Q1/Q3、IQR、min/max、skew、
  kurtosis、IQR 异常值列表。
- `compare`：**自动选检验**——两组：Shapiro 判正态 → Levene（Brown-Forsythe）判
  方差齐 → Student t / Welch t，否则 Mann-Whitney U；多组：ANOVA（η²）或
  Kruskal-Wallis（ε²）；分类：χ² + Cramér's V；配对：Wilcoxon。
  同时给出 Cohen d / Hedges g、rank-biserial，以及 bootstrap 置信区间
  （均值差、d；B=2000，固定 seed）。
- `sql`：在 SQLite 上执行查询并保存列名/行数/结果。
- 纯 Python 实现了 t / F / χ² 分布（不完全 Beta/Gamma）= 无 scipy 也能跑；
  有 scipy 时 Shapiro-Wilk 用精确版（note 会标明）。

**硬原则**：缺失不填 0、异常值保留并列出、假设不通过就换非参数、每个 p 值都带效应量
与区间、报告里写明多重比较方法与阈值、统计显著 ≠ 实际意义。

## 好效果（本地合成数据实测）

`_runs/st1` 上的一次真实运行（合成数据，非平台正式案例）：

- 两组（n=25 vs 22）：Shapiro p=0.78/0.37、Levene p=0.53 → 自动选 **Student t**；
  t=-2.40，df=45，**p=0.0207**，**Cohen d=-0.70**，bootstrap 均值差 CI
  [-2.59, -0.24]，d CI 同算。
- 三组（20/20/15）：自动选 **One-way ANOVA**，F=60.84，df=2,52，p<0.001，
  **η²=0.70**。
- 合成数据中故意含缺失与异常值：`describe` 的 `missing` 与 `outliers_iqr` 均如实列出，
  未做任何填补或删除。

**与"直接给 p 值"的差别**：检验方法有理有据（假设检查记录在 `assumptions` 里），
效应量和置信区间同时给出，样本量与缺失口径透明。

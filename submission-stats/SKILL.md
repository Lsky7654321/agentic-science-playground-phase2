---
name: stat-report
description: "Assumption-aware statistical analysis with reproducible numbers: descriptive statistics (n, mean, sd, median, IQR, outliers, missing), normality and variance-homogeneity checks, automatic choice of test (Student/Welch t, Mann-Whitney, ANOVA, Kruskal-Wallis, chi-square, Wilcoxon), effect sizes (Cohen d/Hedges g, rank-biserial, eta/epsilon squared, Cramer V) and bootstrap confidence intervals, plus SQLite queries. Trigger on: 统计分析, 描述统计, 假设检验, t 检验, ANOVA, 效应量, 置信区间, p 值解读, 统计假设, 多重比较, SQLite 查询, statistical analysis, compare groups."
---

# stat-report — 先检验假设，再选检验方法，再给效应量与区间

科研数据的问题不在"算不出 p 值"，而在**数字之外**：缺失被当 0、异常值直接进均值、
三组塞进两样本 t 检验、没验正态与方差齐性、只报 p 不报效应量与区间、多重比较不校正。

这个 Skill 把「描述统计 → 假设检验 → 检验选择 → 效应量 → 置信区间 → 结果解释」
做成一条有据可查的流程：选哪个检验由**数据决定的假设检查**给出，不是默认。

## 输入（评测时）

`/input`：`task.md`、`case.json`（含 `output_contract`）、数据文件（CSV / TSV / XLSX /
**SQLite**）、数据字典与约束。**先读它们**：变量语义、单位、分组设计、要回答的问题。

## 流程

```bash
python3 scripts/run.py inventory --input /input --out /app/output
# 读 inventory.json：表名、列类型、缺失、重复行
python3 scripts/run.py describe --input /input --out /app/output \
        --table iris --value sepal_length --group species
python3 scripts/run.py compare  --input /input --out /app/output \
        --table iris --value sepal_length --group species --alpha 0.05
python3 scripts/run.py sql --input /input --out /app/output \
        --db data.sqlite --query "SELECT ..."
```

- `inventory` —— 所有表（含 SQLite 的每张表，形如 `file.sqlite::table`）：列、dtype、
  缺失数、唯一值、重复整行数、是否数值型。
- `describe` —— 按组给出 n、缺失、mean、sd、se、median、Q1/Q3、IQR、min、max、skew、
  excess kurtosis、IQR 异常值列表（`outliers_iqr`）。
- `compare` —— 两组/多组自动选检验，输出 `assumptions`、`test`、`statistic`、
  `effect`、`ci_mean_diff`、`ci_cohen_d`、`descriptives`，写入 `compare.json`。
- `sql` —— 在 SQLite 上执行查询，结果存 `query_result.json`（列名、行数、前 200 行）。
  数据库字段的单位/类型要按数据字典核对后再解读。

## 自动选检验的规则（compare）

| 设计 | 前提成立（Shapiro p>α 且 Levene p>α） | 前提不成立 |
|---|---|---|
| 2 组 独立 | Student t（方差齐）/ Welch t（方差不齐） | Mann-Whitney U |
| >2 组 | One-way ANOVA（η²） | Kruskal-Wallis（ε²） |
| 配对 | 配对 t / Wilcoxon（`core.wilcoxon(diffs)`） |  |
| 分类计数 | `core.chi2_contingency(table)` → χ²、Cramér's V |  |

- 正态性：有 scipy 时用 Shapiro-Wilk；没有 scipy 时退化为 D'Agostino-Pearson K² 近似
  （`assumptions.shapiro.*.note` 会写明是哪种）。
- 方差齐性：Brown-Forsythe（中位数中心化的 Levene，ANOVA 实现）。
- 样本量太小 / 零方差 / 常数：返回 `note`，不硬算。

## 效应量与区间（每个检验都要带）

| 情形 | 效应量 | 区间 |
|---|---|---|
| 两组均值 | Cohen d、Hedges g（小样本校正） | `ci_cohen_d`（bootstrap） |
| 均值差 | — | `ci_mean_diff`（bootstrap B=2000，seed=20260101） |
| 秩检验 | rank-biserial | — |
| 多组 | η²（ANOVA）/ ε²（Kruskal） | — |
| 分类 | Cramér's V | — |

**解读口径**：d≈0.2 小 / 0.5 中 / 0.8 大；η²≈0.01/0.06/0.14。置信区间是**估计的**
不确定范围，不是个体取值范围；p 小 ≠ 实际意义大，p 大 ≠ 没有差异。
多重比较：`core` 提供 Holm/Bonferroni 思路——在报告里写明校正方法与校正后的阈值
（如 k 次比较用 α/k）。**不要把"换一种检验直到显著"写进结论。**

## 数据质量的五件事（清洗与假设一起报告）

| 检查 | 做法 |
|---|---|
| 缺失 | 每组 n 与缺失数分别报（`describe` 的 `n`/`missing`）；**不填 0**；缺失多时说明 |
| 异常值 | IQR 规则的 `outliers_iqr` 列出且在结果中说明；保留原值，另做敏感性分析 |
| 重复记录 | `inventory.json` 的 `duplicated_rows`；按真实主键去重并记录删了几行 |
| 统计假设 | 每组 Shapiro + Levene；不通过就换非参数，绝不"照样套 t 检验" |
| 图表选择 | 两组比较→箱线/小提琴；配对→连线图；相关→散点；分布→直方图/ECDF；类别→条形 |

## 输出（/app/output）

| 文件 | 内容 |
|---|---|
| `result.json` | status、case_id、results、uncertainty（入口点保证存在） |
| `inventory.json` | 表结构、缺失、重复行、dtype |
| `describe.json` / `compare.json` | 描述统计 / 假设、检验、统计量、效应量、区间、各组描述 |
| `query_result.json` | SQL 查询结果的列名、行数、样例行 |

`result.json.status`：`success` = 已产出统计结论；`partial` = 只完成部分步骤；
`cannot_determine` = 数据不足以判断。`uncertainty` 写清假设不成立、样本量不足、
缺失过多、单位不明等。

## 异常处理

| 情况 | 行为 |
|---|---|
| 数据表找不到 / 列名不存在 | 报错并列可用表名与列名，不猜 |
| 某组 n<3 | Shapiro 不可用；报告 `note`，改用非参数并注明 |
| 方差为 0 / 标准误为 0 | 返回 `note: zero standard error`，不产出伪 t 值 |
| 缺失比例高 | `describe` 的 `missing` 与 `n` 同时给出，结论里注明 |
| SQLite 查询失败 | `{"error": ...}`，不掩盖 |
| scipy 不存在 | 自动用纯 Python 分布函数（t/F/χ² 由不完全 Beta/Gamma 实现） |
| 非数值混入 | `pd.to_numeric(errors='coerce')` → 计为缺失并在报告里说明 |

## 依赖

`numpy`、`pandas`（读表与类型）；`scipy` 可选（有则用 Shapiro-Wilk 精确版）。
纯 Python 的 `pdist.py` 实现了 t / F / χ² / 正态分布，无 scipy 也可运行。

## 限制

- 不做样本量估算、实验设计或论文写作。
- 不自动建模/预测；不做多重比较的自动校正（报告里写明方法与阈值）。
- 不判定"临床/实际意义"的阈值（需领域知识，由使用者给出）。

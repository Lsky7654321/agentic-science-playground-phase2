---
name: multi-analysis
description: "Multi-step scientific data analysis in one pass: inventory (CSV/XLSX/SQLite, types, missing, duplicates) -> descriptive statistics -> normality and variance checks -> automatic test choice -> effect size and bootstrap CI -> charts -> report with every step recorded. Trigger on: 多步骤数据分析, multi-step data analysis, 统计分析流程, 描述统计+检验, 端到端分析, analyze this dataset, 数据分析 Skill."
---

# multi-analysis — 多步骤数据分析：每一步都留痕

把「读数据 → 描述统计 → 假设检查 → 选检验 → 效应量与区间 → 图 → 报告」串成一次可复跑的分析。

## 用法

    python3 scripts/run.py run --input /input --out /app/output [--alpha 0.05]

## 步骤

1. **inventory**：读 CSV/TSV/XLSX 与 SQLite 每张表；行数、列数、缺失总数、整行重复、数值列/分类列。
2. **describe**：数值列的 n、missing、mean、sd、median、Q1/Q3、IQR、偏度、IQR 离群点数。
3. **assumptions**：每组 Shapiro（无 scipy 用 D'Agostino-Pearson 近似）；Levene（Brown-Forsythe）。
4. **test**：两组→ Student t（方差齐）/ Welch t / Mann-Whitney U（非正态）；多组→ ANOVA（η²）/ Kruskal-Wallis（ε²）。
5. **effect size + CI**：Cohen d / Hedges g、rank-biserial；均值差与 d 的 bootstrap 置信区间（B=2000，seed 固定）。
6. **figures**：数值列直方图、数值×分类箱线图（离群点逐点画）、Pearson 相关热图；纯 Python SVG。
7. **report**：analysis.md/json、inventory.json、steps.json、figures.json、result.json（status、summary、uncertainty、每步记录）。

## 原则

- 缺失不填 0；异常值保留并列出；假设不成立就换非参数检验。
- 每个检验都给效应量与区间；p 小不等于实际意义大。
- 探索性多检验**未做多重比较校正**——报告 uncertainty 中明说。
- 入口点先写 result.json；任何异常写入 traceback 字段，不静默失败。

## 输出

| 文件 | 内容 |
|---|---|
| result.json | status、summary、steps、figures、uncertainty |
| inventory.json | 表结构、缺失、重复 |
| analysis.json / analysis.md | 描述统计、假设、检验、效应量、CI、解释 |
| figures/*.svg + figures.json | 图与每图的编码、选图理由 |
| steps.json | 每一步的输入/方法/结果 |

## 限制

不做样本量估算、不做因果推断；多重比较需人工校正；热图只给 Pearson r。

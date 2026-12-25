# 科研多步骤数据分析 Skill — 作品说明

## 好任务
科研数据的一条完整分析链：读入 → 描述 → 假设检查 → 选检验 → 效应量/区间 → 图 → 报告。单点工具很多，但把每一步的依据串起来、可复跑、可核对，才是科研需要的东西。

## 好作品
**multi-analysis**：一条命令跑完七步，并为每一步留痕（steps.json、analysis.json、figures.json）。
- inventory：CSV/TSV/XLSX + SQLite（file::table）；缺失、重复、类型。
- describe：n/missing/mean/sd/median/Q1-Q3/IQR/偏度/离群点。
- assumptions：Shapiro（无 scipy 用 D'Agostino-Pearson 近似）+ Levene（Brown-Forsythe）。
- test：两组 → Student t / Welch t / Mann-Whitney U；多组 → ANOVA（η²）/ Kruskal-Wallis（ε²）。
- effect + CI：Cohen d/Hedges g、rank-biserial；bootstrap CI（seed 固定）。
- figures：直方图、箱线图（离群点逐点）、Pearson 相关热图；纯 Python SVG，无 matplotlib。
- 原则：不填缺失、不删异常、假设不过换非参数、p 值必带效应量与区间、多检验未校正明说。

## 好效果
合成数据（iris 样式 55 行 + 两组 47 行）：
- ANOVA：sepal_length ~ species，p<0.001，η²=0.701；petal_width ~ species，η²=0.949
- Student t：score ~ group，p=0.0207，d=0.70（大）；bootstrap CI 同算
- 6 张图，3 个检验，2 张表；steps.json 记录 7 步

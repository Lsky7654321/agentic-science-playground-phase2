# 科研数据可视化 — 作品说明

## 好任务

科研数据分析的最后一步是把结果画出来。常见的坏图不是"不好看"，而是**误导或不可核**：
该用箱线图却只画均值条、离群点被悄悄删掉、轴不标单位、样本量不写、缺失被填 0 后照画、
SQLite 导出的字段类型/单位没核对、换台机器没装 matplotlib 就画不出来。

这个任务要做的，是把「按数据选对图 + 图能被独立复核」做成可复跑的 Skill。

## 好作品

**Skill**：iz-report —— 纯 Python 生成 SVG（不依赖 matplotlib）。

- inventory：表、列 dtype、缺失、唯一值、重复行，自动区分数值列/分类列。
- chart --kind box|bar|hist|scatter|line|heatmap：按指定字段画图。
- uto --table T：对一张表自动生成——数值列直方图、数值×分类箱线图、相关热图。
- erify：逐张检查 SVG 合法、有标题/轴/刻度文本。

**图表选择依据**（SKILL.md 有完整表）：分布→直方图；分组比较→箱线图；
均值±不确定→条形+±SEM；两连续变量→散点+最小二乘线；多变量相关→皮尔逊热图；序列→折线。

**诚实性**：箱线箱=Q1–Q3、线=中位数、须=1.5×IQR、离群点逐点画出；
条形须=±SEM（图注写明）；缺失跳过并注明（不填补）；每图在 figures.json 记
ile/kind/table/x/y/group/n_rows/encoding。

## 好效果（合成数据实测）

在合成的 iris 样式数据（20/20/15 三组）上运行 uto：

    {"status": "success", "figures": 5}
    verify: {"figures": 5, "ok": true, "problems": []}

产出：hist_sepal_length.svg、hist_petal_width.svg、ox_sepal_length_by_species.svg、
ox_petal_width_by_species.svg、heatmap_corr.svg。
每张图都有标题、轴标签、刻度、n 与来源编码说明——可被阅读、可被机器检查。

**与"随手画图"的差别**：不靠默认参数，选图有规则可依；图注写明样本量与编码；
erify 能发现缺图/坏 SVG/无轴标签；不依赖 matplotlib 也能画。

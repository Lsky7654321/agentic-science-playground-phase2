---
name: viz-report
description: "Dependency-free scientific charting that chooses the right chart for the data and keeps the plot honest: box plots with quartiles and IQR outliers, mean±SEM bars, histograms, scatter with least-squares line, line charts, Pearson correlation heatmaps - as inspectable SVG with axes, ticks, labels and n. Reads CSV/TSV/XLSX and SQLite tables. Trigger on: 科研数据可视化, 画图, 图表选择, 箱线图, 直方图, 散点图, 热图, correlation heatmap, box plot, histogram, scientific figure, data visualization."
---

# viz-report — 按数据选图，图要能被核对

"画一张图"很容易；难的是**选对图**并且让图能被独立复核：坐标轴是否标明、
样本量有没有写、缺失和异常有没有说、离群点是否被悄悄藏掉、相关矩阵用的是不是
皮尔逊、SQLite 导出的字段单位对不对。

这个 Skill 用**纯 Python 生成 SVG**（不依赖 matplotlib），每个图都有标题、
轴标签、刻度、n 与编码说明，并写 `figures.json` 逐图记录字段编码。

## 输入

`/input`：`task.md`、`case.json`（含 `output_contract`）、数据文件（CSV / TSV / XLSX /
SQLite，SQLite 每张表记为 `file.sqlite::table`）。先 `inventory` 看列类型、缺失、重复。

## 流程

```bash
python3 scripts/run.py inventory --input /input --out /app/output
python3 scripts/run.py chart  --input /input --out /app/output --table iris \
        --kind box --value sepal_length --group species
python3 scripts/run.py auto   --input /input --out /app/output --table iris
python3 scripts/run.py verify --out /app/output
```

`chart --kind`：`box` / `bar` / `hist` / `scatter` / `line` / `heatmap`。
`auto`：给一张表自动产出——前 4 个数值列的直方图、前 2 个数值列按第一个分类列的箱线图、
数值列相关热图（≥2 数值列）。

## 图表选择（图表选择也要有据）

| 数据 / 问题 | 用哪种图 | 依据 |
|---|---|---|
| 数值列的分布 | 直方图 | 看偏态、离群、多峰 |
| 分组比较（2–12 组） | 箱线图（中位/IQR/离群点） | 分布形状 + 组间位移 |
| 组均值 ± 不确定 | 条形图 + ±SEM 须 | 均值与它的标准误 |
| 两个连续变量 | 散点 + 最小二乘线 | 关系方向/强度 |
| 多个连续变量的两两相关 | 皮尔逊 r 热图 | 相关矩阵（pairwise complete） |
| 有序/时间序列 | 折线图 | 随有序变量的变化 |
| 分类计数 | 条形图（频数） | 类别比较 |

不适用：三维图、饼图（类别多时）、对非正态小样本画均值条而不给分布。

## 图的性质（诚实）

- 轴：线性刻度、自动刻度、有 `xlabel`/`ylabel`，y 轴标题写明变量。
- 箱线图：箱=Q1–Q3，线=中位数，须=1.5×IQR 内最远观测，**离群点逐点画出**（不隐藏）。
- 条形图的须是 **±SEM = sd/√n**，图注写明；不画成 CI 冒充。
- 直方图/散点图：缺失值跳过并注明（不填补）。
- 散点：图注写 `n=完整对 / 总行数`，虚线为最小二乘线。
- 热图：Pearson r，成对完整观测；单元格标数值。
- 每图 `figures.json` 记录：`file, kind, table, x, y, group, n_rows, encoding, title`。

## 产出（/app/output）

| 文件 | 内容 |
|---|---|
| `figures/*.svg` | 图（可缩放、可检查的文本） |
| `figures.json` | 每图的字段编码、样本量、类型、来源表 |
| `inventory.json` | 表、列 dtype、缺失、唯一值、重复行、数值列/分类列 |
| `verify.json` | 每张 SVG 是否为合法 SVG、是否有 ≥3 个文本标签（标题/轴/刻度） |
| `result.json` | status、figures、uncertainty（入口点保证存在） |

`result.json.status`：`success` = 已产出并通过 verify；`partial` = 部分图失败；
`cannot_determine` = 没有可用数据。

## 异常处理

| 情况 | 行为 |
|---|---|
| 表/列不存在 | 报错并列出可用的表名，不猜 |
| 空列 / 常数 | `_nice` 扩展范围，轴不塌缩；空组跳过 |
| 缺失值 | 不计入统计，图注写 n；不填补 |
| 全为缺失的数值列 | 直方图跳过（无点可画），不产生空图 |
| SQLite | `load_tables` 把每张表读成 `file::table` |
| 图表文件缺失/非 SVG | `verify` 列出 problem，退出码 1 |
| matplotlib 不存在 | 不需要：SVG 手写实现，不依赖它 |

## 依赖

`numpy`、`pandas`（读表、类型转换）；**不需要 matplotlib**；`openpyxl` 可选（读 xlsx）。

## 限制

- SVG 是文本，不是位图；若下游必须 PNG，可用任意 SVG→PNG 渲染器（未捆绑）。
- 不做统计检验（p 值、效应量请用 `stat-report`）；热图只做皮尔逊相关。
- 不美化出版排版；图尺寸 720×460，可改 `svg.Canvas` 参数。
- 图表选型的"最佳"有主观性：`auto` 只给一张表的标准组合，具体案例请按工单用 `chart` 指定。

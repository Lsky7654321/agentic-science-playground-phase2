---
name: figstyle-series
description: "Guide an AI agent to keep a series of scientific figures visually consistent while assembling them from given assets: lock a reusable style config (palette, fonts, stroke, icon set, canvas), map every asset to its stage, generate each figure with the same rules, and verify node counts, orientation and scientific content are preserved. Also keeps newly added or replaced figures on the confirmed asset and style rules. Trigger on: 系列图, 风格统一, 素材复用, 科研绘图, figure style consistency, asset mapping, icon/color/font consistency, replace a figure, add a new figure to a series."
---

# figstyle-series — 系列图的素材复用与风格统一

一套科研插图的难点是**一致性**：同一系列里的同类对象要画法一致、配色一致、字体一致，
新增或替换一张时还要延续已确认的规则。这个 Skill 把这件事变成可复用的**规则文件 + 生成步骤 + 检查表**。

## 输入（评测时）

`/input/case.json`（含 `output_contract`）、`task.md`、给定素材（图片/图标/SVG/参考样式）、
案例的素材→位置对应关系与保留要求。**先读它们**，不要凭猜。

## 步骤

### S1 读懂案例（先读，再动手）
- 从 `case.json` / `task.md` 抽出：要产出哪些图、每张图的**节点数**、**布局/朝向**、
  必须保留的科学内容、素材与位置的对应关系、`output_contract` 要求的字段。
- 列出「必须保留」清单（对象、数量、方向、文字标签）。

### S2 盘点素材与参考样式
- 给每个素材一个稳定 `asset_id`，记下它画的是什么、可用于哪个位置。
- 从参考图/样式说明抽取可枚举的**样式令牌**：主色/强调色/中性色的十六进制值、
  字体族与字号层级、线宽、圆角、图标风格、画布尺寸与背景。

### S3 产出可复用的样式配置（`style.json`）
按 `references/style-config.schema.json`：`palette`、`fonts`、`stroke`、`icons`、
`canvas`、`layout`。**一套系列共用同一份配置**；改一处即全系列生效。
参考 `examples/sample-style.json`（示例，非正式答案）。

### S4 建素材→位置映射（`asset-map.json`）
每个节点/位置写：`figure_id`、`stage`（位置名）、`asset_id`、`required_count`、
`must_preserve`（方向、标签）。校验每个位置有且只有一个来源，数量与案例要求一致。

### S5 逐图生成（同一份 prompt 模板）
- 每张图都从同一份样式配置拼出提示词：**画布/朝向/节点数 + 每个节点的素材 + 样式令牌
  （颜色十六进制、字体、线宽）+ 必须保留的文字**。
- 同一系列的不同图之间：只换内容（节点/素材/数据），**不换样式令牌**。
- 要求：输出**可编辑 SVG + PNG 预览**（若案例要求）；SVG 是文本，可检查。

### S6 生成后自检（不通过就重生成/修）
1. 节点数、朝向、布局与案例要求一致；
2. 只用 `palette` 里的颜色；字体族/字号只用 `fonts` 里的；
3. 原有科学内容未改（标签文字、数值、顺序）；
4. 新增/替换的图沿用同一 `style.json` 与 `asset-map.json`；
5. 每张图有 SVG + PNG、能打开、有 `figures.json` 记录。
可运行：`python3 scripts/stylecheck.py --style style.json --map asset-map.json --figures figures.json`

### S7 写 `result.json`
含 `case_id`、`status`（success/partial/cannot_determine）、`output_contract` 的所有字段、
产出文件路径、`uncertainty`（无法确认的素材/缺失、假设）、变更记录。

## 规则（硬）

- **不改**节点的数量、朝向与相对位置；**不改**科学内容与标签。
- 素材只用案例给定的；缺素材就记 `uncertainty`，**不臆造**。
- 颜色/字体只取 `style.json` 的令牌，不临时换色换字体。
- 新增或替换图：复用同一 `style.json` + `asset-map.json`，只加新条目。
- 每步产出落盘（style.json、asset-map.json、figures.json、result.json），可复跑。

## 输出

| 文件 | 内容 |
|---|---|
| `style.json` | 系列共用样式令牌（palette/fonts/stroke/icons/canvas/layout） |
| `asset-map.json` | 素材→位置映射与数量、must_preserve |
| `figures/*.svg` + `*.png` | 统一后的系列图（SVG 可编辑，PNG 预览） |
| `figures.json` | 每张图的文件、节点数、朝向、用到的 palette 索引 |
| `result.json` | case_id、status、contract 字段、uncertainty、变更记录 |

## 异常处理

| 情况 | 行为 |
|---|---|
| 素材缺失/不清晰 | 在 `uncertainty` 写明，不猜着画 |
| 案例未给参考样式 | 由给定素材归纳一版 `style.json` 并注明是归纳的 |
| 生图模型失败 | 重试同一 prompt；仍失败则 `status: partial`，保留已成功图与配置 |
| 检查不通过（颜色/字体越界、节点数错） | 不提交该图，重生成；记录到 result.json 的 change log |
| 只有参考图无可编辑 SVG | 按样式配置重绘为 SVG；PNG 作参考不作交付 |

## 限制

- 不改变科学结论与数据；不做数据可视化统计（那是另一类题）。
- 生图质量依赖评测环境提供的模型；本 Skill 提供的是规则、映射与检查，不内置模型。
- 样式令牌可枚举（颜色/字体/线宽）的部分才强制；审美判断留给人工确认。

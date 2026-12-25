---
name: figtext-fix
description: "Correct scientific figure text and lay out bilingual labels: apply the given correction table exactly (typos, units, scientific symbols), choose line breaks and font sizes for long labels so nothing overlaps or covers the figure, produce the requested language version (zh/en/bilingual) and a label checklist, while leaving all non-target graphics unchanged. Trigger on: 文字修正, 双语排版, 中英双语, 标签核对, 科学符号, 单位写法, 换行, 文字遮挡, 图中错字, label correction, bilingual figure labels."
---

# figtext-fix — 按对照表改字 + 中英双语排版

科研图里改文字最怕两件事：**改错/漏改**（拼写、单位、上下标、符号）与**排坏**
（长标签挤在一起、挡住图形、字号失衡）。这个 Skill 把"改哪些字"与"怎么排"拆成
可核对的步骤：先建标签台账逐条核对，再按宽度排字号与换行，最后按台账验收。

## 输入（评测时）

`/input/case.json`（含 `output_contract`）、`task.md`、给了**正确文字**或**中英对照表**，
以及要求的语言版本（zh / en / bilingual）与要保留的图形。**先读它们**，别凭记忆改字。

## 步骤

### S1 读案例，列目标清单
从 case.json / task.md 抄出：**目标标签列表**（原文字 → 正确文字，或中英对照）、
要求的语言版本、字号/版面约束、`output_contract` 要求的字段。
明确「不该改」的范围：非目标图形、颜色、箭头/连线等指示关系。

### S2 建标签台账（labels.json，逐条可核）
每条：`label_id`、`location`（哪个图/位置）、`old_text`、`new_text`、`lang`、
`font_size`、`box_width`（可用宽度）、`must_keep`（该标签必须保留的符号/单位）。

### S3 文字核对（对照表 → 新文字，逐字符）
- 以**案例给定的正确文字为唯一准绳**，逐字符比对：拼写、大小写、数字、单位。
- 科学符号与单位写法：`µ`（U+00B5）不是 `u`；`°C` 的度号；`×` 不是 `x`；
  负号 `−`；`±`、`≤`、`≥`；上下标（CO₂、m²、cm⁻³）；`mL`、`µg/mL`、`mg·L⁻¹`。
- 双语：`lang=zh` 只留中文；`en` 只留英文；`bilingual` 必须中英都全（不缺行）。
- 可运行：`python3 scripts/labels.py check --labels labels.json --out /app/output`

### S4 排版（换行 / 字号 / 位置）
- 估宽：`width ≈ 字符数 × font_size × 0.55`；超过 `box_width` 就换行。
- 换行点：优先在空格、`·`、`/`、`(`、`±` 后；不拆单位（`µg/mL` 不拆）、不拆数字。
- 至多 2 行；仍放不下就按比例缩字号（不低于原字号 80%），仍不行则缩到能放下并记录。
- 双语的排列固定顺序（默认 中文在上/英文在下，或按案例要求），两种语言字号/行距一致。
- 位置：文字不遮挡图形、不越界、与对应对象对齐（锚点不变）。
- `labels.py check` 给出超宽的条目与建议换行点。

### S5 生成（调用生图模型）
- 每张图一次请求：**只改目标标签**，其余图形、颜色、连线、箭头原样不动。
- prompt 里逐条写 `old_text → new_text`、要求语言、字号、换行位置、锚点；
  生成后用同一台账复核。
- 只要案例要求的语言版本，不额外多生成 unrequested 版本。

### S6 验收（对台账）
1. 每条 `new_text` 在图上**逐字符**出现（拼写、符号、单位）。
2. 语言版本正确（zh/en/bilingual，且无多余语言）。
3. 无文字重叠/遮挡/越界；字号一致、换行合理。
4. 非目标图形与关系与原图一致。
5. 写 `label_check.json`（逐条 pass/fail）与 `result.json`（case_id、status、
   `output_contract` 全部字段、产出路径、uncertainty、变更记录）。

## 规则（硬）

- 对照表是唯一依据；**不改**非目标图形、颜色、箭头/连线。
- 只生成要求的语言版本；双语必须双语齐全。
- 生图后逐条对台账复核；有 fail 就重生成，不假装通过。
- 缺信息（没给正确写法/宽度未知）→ 写 `uncertainty`，不臆造。

## 输出

| 文件 | 内容 |
|---|---|
| `labels.json` | 标签台账（old→new、lang、字号、box_width、must_keep） |
| `label_check.json` | 逐条核对结果（文字/符号/语言/超宽） |
| `figures/*` | 修正后的图（按案例要求格式） |
| `result.json` | case_id、status、contract 字段、uncertainty |

## 异常处理

| 情况 | 行为 |
|---|---|
| 对照表没覆盖某标签 | 不改它，在 uncertainty 记录 |
| 长标签超宽 | 换行→缩字号→再不行按比例缩小并记 uncertainty |
| 双语只给了一种语言 | 不编造译文；标 `partial` 并写 uncertainty |
| 生图后复核不一致 | 重生成；记录 change log |
| 符号编码不一致（µ vs μ） | 统一用案例写法；不确定就照抄案例字符 |

## 限制

- 不做翻译（只按给定对照表）；不重画图形；不改数据与统计。
- 宽度估计是启发式（0.55×字号），以生成后目视为准并复核。
- 生图由评测环境提供的模型完成；本 Skill 提供的是规则、台账与核对。

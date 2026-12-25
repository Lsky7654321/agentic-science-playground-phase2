---
name: paper2deck
description: "Turn a research paper into an editable academic slide deck: read the source and build a claim-to-evidence map (slide -> page/section/quote), outline within the given audience, time and slide count, build the deck on the provided master/layout template with speaker notes, render PDF/PNG previews, and write result.json. Trigger on: 学术PPT模板与格式适配, 模板适配, 格式适配, 学术PPT生成与编辑, 编辑已有PPT, edit an existing deck, 论文转PPT, 学术PPT, 学术汇报, 组会汇报, paper to slides, academic presentation, editable pptx, speaker notes, evidence mapping."
---

# paper2deck — 论文转学术 PPT：组织页面，也保留证据映射

学术汇报不是把论文段落搬上幻灯片。每一页要有一个**结论句**，每条论断要能回到**原文的
页/节/句**，还要符合给定的受众、时长、页数与**模板**（可编辑的 master/layout）。

## 输入（评测时）

`/input/case.json`（含 `output_contract`）、`task.md`、论文原文（PDF/文本）、
给定的**模板**（.pptx master/layout；有起始稿时也可能是起始稿）、受众/时长/页数要求。
**先读它们**：页数、语言、必须覆盖的章节、引用格式都由案例规定。

## 流程

### S1 读案例，定约束
从 case.json / task.md 抄下：受众、时长、**页数**、语言、模板路径、必须保留/覆盖的内容、
`output_contract` 字段。写进 `plan.json`。

### S2 读原文，建证据表 `evidence.json`
每条：`id`、`claim`（一句话结论）、`source_page`、`source_section`、`quote`（原文摘句）、
`kind`（result/method/background/limit）。**数字必须逐字来自原文**，不编造。

### S3 定大纲 `outline.json`
每页：`slide_no`、`title`（结论句，不是"结果"这种空标题）、`bullets`（≤5 条，每条 ≤15 词）、
`figure_ref`（图/表编号或"无"）、`evidence_ids`、`speaker_note`（口播稿，1–3 句）。
结构：标题页 → 背景/问题 → 方法 → 关键结果（每页一条主结论）→ 局限 → 结论/展望。
总页数须等于案例要求。

### S4 生成可编辑 PPTX
- **用给定模板**（复制其 master/layout/theme，沿用主题色与字体）；不要另起一套模板。
- 文本放在占位符/文本框里**可编辑**，不要整页截图；图可插入，但引用要标编号与来源页。
- 每个内容页写 speaker notes；页脚可放引用定位（如 "p.4, Fig.2"）。
- 可用 python-pptx 写；不可用时用 OOXML 直接改（详见 references/pptx-notes.md）。

### S5 渲染预览
用环境里的 office 渲染器把 pptx 转成 PDF/PNG 预览（每页一张），供检查版面。
预览缺失要在 uncertainty 里说明。

### S6 自检 `deckcheck.py`
`python3 scripts/deckcheck.py deck.pptx --evidence evidence.json --outline outline.json --out /app/output`
检查：页数与要求一致；每页有标题；无空白/超长单页（>120 词）；每条 bullet 有证据 id；
evidence 的页码在论文范围内；数字出现在 quote 中；speaker notes 存在。
输出 `deck_check.json`，失败则修后再交。

### S7 写 `result.json`
`case_id`、`status`（success/partial/cannot_determine）、`output_contract` 全部字段、
产出路径（pptx、预览、outline、evidence）、`uncertainty`（原文未给的、推断的）、变更记录。

## 规则（硬）

- 数字/结论必须能在原文定位；找不到的写 `uncertainty`，**不编造**。
- 页数、语言、模板、受众由案例要求决定；不擅自增减。
- 模板结构保留：沿用 master/layout，标题占位符填结论句。
- 不把全文贴成几页密集文字；每页一条主结论。

## 输出

| 文件 | 内容 |
|---|---|
| `deck.pptx` | 可编辑的学术汇报 PPT（模板之上） |
| `preview/*.png` / `deck.pdf` | 渲染预览（每页） |
| `outline.json` | 每页标题/要点/证据 id/口播稿 |
| `evidence.json` | claim → 原文页码/节/引句 |
| `deck_check.json` | 自检结果 |
| `result.json` | case_id、status、contract 字段、uncertainty |

## 异常处理

| 情况 | 行为 |
|---|---|
| 模板/起始稿缺失 | 用默认空白母版并在 uncertainty 说明，不冒充用了模板 |
| PDF 无法抽取文字 | 标 `text_layer: false`，只从可读内容取证据并写明 |
| 无法渲染预览 | status partial，保留 pptx 并记 uncertainty |
| 数字与原文不一致 | 以原文为准；查不到就删或标不确定 |
| 页数放不下 | 合并次要要点，不删证据；保持页数上限 |

## 限制

- 不做新研究、不补数据；不把未在原文出现的推断写成结论。
- 版面审美依赖模板；本 Skill 保证结构、证据链与可编辑性。
- 渲染器不可用时只能做结构自检（deckcheck 不检查视觉溢出）。


## 编辑已有起始稿（案例给出 starting deck 时）

- `python3 scripts/deckedit.py inspect --deck /input/start.pptx [--out inspect.json]` 列出每页文本框与 notes。
- 按案例要求写 `edits.json`：`{"edits":[{"slide":2,"find":"旧文字","replace":"新文字"}]}`
- `python3 scripts/deckedit.py apply --deck /input/start.pptx --edits edits.json --out /app/work/edited.pptx --log edit_log.json`
  原位替换文本、保留原 run 的字体颜色；其它（版式、图片、notes）不动；找不到 find 的编辑记为 failed（退出码 3）。
- 编辑后再走 S5 渲染预览 / S6 deckcheck / S7 result.json；`edit_log.json` 作为变更记录。
- 只改案例指定的文字/页；不改其他页的图形与关系。


## 模板与格式适配（T1–T4）

- `python3 scripts/templatefit.py probe --pptx <template.pptx> --out template.json`：读出模板的
  **幻灯片尺寸（英寸）**、每个 layout 的名称与占位符类型、主题字体（major/minor）、主题色。
- 依此改稿：
  1. 幻灯片尺寸与模板一致（16:9 / 4:3 不混用）；
  2. 每页用模板的 layout（标题页用 title layout，内容页用 title+content）；
     文字放**占位符**（或模板允许的文本框），不整页截图；
  3. 字体只用模板主题字体（major/minor），标题与正文层级对应；颜色用主题色；
  4. 页脚/页码/母版元素保留，不自行另起母版。
- `python3 scripts/templatefit.py fit --template t.pptx --deck d.pptx --out fitted.pptx --log fit_log.json`：
  把 deck 的幻灯片尺寸设成模板尺寸，把非模板字体的 run 改成模板 minor 字体（逐条记日志），
  其它（文字、图片、notes、顺序）不动。
- `deckcheck.py`（页数/标题/证据/notes）+ 渲染预览 后再交；`fit_log.json` 进变更记录。
- 找不到模板/起始稿：用默认母版并在 uncertainty 说明，不冒充。

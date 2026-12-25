# 论文转学术 PPT — 作品说明

## 好任务
把论文做成学术汇报 PPT，常见的失败是：把段落搬上幻灯片、每页没有结论、数字找不到出处、模板被抛弃、文字不可编辑。这个任务要求「组织页面 + 保留证据映射」：在给定受众/时长/页数与可编辑模板下产出结构清楚、证据可追溯、可编辑的学术汇报。

## 好作品
**paper2deck**（SKILL.md + scripts/deckcheck.py + references/examples）：
- S1 读案例定约束（受众、时长、页数、语言、模板、output_contract）→ S2 建 evidence.json（claim → source_page/section/quote，数字逐字来自原文）→ S3 定 outline.json（每页结论句标题、≤5 bullets、figure_ref、evidence_ids、speaker_note）→ S4 用给定 master/layout 模板生成可编辑 pptx（文本在占位符/文本框，不整页截图）→ S5 渲染 PDF/PNG 预览 → S6 deckcheck 自检 → S7 result.json。
- 硬规则：数字/结论必须能回原文定位，找不到写 uncertainty 不编造；页数/语言/模板不擅自改；每页一条主结论；不贴密集全文。
- scripts/deckcheck.py：纯 stdlib 读 OOXML（zip），检查页数、每页文本与密度、speaker notes、outline 的 evidence id 是否存在、claim 中的数字是否出现在 quote、source_page 是否缺失。

## 好效果
自备样例验证：用 python-pptx 生成 3 页样例 deck + evidence/outline，deckcheck 正常运行并输出 deck_check.json（见 _runs/ppt_test）。未在平台正式案例运行（datasets 为空）。


## 编辑能力（本版新增）
- `scripts/deckedit.py inspect/apply`：读取起始稿的可编辑文本框与 notes；按 edits.json 原位替换文字（保留原 run 的字体颜色），其余版式/图片/notes 不动；输出 edit_log.json（applied/failed）。
- 实测：python-pptx 生成 2 页样例 deck，把第 2 页 `improved outcome by 12%` 改成 `18%` → applied 1、failed 0；再 inspect 确认文本已更新。


## 模板与格式适配（本版新增）
- `scripts/templatefit.py probe` 读模板：幻灯片尺寸、layouts 与占位符类型、主题字体、主题色；
  `fit --template t.pptx --deck d.pptx --out fitted.pptx --log fit_log.json` 把 deck 的尺寸与主题字体对齐模板（逐条记录改动），其余不动。
- 实测：对样例 deck 运行 probe 得到 10×7.5in、11 个 layout、主题字体；fit 输出 size_changed/fonts_changed 日志。

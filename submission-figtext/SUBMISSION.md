# 科研绘图·文字修正与中英双语排版（G04）— 作品说明

## 好任务
科研图片里的文字标签常有拼写错误、科学符号遗漏、单位写法不规范；换成短标签更长的文字或做中英双语版本时，又容易出现挤在一起、遮挡图形、字号失衡。这个任务把「按给定正确文字/对照表改字 + 排好版」做成可复用的 Skill，让改后的文字准确、完整、易读，同时保留原有图形与逻辑关系。

## 好作品
**figtext-fix**（SKILL.md + scripts/labels.py + examples）：
- 步骤 S1–S6：读案例列出目标标签与语言版本 → 建 labels.json 标签台账（old→new、lang、font_size、box_width、must_keep）→ 逐字符核对（拼写/大小写/单位/科学符号 µ ° × ± ≤ ≥ 上下标）→ 排版（估宽 0.55×字号/字符，超宽在空格/·// 处换行，至多 2 行，仍不行按比例缩字号且不低于 80%）→ 调用生图只改目标标签 → 按台账逐条验收并写 result.json。
- 硬规则：对照表为唯一依据；不改非目标图形/颜色/箭头关系；只生成要求的语言版本；双语必须齐全；fail 就重生成；缺信息写 uncertainty 不臆造。
- python3 scripts/labels.py check --labels labels.json --out /app/output 逐条核对符号写法、语言版本、must_keep、估算宽度并给换行建议。

## 好效果
自备样例：examples/labels.sample.json（含错误示例：ug/mL 未用 µ、CO2 未用下标、宽 120 放不下）——labels.py 检出并给出换行建议；examples/labels.sample-ok.json 全部通过（ok: true）。
尚未在平台正式案例上运行（datasets 为空，datasets 目录只有 1 字节占位文件）。限制记录在 result.json.uncertainty。

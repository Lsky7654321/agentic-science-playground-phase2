# 科研绘图·系列图的素材与风格统一 — 作品说明

## 好任务
一篇论文或一套汇报往往有同系列的多张科研插图；同类对象在不同图里画法不同、配色与字体不统一，新增或替换一张就要重调视觉细节。这个任务把这件高频但易乱的事做成可复用的规则：给定素材与参考样式，指导 AI 稳定产出风格一致的系列图，并让新增/替换的图继续沿用已确认的规则。

## 好作品
**figstyle-series**（纯文本 Skill：SKILL.md + stylecheck 脚本 + 样式 schema + 示例）：
- 流程 S1–S7：读懂案例 → 盘点素材与参考样式 → 写**系列共用** style.json（palette/fonts/stroke/icons/canvas/layout）→ asset-map.json（素材→位置、数量、must_preserve）→ 用同一份配置逐图生成（可编辑 SVG + PNG 预览）→ 自检（节点数、朝向、内容、颜色/字体越界）→ 写 result.json。
- 硬规则：不改节点数/朝向/科学内容；只用 style.json 的颜色字体；缺素材记 uncertainty 不臆造；新增/替换图只加映射条目。
- `scripts/stylecheck.py --style style.json --map asset-map.json --figures figures.json` 验证配置合法性与一致性（十六进制颜色、必填字段、节点数、越界配色）。

## 好效果
自备样例：examples/sample-style.json + sample-asset-map.json + sample-figures.json 通过 stylecheck（ok: true）。
尚未在平台正式案例上运行（材料未随题下载：datasets 为空，datasets 目录只有一个 1 字节占位文件）。限制会如实记录在 result.json.uncertainty。

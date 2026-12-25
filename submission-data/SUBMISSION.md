# 科研数据清洗与处理 — 作品说明

## 好任务

科研数据进入分析前必须先清洗，而这一步坏得最安静：同一份数据里同时有空格、`-999`、
`ND`、`<0.01` 和真正的 `0`；编码是 cp1252、分隔符是分号、小数用逗号；同一行重复两次；
单位一处 ng/mL 一处 mg/L。默认做法（列均值填补、把 ND 当 0、只删整行重复、把日期转文本）
会把所有这些错误带进下游统计，而且**看起来完全正常**。

这个任务要做的，是把「每个字段的处理规则、依据、改动、结果、报告数字」变成可核对、
可复跑的流水线：清洗后的表能直接支撑下游统计，别人能逐格复核每一步改了什么、为什么。

## 好作品

**Skill**：`data-cleanse`（`SKILL.md` + `scripts/`，纯标准库 Python，无外部依赖）。

流程：`inspect` → 写 `rules.json` → `apply` → `verify`。

- `inspect` 嗅探编码与分隔符（utf-8 / gb18030 / cp1252 自动选择，修复 `Âµ`→`µ`），
  逐列统计 number / missing / sentinel / below_lod / text，产出 `inventory.md` 与
  `rules.suggested.json`。
- `rules.json` 外置：`key`（去重主键）、`unit→to_unit`（单位换算）、`range`（QC 范围）、
  `sentinel_codes`（哨兵码）。
- `apply` 把每个单元格分类并规范化，**逐格写 change log**（table,row,column,original,
  cleaned,rule,factor,note）；按 key 去重并记录被删的行与它重复的对象；越界值只标记不删；
  输出 `cleaned/*.csv`、`changes.csv`、`flags.csv`、`quality_report.json/.md`、`result.json`。
- `verify` 用写出的清洗表**重新计算**报告里的每个数字并比对，不一致则失败。

**五类处理一一对应**：缺失值（空/NA/ND/`-`）、异常值（range 标记、不删）、重复记录
（key 归一后重复）、格式转换（编码/分隔符/小数逗号/科学计数/单位换算，记 factor）、
数据质量报告（由清洗后的表计算，可复算）。

**硬原则**：不插补、不推断总体统计、真值 0 保留、缺失四分类各留其 rule 名、
越界只标记不删除、原值在 `changes.csv` 的 `original` 列里可逆查。

## 好效果（本地合成脏数据实测）

`examples/demo/` 是一份故意弄脏的两表数据（cp1252 + 分号 + 小数逗号 + `-999` + `ND` +
`<0,01` + 真值 `0` + 重复行 + ng/mL 与 mg/L 两种单位）。运行结果：

```
rows_in 11 → rows_out 10   (去重 1 行)
changes 10                 (unit:6 / sentinel:1 / missing:1 / below_lod:1 / duplicate:1)
report_reconciles: true    (verify 从清洗表复算，全部字段一致)
```

清洗后的表：`S02`（-999）、`S03`（ND）、`S04`（<0,01）→ 留空并各自记 rule；
`S05` 的 `0` 保留为 `0`；`S01` 的 `1,5` → `0.0015` mg/L（factor 0.001）；重复的 `S06` 只留一行。

**与"通用脚本"做法的差别**：不填均值/不把 ND 当 0；每一格改动可追到规则；报告数字
由表计算而非手写，且能重新复算验证。

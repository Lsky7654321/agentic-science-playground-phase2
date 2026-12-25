---
name: data-cleanse
description: "Rule-driven scientific data cleaning with a full audit trail: sniff and repair encoding/delimiter faults, classify every cell (missing vs not-detected vs below-LOD vs sentinel vs true zero), convert units reversibly, drop duplicates by a declared key, flag out-of-range values without deleting them, and write cleaned tables plus a quality report whose numbers are recomputed from those tables. Trigger on: 数据清洗, data cleaning, 科研数据清洗与处理, 缺失值/异常值/重复记录处理, 单位换算, data quality report, cleaning workorder, 清洗规则."
---

# data-cleanse — 先把数据洗对，再让每一步可核对

科研数据在进入分析前要过一段很脏的路：编码、分隔符、千分位、小数逗号、
-999 哨兵、ND、<LOD、重复记录、单位不一致。这个 Skill 把清洗做成**外置规则 +
逐格留痕 + 报告自洽**的流水线。

**硬原则（来自组织方对本题的明确说明）：**

- **不插补**缺失或非法值：不填列均值、不填 0、不推断总体统计量。
- 缺失要**分类留痕**：空值、未检出（ND）、低于检出限（<LOD）、哨兵码（-999）
  是四种不同的东西，处理后都留空，但变更日志里 `rule` 不同。
- **真值 0 要保留**，不能和缺失混为一谈。
- 异常值**保留并标记**，不删不改。
- 报告里的数字必须与清洗后的表一致（脚本同源计算 + `verify` 复算）。

## 输入（评测时）

`/input` 里有：`task.md`、`case.json`（含 `output_contract`）、数据字典、每指标的单位与
QC 规则、清洗工单（cleaning workorder），以及若干数据表（CSV/TSV/XLSX，可能有编码
或分隔符故障）。**先读它们**——字段语义、单位、阈值、主键都由这些文件规定，不要凭猜测。

## 三步流程

```bash
python3 scripts/run.py inspect --input /input --out /app/output
# 读 /app/output/inventory.md 与 /input 的字典/工单，编辑 /app/output/rules.json
python3 scripts/run.py apply   --input /input --out /app/output
python3 scripts/run.py verify  --out /app/output
```

1. `inspect` —— 列出文件、sha256、每张表嗅探出的**编码与分隔符**、每列的
   `number / missing / sentinel / below_lod / text` 计数，并输出 `rules.suggested.json`。
2. **写 `rules.json`** —— 依据数据字典与工单，为每张表声明：`key`（主键列，用于去重）、
   每列的 `type`、`unit`→`to_unit`（换算到报告单位）、`range`（QC 上下限）、
   `sentinel_codes`（如 -999）。字典说 `-999` 是哨兵就写进 `sentinel_codes`。
3. `apply` —— 生成清洗表、变更日志、QC 标记、质量报告、`result.json`。
4. `verify` —— 从写出的清洗 CSV **重新计算**报告数字并比对；不一致退出码非 0。

## rules.json（外置规则）

```json
{"policy":"cleanse-rules/1",
 "tables":{"table_a.csv":{"key":["sample_id"],
   "columns":{"conc (ng/mL)":{"type":"number","unit":"ng/mL","to_unit":"mg/L",
                              "range":[0,10],"sentinel_codes":[-999]},
              "site":{"type":"text"}}}}}
```

- `unit` 是表里实际的单位；`to_unit` 是清洗表采用的目标单位；换算因子与方向由
  `values.convert` 给出并记录在 `changes.csv` 的 `factor` 列（可逆）。
- `range` 命中后写 `flags.csv`（`flag=out_of_range`），**值不改**。
- 没有规则的列按默认策略处理：只做分类和数值规范化，不换算、不判范围。

## 产出（/app/output）

| 文件 | 内容 |
|---|---|
| `cleaned/<表>.cleaned.csv` | UTF-8、LF 的清洗后表；缺失为空串，数字为纯十进制 |
| `changes.csv` | **逐格变更记录**：table,row,column,original,cleaned,rule,factor,note |
| `flags.csv` | QC 标记：out_of_range / non_numeric / unit_incompatible |
| `quality_report.json` / `.md` | 每表每列：n、missing、missing_rate、numeric、min/max/mean；按规则与按标记的计数 |
| `result.json` | status、counts、tables、checks（report_reconciles）、uncertainty、contract |
| `inventory.json/.md`、`rules.suggested.json` | 输入清单与建议规则 |

`result.json.status`：`success` = 已输出且报告自洽；`partial` = 报告与表不一致或某步失败；
`cannot_determine` = 没有可清洗的数据。`checks.report_reconciles` 必须为 `true`。

## 单元格语义（values.classify）

| 原值 | 类别 | 清洗后 | 变更 rule |
|---|---|---|---|
| `""`、`NA`、`N/A`、`-`、`—`、`缺` | missing | 空 | `missing` |
| `ND`、`n.d.`、`未检出`、`not detected` | missing（未检出） | 空 | `missing` + note 保留原词 |
| `<0.01`、`≤0.01` | below_lod | 空 | `below_lod` |
| `-999`、`-9999`（在 sentinel_codes 中） | sentinel | 空 | `sentinel` |
| `0` | number **真值 0** | `0` | 不变 |
| `1,5` / `0,41` / `1 234,5` | number | `1.5` / `0.41` / `1234.5` | `number_normalised` |
| `1.2e-3` | number | `0.0012` | `number_normalised` |
| 带单位的数值 + `unit`/`to_unit` | number | 换算后的值 | `unit:ng/mL->mg/L`（记 factor） |

数值输出用 12 位有效数字，避免 `0.0031000000000000003` 这类浮点尾巴；不四舍五入到
报告的精度（那是下游的事）。`changes.csv` 保留 `original` 原值，可逆可查。

## 去重

`rules.tables.<表>.key` 指定的列构成主键：按 `strip().lower()` 归一后重复的行只保留
第一次出现，其余行记录 `duplicate_of_row:N` 到 `changes.csv`，且 `rows_dropped` 计入报告。
`key` 为空则不去重。**不要把"近似重复"当精确重复删**——只有主键归一后完全相等才删。

## 质量报告

报告由**清洗后的行**计算（`pipeline.stats_for`），不是手写：
每列 `n / missing / missing_rate / numeric / non_numeric / min / max / mean`，
以及 `changes_by_rule`、`flags_by_type`、`rows_in/rows_out/rows_dropped`。
`verify` 从 `cleaned/*.csv` 复算并逐字段比较；`report_reconciles` 为 true 才算成功。

## 失败处理

| 情况 | 行为 |
|---|---|
| 找不到数据表 | `status: cannot_determine`，`uncertainty: no_input`，仍写 `result.json` |
| 编码不确定 / mojibake | 自动尝试 utf-8 / gb18030 / cp1252 并修复 `Âµ`→`µ`；`meta.encoding` 记录结果 |
| 行宽不齐 | 补空/截断并记 `ragged_rows`，不丢行 |
| 单位不可换算 | `flags.csv: unit_incompatible`，保留原值不换算 |
| 非数值出现在数值列 | `flags.csv: non_numeric`，值保留 |
| 规则写错 / 文件损坏 | 入口点捕获异常并写入 `result.json` 的 traceback，**不覆盖原始文件** |

## 依赖

纯标准库。`openpyxl` 可选（读 `.xlsx`；没有它也能处理 CSV/TSV）。
不修改 `/input` 下的原始文件——原始文件哈希写入 `result.json.input`。

## 限制

- 只做规则声明的清洗，不做统计建模/插补/预测。
- 单位换算覆盖质量浓度、物质的量浓度、质量、体积、长度、时间与温度；不识别
  未在词表中的单位（会标 `unit_incompatible`，不瞎换算）。
- 去重只按显式 `key`；没有 `key` 时不去重（避免误删近似但不同的记录）。
- 分类器对 `ND` / `<x` / 哨兵码的识别依赖 `values.py` 的词表与规则的 `sentinel_codes`；
  数据字典若用新写法，写进规则的 `sentinel_codes`，或补充 `values.py` 的 `MISSING_TOKENS`。

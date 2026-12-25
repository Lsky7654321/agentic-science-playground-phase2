"""Quality report + reconciliation against the cleaned table.

The report is always computed from the cleaned rows, never typed by hand, and
`verify` recomputes it from the written CSV files.  That is what makes the
"report matches the result table" claim checkable rather than aspirational.
"""
from __future__ import annotations

import json
import os
from typing import Optional, Sequence

from . import values as V
from .pipeline import stats_for


def summarise(applied: dict, rules: dict) -> dict:
    cleaned = applied["cleaned"]
    changes = applied["changes"]
    flags = applied["flags"]
    tables = []
    for t in cleaned:
        st = stats_for(t)
        tchanges = [c for c in changes if c.get("table") == t["key"]]
        tflags = [f for f in flags if f.get("table") == t["key"]]
        by_rule: dict[str, int] = {}
        for c in tchanges:
            rule = str(c.get("rule", "")).split(":")[0]
            by_rule[rule] = by_rule.get(rule, 0) + 1
        by_flag: dict[str, int] = {}
        for f in tflags:
            by_flag[f.get("flag", "")] = by_flag.get(f.get("flag", ""), 0) + 1
        tables.append({
            "table": t["key"],
            "rows_in": t["rows_in"],
            "rows_out": t["rows_out"],
            "rows_dropped": t["rows_dropped"],
            "columns": st["columns"],
            "changes": len(tchanges),
            "changes_by_rule": by_rule,
            "flags": len(tflags),
            "flags_by_type": by_flag,
        })
    totals = {
        "tables": len(cleaned),
        "rows_in": sum(t["rows_in"] for t in cleaned),
        "rows_out": sum(t["rows_out"] for t in cleaned),
        "rows_dropped": sum(t["rows_dropped"] for t in cleaned),
        "changes": len(changes),
        "flags": len(flags),
    }
    return {"policy": (rules or {}).get("policy", ""), "tables": tables, "totals": totals,
            "by_rule": _count(changes, "rule"), "by_flag": _count(flags, "flag")}


def _count(rows: Sequence[dict], key: str) -> dict:
    out: dict[str, int] = {}
    for r in rows:
        k = str(r.get(key, "")).split(":")[0]
        out[k] = out.get(k, 0) + 1
    return out


def report_markdown(report: dict) -> str:
    out = ["# 数据质量报告", ""]
    tot = report.get("totals", {})
    out.append(f"- 表数：{tot.get('tables')}")
    out.append(f"- 输入行数：{tot.get('rows_in')}；输出行数：{tot.get('rows_out')}；"
               f"删除重复：{tot.get('rows_dropped')}")
    out.append(f"- 单元格变更：{tot.get('changes')}；QC 标记：{tot.get('flags')}")
    out.append("")
    for t in report.get("tables", []):
        out.append(f"## {t['table']}")
        out.append("")
        out.append(f"行：{t['rows_in']} → {t['rows_out']}（重复删除 {t['rows_dropped']}）；"
                   f"变更 {t['changes']}；标记 {t['flags']}")
        out.append("")
        out.append("| 列 | n | missing | missing率 | 数值个数 | min | max | mean |")
        out.append("|---|---|---|---|---|---|---|---|")
        for col, s in (t.get("columns") or {}).items():
            out.append(f"| {col} | {s['n']} | {s['missing']} | {s['missing_rate']} | "
                       f"{s['numeric']} | {s['min']} | {s['max']} | {s['mean']} |")
        out.append("")
        if t.get("changes_by_rule"):
            out.append("变更类型：" + "，".join(f"{k}={v}" for k, v in t["changes_by_rule"].items()))
            out.append("")
        if t.get("flags_by_type"):
            out.append("QC 标记：" + "，".join(f"{k}={v}" for k, v in t["flags_by_type"].items()))
            out.append("")
    return "\n".join(out)


def verify_report(report: dict, cleaned_tables: Sequence[dict]) -> dict:
    """Recompute the numbers from the cleaned tables and compare with the report."""
    mismatches = []
    by_key = {t["key"]: t for t in cleaned_tables}
    for t in report.get("tables", []):
        src = by_key.get(t["table"])
        if src is None:
            mismatches.append({"table": t["table"], "issue": "cleaned table missing"})
            continue
        st = stats_for(src)
        if st["rows"] != t["rows_out"]:
            mismatches.append({"table": t["table"], "issue": "rows_out",
                               "report": t["rows_out"], "recomputed": st["rows"]})
        for col, s in (t.get("columns") or {}).items():
            got = st["columns"].get(col)
            if got is None:
                mismatches.append({"table": t["table"], "column": col, "issue": "column missing"})
                continue
            for k in ("n", "missing", "numeric", "min", "max", "mean"):
                if k in s and got.get(k) != s.get(k):
                    mismatches.append({"table": t["table"], "column": col, "field": k,
                                       "report": s.get(k), "recomputed": got.get(k)})
    return {"ok": not mismatches, "mismatches": mismatches[:100], "checked_tables": len(cleaned_tables)}


def write_report(out_dir: str, report: dict, applied: dict) -> None:
    with open(os.path.join(out_dir, "quality_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "quality_report.md"), "w", encoding="utf-8") as fh:
        fh.write(report_markdown(report))

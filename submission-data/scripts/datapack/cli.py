"""Command line: inspect -> rules -> apply -> verify.

    python3 scripts/run.py inspect --input /input --out /app/output
    python3 scripts/run.py apply   --input /input --out /app/output --rules /app/output/rules.json
    python3 scripts/run.py verify  --out /app/output
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import traceback
from typing import Optional

from . import io as IO
from . import pipeline as P
from . import report as R
from . import values as V


def _load(path: str, default):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return default


def _sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def _case(input_dir: str) -> dict:
    for name in ("case.json",):
        p = os.path.join(input_dir, name)
        if os.path.isfile(p):
            return _load(p, {}) or {}
    return {}


def cmd_inspect(args: argparse.Namespace) -> int:
    input_dir = args.input or "/input"
    out_dir = args.out or "/app/output"
    os.makedirs(out_dir, exist_ok=True)
    tables = IO.list_tables(input_dir)
    inv = {"input_dir": input_dir, "files": [], "tables": []}
    for name in sorted(os.listdir(input_dir)):
        p = os.path.join(input_dir, name)
        if os.path.isfile(p):
            inv["files"].append({"name": name, "bytes": os.path.getsize(p), "sha256": _sha(p)})
    for t in tables:
        hdr = t.get("header") or []
        kinds = {h: {} for h in hdr}
        for r in (t.get("rows") or [])[:5000]:
            for i, h in enumerate(hdr):
                k = V.classify(r[i] if i < len(r) else "").get("kind")
                kinds[h][k] = kinds[h].get(k, 0) + 1
        inv["tables"].append({"file": t.get("file"), "name": t.get("name"),
                              "n_rows": len(t.get("rows") or []), "n_cols": len(hdr),
                              "header": hdr, "meta": t.get("meta"), "kinds": kinds})
    with open(os.path.join(out_dir, "inventory.json"), "w", encoding="utf-8") as fh:
        json.dump(inv, fh, ensure_ascii=False, indent=2)
    plan = P.infer_plan(tables)
    with open(os.path.join(out_dir, "rules.suggested.json"), "w", encoding="utf-8") as fh:
        json.dump(plan, fh, ensure_ascii=False, indent=2)

    lines = ["# 输入清单", ""]
    for f in inv["files"]:
        lines.append(f"- `{f['name']}` — {f['bytes']} bytes — sha256 {f['sha256'][:16]}…")
    lines.append("")
    for t in inv["tables"]:
        lines.append(f"## {t['name']} — {t['n_rows']} 行 × {t['n_cols']} 列")
        lines.append(f"编码 `{t['meta'].get('encoding')}`，分隔符 `{t['meta'].get('delimiter')}`，"
                     f"mojibake 修复={t['meta'].get('mojibake_repaired')}, ragged={t['meta'].get('ragged_rows', 0)}")
        lines.append("")
        lines.append("| 列 | " + " | ".join(t["header"]) + " |")
        lines.append("|---|" + "---|" * len(t["header"]))
        lines.append("| 类别计数 | " + " | ".join(
            ",".join(f"{k}:{v}" for k, v in (t["kinds"].get(h) or {}).items()) for h in t["header"]) + " |")
        lines.append("")
    with open(os.path.join(out_dir, "inventory.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print(json.dumps({"status": "success", "tables": len(tables),
                      "rows": sum(len(t.get("rows") or []) for t in tables),
                      "out": out_dir,
                      "next": "edit rules.json (see rules.suggested.json), then: apply"}, indent=2))
    return 0


def _write_changes(out_dir: str, changes: list[dict]) -> None:
    cols = ["table", "row", "column", "original", "cleaned", "rule", "factor", "note"]
    with open(os.path.join(out_dir, "changes.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for c in changes:
            w.writerow({k: c.get(k, "") for k in cols})


def _write_flags(out_dir: str, flags: list[dict]) -> None:
    cols = ["table", "row", "column", "value", "flag", "range"]
    with open(os.path.join(out_dir, "flags.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for f in flags:
            w.writerow({k: (json.dumps(f.get(k)) if k == "range" and f.get(k) is not None
                            else f.get(k, "")) for k in cols})


def cmd_apply(args: argparse.Namespace) -> int:
    input_dir = args.input or "/input"
    out_dir = args.out or "/app/output"
    os.makedirs(out_dir, exist_ok=True)
    case = _case(input_dir)
    tables = IO.list_tables(input_dir)
    rules_path = args.rules or os.path.join(out_dir, "rules.json")
    rules = _load(rules_path, None)
    if not rules:
        # the platform ships the per-metric unit/QC rules with the input; use them
        cands = [os.path.join(input_dir, "rules.json")]
        try:
            cands += [os.path.join(input_dir, n) for n in sorted(os.listdir(input_dir))
                      if "rule" in n.lower() and n.lower().endswith(".json")]
        except OSError:
            pass
        for cand in cands:
            if os.path.isfile(cand):
                rules = _load(cand, None)
                if rules:
                    rules_path = cand
                    break
    if not rules:
        rules = P.infer_plan(tables)
        with open(os.path.join(out_dir, "rules.suggested.json"), "w", encoding="utf-8") as fh:
            json.dump(rules, fh, ensure_ascii=False, indent=2)

    try:
        applied = P.apply(tables, rules)
    except Exception as exc:                 # noqa: BLE001
        _blocked(out_dir, case, f"apply failed: {type(exc).__name__}: {exc}")
        return 1

    cleaned_dir = os.path.join(out_dir, "cleaned")
    os.makedirs(cleaned_dir, exist_ok=True)
    for t in applied["cleaned"]:
        safe = (t["name"] or "table").replace("/", "_").replace("\\", "_")
        if not safe.lower().endswith(".csv"):
            safe += ".cleaned.csv"
        else:
            safe = safe.rsplit(".", 1)[0] + ".cleaned.csv"
        IO.write_csv(os.path.join(cleaned_dir, safe), t["header"], t["rows"])
        t["cleaned_file"] = f"cleaned/{safe}"

    _write_changes(out_dir, applied["changes"])
    _write_flags(out_dir, applied["flags"])
    report = R.summarise(applied, rules)
    R.write_report(out_dir, report, applied)
    verify = R.verify_report(report, applied["cleaned"])

    inv = []
    for name in sorted(os.listdir(input_dir)):
        p = os.path.join(input_dir, name)
        if os.path.isfile(p):
            inv.append({"name": name, "bytes": os.path.getsize(p), "sha256": _sha(p)})

    result = {
        "schema_version": "data-cleanse/1.0",
        "case_id": case.get("case_id"),
        "status": "success" if verify["ok"] else "partial",
        "status_reason": ("cleaned tables written; report reconciles with the cleaned table"
                          if verify["ok"] else "report does not reconcile with the cleaned table"),
        "input": inv,
        "outputs": {
            "cleaned_tables": [t.get("cleaned_file") for t in applied["cleaned"]],
            "changes": "changes.csv",
            "flags": "flags.csv",
            "quality_report": "quality_report.json",
            "quality_report_md": "quality_report.md",
            "rules": os.path.basename(rules_path) if os.path.exists(rules_path) else "rules.suggested.json",
        },
        "counts": report["totals"],
        "tables": report["tables"],
        "checks": {"report_reconciles": verify["ok"], "mismatches": verify["mismatches"],
                   "rules_used": bool(rules_path and os.path.exists(rules_path))},
        "uncertainty": [{"what": "out_of_range", "detail": f.get("flag"),
                         "table": f.get("table"), "row": f.get("row"), "column": f.get("column"),
                         "value": f.get("value")}
                        for f in applied["flags"][:200]],
        "contract": _contract(case, report, applied),
    }
    with open(os.path.join(out_dir, "result.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    print(json.dumps({"status": result["status"], "tables": report["totals"]["tables"],
                      "rows_in": report["totals"]["rows_in"],
                      "rows_out": report["totals"]["rows_out"],
                      "changes": report["totals"]["changes"], "flags": report["totals"]["flags"],
                      "report_reconciles": verify["ok"],
                      "out": os.path.join(out_dir, "result.json")}, indent=2))
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    out_dir = args.out or "/app/output"
    report = _load(os.path.join(out_dir, "quality_report.json"), {})
    tables = []
    cleaned_dir = os.path.join(out_dir, "cleaned")
    if os.path.isdir(cleaned_dir):
        for name in sorted(os.listdir(cleaned_dir)):
            if name.endswith(".csv"):
                t = IO.read_text_table(os.path.join(cleaned_dir, name))
                t["key"] = name[:-4].rsplit(".cleaned", 1)[0] if ".cleaned" in name else name[:-4]
                t["name"] = name
                tables.append(t)
    res = R.verify_report(report, tables)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["ok"] else 1


def _contract(case: dict, report: dict, applied: dict) -> dict:
    raw = (case or {}).get("output_contract") or {}
    if not isinstance(raw, dict):
        raw = {}
    values = {
        "quality_report": report,
        "report": report,
        "cleaned_tables": [t.get("cleaned_file") for t in applied["cleaned"]],
        "changes": applied["changes"],
        "flags": applied["flags"],
        "tables": report["tables"],
        "counts": report["totals"],
    }
    fields, unmapped = {}, []
    for key in raw:
        low = str(key).lower()
        if low in values:
            fields[key] = values[low]
        else:
            fields[key] = None
            unmapped.append({"field": key, "reason": "semantic field; fill from cleaned tables/report"})
    return {"fields": fields, "unmapped": unmapped, "contract_keys": list(raw.keys())}


def _blocked(out_dir: str, case: dict, reason: str, status: str = "cannot_determine") -> None:
    payload = {"schema_version": "data-cleanse/1.0", "case_id": case.get("case_id"),
               "status": status, "status_reason": reason,
               "uncertainty": [{"what": "no_input", "detail": reason}]}
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "result.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print(reason, file=sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="data-cleanse")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("inspect")
    a.add_argument("--input", default="/input")
    a.add_argument("--out", default="/app/output")
    a.set_defaults(func=cmd_inspect)

    b = sub.add_parser("apply")
    b.add_argument("--input", default="/input")
    b.add_argument("--out", default="/app/output")
    b.add_argument("--rules", default=None)
    b.set_defaults(func=cmd_apply)

    c = sub.add_parser("verify")
    c.add_argument("--out", default="/app/output")
    c.set_defaults(func=cmd_verify)
    return p


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args) or 0)

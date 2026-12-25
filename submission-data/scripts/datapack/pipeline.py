"""The cleaning pipeline: classify every cell, log every change, never impute.

Rules live in an external JSON file (rules.json).  For each table it declares:

    key            columns that identify a record (for duplicate detection)
    columns        per-column: unit -> to_unit, QC range, sentinel codes, type

Every modification to a cell is written to changes.csv as
(table, row, column, original, cleaned, rule).  Nothing is inferred: a missing
or invalid value becomes empty and stays empty.  Out-of-range values are kept
and flagged, not deleted.

Default policy when a column has no rule: classify it (number / missing /
sentinel / below_lod), normalise numbers to plain decimal, do not convert units,
do not range-check.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Optional

from . import values as V

POLICY_VERSION = "cleanse-rules/1"


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _col_key(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip())


def infer_plan(tables) -> dict:
    """A first-pass rules.json: column types, candidate sentinels, raw units."""
    plan = {"policy": POLICY_VERSION, "tables": {}}
    for t in tables:
        fname = t.get("file") or t.get("name")
        name = t.get("name")
        key = fname if name == fname else f"{fname}#{name}"
        cols = {}
        n = max(1, len(t.get("rows") or []))
        for i, h in enumerate(t.get("header") or []):
            vals = [r[i] if i < len(r) else "" for r in (t.get("rows") or [])]
            kinds = [V.classify(v)["kind"] for v in vals]
            numeric = sum(1 for k in kinds if k == "number") / n
            missing = sum(1 for k in kinds if k in ("missing", "sentinel", "below_lod")) / n
            spec = {"type": "number" if numeric >= 0.5 else "text"}
            sents = sorted({v for v in (V.classify(x)["value"] for x in vals)
                            if v in V.DEFAULT_SENTINELS})
            if sents:
                spec["sentinel_codes"] = sents
            # a unit written into the header, e.g. "conc (mg/L)"
            m = re.search(r"[\(\[]\s*([^\)\]]+)\s*[\)\]]\s*$", h or "")
            if m and V.unit_info(m.group(1)):
                spec["unit"] = m.group(1).strip()
            cols[h] = spec
        plan["tables"][key] = {"file": fname, "name": name, "key": [], "columns": cols}
    return plan


def _lookup(rule_map: dict, header: list[str], col: str):
    if not rule_map:
        return {}
    if col in rule_map:
        return rule_map[col] or {}
    low = {k.lower(): v for k, v in rule_map.items()}
    return low.get(col.lower(), {}) or {}


def _numeric_text(v: float) -> str:
    """Plain decimal, 12 significant digits: 0.0031 not 0.0031000000000000003."""
    if v == int(v) and abs(v) < 1e15:
        return str(int(v))
    return format(float(v), ".12g")


def apply(tables, rules: dict) -> dict:
    """Return cleaned tables plus a cell-level change log and QC flags."""
    rmap = (rules or {}).get("tables") or {}
    changes: list[dict] = []
    flags: list[dict] = []
    cleaned: list[dict] = []

    for t in tables:
        fname = t.get("file") or t.get("name")
        name = t.get("name")
        key = fname if name == fname else f"{fname}#{name}"
        tr = rmap.get(key) or rmap.get(fname) or {}
        header = list(t.get("header") or [])
        rows = [list(r) for r in (t.get("rows") or [])]
        col_rules = tr.get("columns") or {}
        out_rows: list[list[str]] = []
        keep_seen: dict[tuple, int] = {}
        dropped = 0
        dedupe_key = tr.get("key") or []

        for ri, row in enumerate(rows):
            new_row: list[str] = []
            for ci, h in enumerate(header):
                raw = row[ci] if ci < len(row) else ""
                n_before = len(changes)
                rule = _lookup(col_rules, header, h)
                stype = (rule.get("type") or "auto").lower()
                sents = rule.get("sentinel_codes")
                cl = V.classify(raw, set(sents) if sents else None)
                kind, val = cl["kind"], cl["value"]

                if stype == "text":
                    new = raw.strip()
                elif kind == "number":
                    new = _numeric_text(val)
                    unit_from = rule.get("unit")
                    unit_to = rule.get("to_unit")
                    if unit_from and unit_to and unit_from != unit_to:
                        r = V.convert(val, unit_from, unit_to)
                        if r is None:
                            flags.append({"table": key, "row": ri + 1, "column": h,
                                          "value": raw, "flag": "unit_incompatible"})
                        else:
                            val, factor = r
                            new = _numeric_text(val)
                            if new != _numeric_text(cl["value"]):
                                changes.append({"table": key, "row": ri + 1, "column": h,
                                                "original": raw, "cleaned": new,
                                                "rule": f"unit:{unit_from}->{unit_to}",
                                                "factor": repr(factor)})
                    if rule.get("range") and val is not None:
                        lo, hi = rule["range"]
                        if (lo is not None and val < lo) or (hi is not None and val > hi):
                            flags.append({"table": key, "row": ri + 1, "column": h,
                                          "value": new, "flag": "out_of_range",
                                          "range": [lo, hi]})
                elif kind in ("missing", "sentinel", "below_lod"):
                    new = ""
                    if raw.strip() != "":
                        changes.append({"table": key, "row": ri + 1, "column": h,
                                        "original": raw, "cleaned": "",
                                        "rule": kind,
                                        "note": cl.get("note", "")})
                else:
                    new = raw.strip()
                    if stype == "number":
                        flags.append({"table": key, "row": ri + 1, "column": h,
                                      "value": raw, "flag": "non_numeric"})
                if new != raw and len(changes) == n_before:
                    changes.append({"table": key, "row": ri + 1, "column": h,
                                    "original": raw, "cleaned": new,
                                    "rule": "number_normalised" if kind == "number"
                                            else "normalise_whitespace"})
                new_row.append(new)

            if dedupe_key and tr.get("dedupe", True):
                kvals = []
                for kc in dedupe_key:
                    if kc in header:
                        v = new_row[header.index(kc)]
                        kvals.append(v.strip().lower())
                kt = tuple(kvals)
                if any(kvals) and kt in keep_seen:
                    dropped += 1
                    changes.append({"table": key, "row": ri + 1, "column": "<row>",
                                    "original": "|".join(row)[:200], "cleaned": "",
                                    "rule": f"duplicate_of_row:{keep_seen[kt] + 1}"})
                    continue
                if any(kvals):
                    keep_seen.setdefault(kt, len(out_rows))
            out_rows.append(new_row)

        cleaned.append({"file": fname, "name": name, "key": key, "header": header,
                        "rows": out_rows, "rows_in": len(rows), "rows_out": len(out_rows),
                        "rows_dropped": dropped})
    return {"cleaned": cleaned, "changes": changes, "flags": flags}


def stats_for(table: dict, meta: dict | None = None) -> dict:
    """Column statistics computed from the *cleaned* rows only."""
    header = table.get("header") or []
    rows = table.get("rows") or []
    n = len(rows)
    cols = {}
    for i, h in enumerate(header):
        vals = [r[i] if i < len(r) else "" for r in rows]
        nonempty = [v for v in vals if v != ""]
        nums = []
        for v in nonempty:
            x = V.parse_number(v)
            if x is not None:
                nums.append(x)
        cols[h] = {
            "n": n,
            "missing": n - len(nonempty),
            "missing_rate": round((n - len(nonempty)) / n, 4) if n else None,
            "numeric": len(nums),
            "non_numeric": len(nonempty) - len(nums),
            "min": min(nums) if nums else None,
            "max": max(nums) if nums else None,
            "mean": round(sum(nums) / len(nums), 6) if nums else None,
        }
    return {"rows": n, "columns": cols}

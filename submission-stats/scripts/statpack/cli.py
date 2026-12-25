"""Command line: inventory -> describe / compare / sql -> result.json.

    python3 scripts/run.py inventory --input /input --out /app/output
    python3 scripts/run.py describe  --input /input --table iris --value sepal_length --group species --out /app/output
    python3 scripts/run.py compare   --input /input --table iris --value sepal_length --group species --out /app/output
    python3 scripts/run.py sql       --input /input --db x.sqlite --query "SELECT ..." --out /app/output
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import sqlite3
import sys
from typing import Optional

from . import core as S


def _load_csv(path: str):
    import pandas as pd
    try:
        return pd.read_csv(path, sep=None, engine="python", encoding="utf-8-sig")
    except Exception:
        try:
            return pd.read_csv(path, sep=";", encoding="gb18030")
        except Exception:
            return pd.read_csv(path, encoding="cp1252")


def load_tables(input_dir: str) -> dict:
    """name -> pandas DataFrame, from csv/tsv/xlsx and every sqlite table."""
    import pandas as pd
    out = {}
    for p in sorted(glob.glob(os.path.join(input_dir, "*"))):
        low = p.lower()
        base = os.path.basename(p)
        if low.endswith((".csv", ".tsv")):
            try:
                out[base] = _load_csv(p)
            except Exception as exc:
                out[base] = None
                print(f"warn: {base}: {exc}", file=sys.stderr)
        elif low.endswith((".xlsx", ".xls")):
            try:
                xl = pd.read_excel(p, sheet_name=None)
                for k, v in xl.items():
                    out[f"{base}::{k}"] = v
            except Exception as exc:
                print(f"warn: {base}: {exc}", file=sys.stderr)
        elif low.endswith((".db", ".sqlite", ".sqlite3")):
            try:
                con = sqlite3.connect(p)
                for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                    try:
                        out[f"{base}::{t}"] = pd.read_sql_query(f'SELECT * FROM "{t}"', con)
                    except Exception:
                        pass
                con.close()
            except Exception as exc:
                print(f"warn: {base}: {exc}", file=sys.stderr)
    return out


def _table(tables: dict, name: str):
    if name in tables:
        return tables[name]
    for k in tables:
        if k == name or k.endswith("::" + name) or k.startswith(name + "::") or k == name + ".csv":
            return tables[k]
    raise KeyError(f"table {name!r} not found; available: {list(tables)}")


def _num(series):
    import pandas as pd
    return pd.to_numeric(series, errors="coerce").dropna().tolist()


def cmd_inventory(args) -> int:
    tables = load_tables(args.input)
    out = {"input": args.input, "tables": []}
    for name, df in tables.items():
        if df is None:
            continue
        cols = []
        for c in df.columns:
            s = df[c]
            num = s.map(lambda x: isinstance(x, (int, float)) or (isinstance(x, str) and x.replace(".", "", 1).replace("-", "", 1).isdigit()))
            cols.append({"name": str(c), "dtype": str(s.dtype), "n": int(len(s)),
                         "missing": int(s.isna().sum()), "unique": int(s.nunique(dropna=True)),
                         "numeric_like": bool(num.mean() > 0.8) if len(s) else False,
                         "sample": [str(x)[:40] for x in s.dropna().head(3).tolist()]})
        out["tables"].append({"name": name, "rows": int(df.shape[0]), "cols": int(df.shape[1]),
                              "duplicated_rows": int(df.duplicated().sum()), "columns": cols})
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "inventory.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2, default=str)
    print(json.dumps({"status": "success", "tables": len(out["tables"]),
                      "names": [t["name"] for t in out["tables"]]}, indent=2, ensure_ascii=False))
    return 0


def _grouped(df, value, group):
    import pandas as pd
    y = pd.to_numeric(df[value], errors="coerce")
    d = df.assign(_y=y)
    out = {}
    for g, sub in d.groupby(group, dropna=False):
        out[str(g)] = {"values": sub["_y"].dropna().tolist(), "n_raw": int(len(sub))}
    return out


def cmd_describe(args) -> int:
    tables = load_tables(args.input)
    df = _table(tables, args.table)
    out = {"table": args.table, "value": args.value, "groups": {}}
    if args.group and args.group in df.columns:
        groups = _grouped(df, args.value, args.group)
        for g, v in groups.items():
            out["groups"][g] = S.describe(v["values"], raw_count=v["n_raw"])
    else:
        import pandas as pd
        y = pd.to_numeric(df[args.value], errors="coerce")
        out["groups"]["all"] = S.describe(y.dropna().tolist(), raw_count=int(len(y)))
    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, "describe.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2)[:2500])
    return 0


def _test_decision(groups: dict, alpha: float) -> dict:
    vals = [g["values"] for g in groups.values()]
    names = list(groups)
    k = len(vals)
    result = {"groups": names, "k": k}
    if k == 2:
        a, b = vals
        sw_a, sw_b = S.shapiro(a), S.shapiro(b)
        normal = bool(sw_a and sw_b and sw_a["p"] > alpha and sw_b["p"] > alpha)
        lev = S.levene(a, b)
        equal_var = bool(lev["p"] is not None and lev["p"] > alpha)
        if normal:
            if equal_var:
                t, chosen = S.ttest_student(a, b), "Student t-test (equal variance)"
            else:
                t, chosen = S.ttest_welch(a, b), "Welch t-test (unequal variance)"
            eff = S.cohen_d(a, b)
            result["effect"] = eff
        else:
            mv = S.mann_whitney(a, b)
            result["test_raw"] = mv
            chosen = "Mann-Whitney U (normality rejected)"
        result["assumptions"] = {"shapiro": {"group1": sw_a, "group2": sw_b},
                                 "levene": lev, "normal": normal, "equal_variance": equal_var}
        result["test"] = chosen
        result["statistic"] = t if normal else result.get("test_raw")
    elif k > 2:
        sw = [S.shapiro(v) for v in vals]
        normal = all(s and s["p"] > alpha for s in sw)
        lev = S.levene(vals[0], vals[1]) if k == 2 else None
        if normal:
            an = S.anova(vals)
            result["test"] = "One-way ANOVA"
            result["statistic"] = an
            result["assumptions"] = {"shapiro": sw, "normal": normal}
            result["effect"] = {"eta_squared": an.get("eta_squared")}
        else:
            kw = S.kruskal(vals)
            result["test"] = "Kruskal-Wallis"
            result["statistic"] = kw
            result["assumptions"] = {"shapiro": sw, "normal": normal}
            result["effect"] = {"epsilon_squared": kw.get("epsilon_squared")}
    else:
        result["test"] = "no comparison (single group)"
    return result


def cmd_compare(args) -> int:
    tables = load_tables(args.input)
    df = _table(tables, args.table)
    groups = _grouped(df, args.value, args.group)
    dec = _test_decision(groups, args.alpha)
    if dec["k"] == 2:
        a, b = [groups[g]["values"] for g in dec["groups"]]
        d = S.cohen_d(a, b)
        dec["effect"] = dec.get("effect") or d
        dec["ci_mean_diff"] = S.bootstrap_ci(a, b, lambda x, y: S._mean(x) - S._mean(y),
                                             alpha=args.alpha)
        if d.get("d") is not None:
            dec["ci_cohen_d"] = S.bootstrap_ci(a, b, lambda x, y: S.cohen_d(x, y).get("d"),
                                               alpha=args.alpha)
        dec["descriptives"] = {dec["groups"][0]: S.describe(a),
                               dec["groups"][1]: S.describe(b)}
    out = {"table": args.table, "value": args.value, "group": args.group,
           "alpha": args.alpha, "test": dec, "groups": {g: {"n": len(v["values"])} for g, v in groups.items()},
           "decision": dec.get("test")}
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "compare.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2, default=str)
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str)[:3000])
    return 0


def cmd_sql(args) -> int:
    db = args.db
    if not os.path.isabs(db):
        cands = glob.glob(os.path.join(args.input, db))
        db = cands[0] if cands else os.path.join(args.input, db)
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    try:
        cur = con.execute(args.query)
        rows = [dict(r) for r in cur.fetchall()]
        # schema
        names = [d[0] for d in (cur.description or [])]
        out = {"db": os.path.basename(db), "query": args.query, "columns": names,
               "n_rows": len(rows), "rows": rows[:200]}
        os.makedirs(args.out, exist_ok=True)
        with open(os.path.join(args.out, "query_result.json"), "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2, default=str)
        print(json.dumps({"n_rows": len(rows), "columns": names,
                          "rows": rows[:5]}, ensure_ascii=False, indent=2, default=str)[:1500])
        return 0
    except Exception as exc:
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1
    finally:
        con.close()


def build_parser():
    p = argparse.ArgumentParser(prog="stat-report")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("inventory")
    a.add_argument("--input", default="/input")
    a.add_argument("--out", default="/app/output")
    a.set_defaults(func=cmd_inventory)
    b = sub.add_parser("describe")
    b.add_argument("--input", default="/input")
    b.add_argument("--out", default="/app/output")
    b.add_argument("--table", required=True)
    b.add_argument("--value", required=True)
    b.add_argument("--group", default=None)
    b.set_defaults(func=cmd_describe)
    c = sub.add_parser("compare")
    c.add_argument("--input", default="/input")
    c.add_argument("--out", default="/app/output")
    c.add_argument("--table", required=True)
    c.add_argument("--value", required=True)
    c.add_argument("--group", required=True)
    c.add_argument("--alpha", type=float, default=0.05)
    c.set_defaults(func=cmd_compare)
    d = sub.add_parser("sql")
    d.add_argument("--input", default="/input")
    d.add_argument("--out", default="/app/output")
    d.add_argument("--db", required=True)
    d.add_argument("--query", required=True)
    d.set_defaults(func=cmd_sql)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args) or 0)

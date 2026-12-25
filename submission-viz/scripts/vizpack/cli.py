"""Command line: inventory -> chart | auto -> verify.

    python3 scripts/run.py inventory --input /input --out /app/output
    python3 scripts/run.py chart --input /input --out /app/output --table iris \
            --kind box --value sepal_length --group species
    python3 scripts/run.py auto --input /input --out /app/output --table iris
    python3 scripts/run.py verify --out /app/output
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import sqlite3
import sys

from . import svg as V


def load_tables(input_dir: str) -> dict:
    import pandas as pd
    out = {}
    for p in sorted(glob.glob(os.path.join(input_dir, "*"))):
        low = p.lower(); base = os.path.basename(p)
        try:
            if low.endswith((".csv", ".tsv")):
                try:
                    out[base] = pd.read_csv(p, sep=None, engine="python", encoding="utf-8-sig")
                except Exception:
                    try:
                        out[base] = pd.read_csv(p, sep=";", encoding="gb18030")
                    except Exception:
                        out[base] = pd.read_csv(p, encoding="cp1252")
            elif low.endswith((".xlsx", ".xls")):
                xl = pd.read_excel(p, sheet_name=None)
                for k, v in xl.items():
                    out[f"{base}::{k}"] = v
            elif low.endswith((".db", ".sqlite", ".sqlite3")):
                con = sqlite3.connect(p)
                for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                    out[f"{base}::{t}"] = pd.read_sql_query(f'SELECT * FROM "{t}"', con)
                con.close()
        except Exception as exc:            # noqa: BLE001
            print(f"warn: {base}: {exc}", file=sys.stderr)
    return out


def _table(tables, name):
    if name in tables:
        return tables[name]
    for k in tables:
        if k == name or k.endswith("::" + name) or k.startswith(name + "::") or k == name + ".csv":
            return tables[k]
    raise KeyError(f"table {name!r} not found; available: {list(tables)}")


def _numeric_cols(df):
    import pandas as pd
    out = []
    for c in df.columns:
        y = pd.to_numeric(df[c], errors="coerce")
        if len(y.dropna()) >= 2 and y.notna().mean() > 0.6:
            out.append(str(c))
    return out


def _categorical_cols(df):
    import pandas as pd
    out = []
    for c in df.columns:
        nu = df[c].nunique(dropna=True)
        if 1 < nu <= 12 and str(df[c].dtype) not in ("float64", "int64"):
            out.append(str(c))
    return out


def cmd_inventory(args) -> int:
    tables = load_tables(args.input)
    out = {"input": args.input, "tables": []}
    for name, df in tables.items():
        out["tables"].append({"name": name, "rows": int(df.shape[0]), "cols": int(df.shape[1]),
                              "duplicated_rows": int(df.duplicated().sum()),
                              "numeric": _numeric_cols(df), "categorical": _categorical_cols(df),
                              "columns": [{"name": str(c), "dtype": str(df[c].dtype),
                                           "missing": int(df[c].isna().sum()),
                                           "unique": int(df[c].nunique(dropna=True))} for c in df.columns]})
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "inventory.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"status": "success", "tables": [t["name"] for t in out["tables"]]}, ensure_ascii=False))
    return 0


def _fig_dir(out):
    d = os.path.join(out, "figures")
    os.makedirs(d, exist_ok=True)
    return d


def _record(out, rec):
    path = os.path.join(out, "figures.json")
    data = []
    if os.path.exists(path):
        try:
            data = json.load(open(path, encoding="utf-8"))
        except Exception:
            data = []
    data = [r for r in data if r.get("file") != rec.get("file")] + [rec]
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    return rec


def _clean_num(series):
    import pandas as pd
    return pd.to_numeric(series, errors="coerce").dropna().tolist()


def cmd_chart(args) -> int:
    import pandas as pd
    tables = load_tables(args.input)
    df = _table(tables, args.table)
    fid = _fig_dir(args.out)
    kind = args.kind
    base = os.path.join(fid, f"{kind}_{args.value or args.y or 'corr'}"
                        + (f"_by_{args.group}" if args.group else "") + ".svg")
    n = int(df.shape[0])
    rec = {"file": os.path.relpath(base, args.out), "kind": kind, "table": args.table,
           "x": args.x, "y": args.y, "group": args.group, "n_rows": n}
    if kind == "box":
        g = args.group or (args.x or "")
        groups = {}
        for k, sub in df.groupby(g, dropna=True):
            groups[str(k)] = _clean_num(sub[args.y])
        V.box_plot(groups, args.y, f"{args.y} by {g}", base, note=f"n={n} rows; median, IQR, 1.5xIQR whiskers; outliers shown")
        rec.update({"x": g, "y": args.y, "encoding": "x=category, y=value; box=quartiles, line=median, dots=outliers"})
    elif kind == "bar":
        g = args.group or (args.x or "")
        tmp = df.assign(_y=pd.to_numeric(df[args.y], errors="coerce"))
        st = tmp.groupby(g)["_y"].agg(["mean", "std", "count"]).dropna()
        V.bar_chart(list(st.index.astype(str)), st["mean"].tolist(), args.y,
                    f"mean {args.y} by {g}", base,
                    errors=[None if pd.isna(s) else float(s) / math.sqrt(c)
                            for s, c in zip(st["std"], st["count"])],
                    note=f"n={n}; bar=mean, whisker=±SEM (sd/sqrt(n))")
        rec.update({"x": g, "y": args.y, "encoding": "x=category, y=mean; whisker=±SEM"})
    elif kind == "hist":
        V.histogram(_clean_num(df[args.y]), args.y, f"distribution of {args.y}", base,
                    note=f"n={n} rows; missing skipped, not filled")
        rec.update({"y": args.y, "encoding": "x=value bins, y=count"})
    elif kind == "scatter":
        xs = pd.to_numeric(df[args.x], errors="coerce"); ys = pd.to_numeric(df[args.y], errors="coerce")
        m = xs.notna() & ys.notna()
        V.scatter(xs[m].tolist(), ys[m].tolist(), args.x, args.y, f"{args.y} vs {args.x}", base,
                  note=f"n={int(m.sum())} complete pairs of {n}; dashed=least-squares line")
        rec.update({"x": args.x, "y": args.y, "encoding": "x=value, y=value; dot=observation"})
    elif kind == "line":
        xs = pd.to_numeric(df[args.x], errors="coerce"); ys = pd.to_numeric(df[args.y], errors="coerce")
        m = xs.notna() & ys.notna()
        V.line_chart(xs[m].tolist(), ys[m].tolist(), args.x, args.y, f"{args.y} over {args.x}", base,
                     note=f"n={int(m.sum())} points")
        rec.update({"x": args.x, "y": args.y, "encoding": "x=value, y=value; connected points"})
    elif kind == "heatmap":
        cols = _numeric_cols(df)
        import pandas as pd
        cm = df[cols].apply(pd.to_numeric, errors="coerce").corr(method="pearson")
        matrix = [[None if (isinstance(v, float) and math.isnan(v)) else float(v) for v in row]
                  for row in cm.values.tolist()]
        V.heatmap(matrix, cols, "Pearson correlation matrix", base,
                  note=f"n={n} rows; pairwise complete observations")
        rec.update({"encoding": "cell=Pearsons r; blue=low red=high", "columns": cols})
    else:
        raise SystemExit(f"unknown kind {kind}")
    _record(args.out, rec)
    print(json.dumps({"status": "success", "file": rec["file"]}, ensure_ascii=False))
    return 0


def cmd_auto(args) -> int:
    import pandas as pd
    tables = load_tables(args.input)
    df = _table(tables, args.table)
    nums = _numeric_cols(df); cats = _categorical_cols(df)
    made = []
    for y in nums[:4]:
        made.append(os.path.join(args.out, "figures", f"hist_{y}.svg"))
    # histogram needs the real chart call; do it directly
    from types import SimpleNamespace
    for y in nums[:4]:
        cmd_chart(SimpleNamespace(input=args.input, out=args.out, table=args.table,
                                  kind="hist", value=y, x=None, y=y, group=None))
    if cats:
        g = cats[0]
        for y in nums[:2]:
            cmd_chart(SimpleNamespace(input=args.input, out=args.out, table=args.table,
                                      kind="box", value=None, x=g, y=y, group=g))
    if len(nums) >= 2:
        cmd_chart(SimpleNamespace(input=args.input, out=args.out, table=args.table,
                                  kind="heatmap", value=None, x=None, y=None, group=None))
    recs = json.load(open(os.path.join(args.out, "figures.json"), encoding="utf-8"))
    print(json.dumps({"status": "success", "figures": len(recs)}, ensure_ascii=False))
    return 0


def cmd_verify(args) -> int:
    import xml.etree.ElementTree as ET
    path = os.path.join(args.out, "figures.json")
    recs = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    problems = []
    for r in recs:
        p = os.path.join(args.out, r["file"])
        if not os.path.exists(p):
            problems.append({"file": r["file"], "problem": "missing"})
            continue
        try:
            root = ET.parse(p).getroot()
            if not root.tag.endswith("svg"):
                problems.append({"file": r["file"], "problem": "not svg"})
            texts = [t.text for t in root.iter("{http://www.w3.org/2000/svg}text") if t.text]
            if len(texts) < 3:
                problems.append({"file": r["file"], "problem": "no axis labels"})
        except Exception as exc:
            problems.append({"file": r["file"], "problem": f"invalid svg: {exc}"})
    out = {"figures": len(recs), "ok": not problems, "problems": problems}
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "verify.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


def build_parser():
    p = argparse.ArgumentParser(prog="viz-report")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("inventory"); a.add_argument("--input", default="/input"); a.add_argument("--out", default="/app/output"); a.set_defaults(func=cmd_inventory)
    b = sub.add_parser("chart")
    for k, d in (("input", "/input"), ("out", "/app/output"), ("table", None), ("kind", None),
                 ("value", None), ("x", None), ("y", None), ("group", None)):
        b.add_argument("--" + k, default=d)
    b.set_defaults(func=cmd_chart)
    c = sub.add_parser("auto"); c.add_argument("--input", default="/input"); c.add_argument("--out", default="/app/output"); c.add_argument("--table", required=True); c.set_defaults(func=cmd_auto)
    d = sub.add_parser("verify"); d.add_argument("--out", default="/app/output"); d.set_defaults(func=cmd_verify)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args) or 0)

"""Multi-step analysis orchestration.

steps: inventory -> describe -> assumption check -> test -> effect size + CI
       -> figure -> report.  Every step records its input, method and result.
"""
from __future__ import annotations

import glob
import json
import math
import os
import sqlite3
import sys

from . import core as S
from . import svg as V
from .statcli import _grouped, _test_decision


def load_tables(input_dir):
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
                for k, v in pd.read_excel(p, sheet_name=None).items():
                    out[f"{base}::{k}"] = v
            elif low.endswith((".db", ".sqlite", ".sqlite3")):
                con = sqlite3.connect(p)
                for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                    out[f"{base}::{t}"] = pd.read_sql_query(f'SELECT * FROM "{t}"', con)
                con.close()
        except Exception as exc:      # noqa: BLE001
            print(f"warn {base}: {exc}", file=sys.stderr)
    return out


def _numeric_cols(df):
    import pandas as pd
    out = []
    for c in df.columns:
        y = pd.to_numeric(df[c], errors="coerce")
        if len(y.dropna()) >= 3 and y.notna().mean() > 0.6:
            out.append(str(c))
    return out


def _categorical_cols(df):
    out = []
    for c in df.columns:
        nu = df[c].nunique(dropna=True)
        if 1 < nu <= 8 and str(df[c].dtype) not in ("float64", "int64"):
            out.append(str(c))
    return out


def interpret(dec, alpha):
    st = dec.get("statistic") or {}
    p = st.get("p")
    name = dec.get("test")
    eff = dec.get("effect") or {}
    if p is None:
        return f"{name}: p 不可计算（{st.get('note', '样本或方差不足')}）"
    sig = "差异有统计学意义" if p <= alpha else "未达统计学显著"
    size = ""
    if eff.get("d") is not None:
        dd = abs(eff["d"]); size = "；效应量 d=%.2f（%s）" % (dd, "小" if dd < .2 else "中" if dd < .5 else "大" if dd < .8 else "很大")
    elif eff.get("eta_squared") is not None:
        size = "；η²=%.3f" % eff["eta_squared"]
    elif eff.get("rank_biserial") is not None:
        size = "；rank-biserial=%.3f" % eff["rank_biserial"]
    elif eff.get("epsilon_squared") is not None:
        size = "；ε²=%.3f" % eff["epsilon_squared"]
    return f"{name}: p={p:g}，{sig}{size}"


def run(input_dir, out_dir, alpha=0.05, max_tables=4):
    import pandas as pd
    os.makedirs(out_dir, exist_ok=True)
    fig_dir = os.path.join(out_dir, "figures"); os.makedirs(fig_dir, exist_ok=True)
    tables = load_tables(input_dir)
    inv, analyses, figures, steps = [], [], [], []

    for name, df in list(tables.items())[:max_tables]:
        n = int(df.shape[0])
        nums, cats = _numeric_cols(df), _categorical_cols(df)
        inv.append({"table": name, "rows": n, "cols": int(df.shape[1]),
                    "duplicated_rows": int(df.duplicated().sum()),
                    "missing_total": int(df.isna().sum().sum()),
                    "numeric": nums, "categorical": cats})
        steps.append({"step": "inventory", "table": name, "rows": n,
                      "numeric": nums, "categorical": cats})
        rec = {"table": name, "n": n, "describe": {}, "tests": []}
        for c in nums[:4]:
            rec["describe"][c] = S.describe(pd.to_numeric(df[c], errors="coerce").dropna().tolist(), raw_count=n)
        steps.append({"step": "describe", "table": name, "columns": list(rec["describe"])})

        for c in nums[:2]:
            for g in cats[:1]:
                groups = _grouped(df, c, g)
                if len(groups) < 2 or any(len(v["values"]) < 2 for v in groups.values()):
                    continue
                dec = _test_decision(groups, alpha)
                if dec.get("k") == 2:
                    a, b = [groups[x]["values"] for x in dec["groups"]]
                    dec["ci_mean_diff"] = S.bootstrap_ci(a, b, lambda x, y: S._mean(x) - S._mean(y), alpha=alpha)
                    if dec.get("effect", {}).get("d") is not None:
                        dec["ci_cohen_d"] = S.bootstrap_ci(a, b, lambda x, y: S.cohen_d(x, y).get("d"), alpha=alpha)
                dec["interpretation"] = interpret(dec, alpha)
                rec["tests"].append({"value": c, "group": g, "decision": dec})
                steps.append({"step": "infer", "table": name, "value": c, "group": g,
                              "test": dec.get("test"), "p": (dec.get("statistic") or {}).get("p")})

        # figures: chart choice by data shape
        for c in nums[:2]:
            p = os.path.join(fig_dir, f"hist_{name}_{c}.svg".replace("::", "_"))
            V.histogram(pd.to_numeric(df[c], errors="coerce").dropna().tolist(), c,
                        f"distribution of {c} ({name})", p, note=f"n={n} rows; missing skipped")
            figures.append({"file": os.path.relpath(p, out_dir), "kind": "hist", "table": name, "y": c,
                            "why": "distribution of a numeric variable"})
        if cats and nums:
            g = cats[0]
            for c in nums[:1]:
                groups = {str(k): [v for v in pd.to_numeric(sub[c], errors="coerce").dropna().tolist()]
                          for k, sub in df.groupby(g, dropna=True)}
                p = os.path.join(fig_dir, f"box_{name}_{c}_by_{g}.svg".replace("::", "_"))
                V.box_plot(groups, c, f"{c} by {g}", p,
                           note=f"n={n}; box=Q1-Q3, line=median, whiskers=1.5xIQR, dots=outliers")
                figures.append({"file": os.path.relpath(p, out_dir), "kind": "box", "table": name,
                                "x": g, "y": c, "why": "compare a numeric variable across groups"})
        if len(nums) >= 2:
            cm = df[nums].apply(pd.to_numeric, errors="coerce").corr().fillna(None)
            p = os.path.join(fig_dir, f"heatmap_{name}.svg".replace("::", "_"))
            V.heatmap(cm.values.tolist(), nums, f"Pearson correlation ({name})", p,
                      note=f"n={n} rows; pairwise complete; no significance claimed")
            figures.append({"file": os.path.relpath(p, out_dir), "kind": "heatmap", "table": name,
                            "why": "pairwise correlation of numeric variables"})
        analyses.append(rec)

    with open(os.path.join(out_dir, "inventory.json"), "w", encoding="utf-8") as fh:
        json.dump({"tables": inv}, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "analysis.json"), "w", encoding="utf-8") as fh:
        json.dump({"alpha": alpha, "tables": analyses}, fh, ensure_ascii=False, indent=2, default=str)
    with open(os.path.join(out_dir, "figures.json"), "w", encoding="utf-8") as fh:
        json.dump(figures, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "steps.json"), "w", encoding="utf-8") as fh:
        json.dump(steps, fh, ensure_ascii=False, indent=2)

    md = ["# 多步骤分析报告", "", f"alpha = {alpha}", ""]
    for rec in analyses:
        md.append(f"## {rec['table']} (n={rec['n']})")
        md.append("")
        for c, d in rec["describe"].items():
            md.append(f"- **{c}**: n={d['n']} missing={d['missing']} mean={d['mean']} sd={d['sd']} "
                      f"median={d['median']} IQR=[{d['q1']}, {d['q3']}] outliers={d.get('n_outliers_iqr')}")
        for t in rec["tests"]:
            md.append(f"- test {t['value']} ~ {t['group']}: {t['decision'].get('interpretation')}")
        md.append("")
    with open(os.path.join(out_dir, "analysis.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md))

    summary = {"tables": len(analyses), "figures": len(figures), "tests": sum(len(r["tests"]) for r in analyses)}
    result = {"schema_version": "multi-analysis/1.0", "case_id": None, "status": "success",
              "status_reason": "inventory, describe, tests, effect sizes and figures produced",
              "summary": summary, "steps": steps, "figures": figures,
              "outputs": {"inventory": "inventory.json", "analysis": "analysis.json",
                          "figures": "figures.json", "report": "analysis.md"},
              "uncertainty": [{"what": "multiple_comparisons",
                               "detail": "各检验未做多重比较校正，探索性结果需校正后再作确证"}]}
    with open(os.path.join(out_dir, "result.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    return result

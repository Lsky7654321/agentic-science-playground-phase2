"""Validate the series style config, asset map and figure manifest.

Usage: python3 scripts/stylecheck.py [--style style.json] [--map asset-map.json] [--figures figures.json]
Exit 0 when consistent; prints the problems otherwise.
"""
from __future__ import annotations
import argparse, json, re, sys

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def load(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception as e:
        return {"__error__": str(e)}


def check(style, amap, figs):
    problems = []
    pal = style.get("palette") or []
    if not pal:
        problems.append("style.palette is empty")
    for c in pal:
        if not HEX.match(str(c)):
            problems.append("palette entry not hex: %r" % (c,))
    for k in ("fonts", "stroke", "canvas"):
        if not style.get(k):
            problems.append("style.%s missing" % k)
    pal_set = set(pal)
    for m in (amap.get("mappings") or []):
        for k in ("figure_id", "stage", "asset_id"):
            if not m.get(k):
                problems.append("asset-map entry missing %s: %r" % (k, m))
    for f in (figs.get("figures") or []):
        if not f.get("id") or not f.get("svg"):
            problems.append("figure missing id/svg: %r" % (f,))
        if f.get("node_count") is None:
            problems.append("figure %s has no node_count" % f.get("id"))
        for col in (f.get("palette_used") or []):
            if col not in pal_set and col not in pal:
                problems.append("figure %s uses colour outside palette: %s" % (f.get("id"), col))
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", default="style.json")
    ap.add_argument("--map", default="asset-map.json")
    ap.add_argument("--figures", default="figures.json")
    a = ap.parse_args()
    style, amap, figs = load(a.style), load(a.map), load(a.figures)
    for name, d in (("style", style), ("asset-map", amap), ("figures", figs)):
        if "__error__" in d:
            print(json.dumps({"ok": False, "problem": "%s: %s" % (name, d["__error__"])}))
            return 1
    problems = check(style, amap, figs)
    print(json.dumps({"ok": not problems, "problems": problems,
                      "figures": len(figs.get("figures") or []),
                      "mappings": len(amap.get("mappings") or [])}, ensure_ascii=False, indent=2))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())

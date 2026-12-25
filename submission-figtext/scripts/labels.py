"""Label ledger checker for figure text correction and bilingual layout.

Usage: python3 scripts/labels.py check --labels labels.json --out /app/output

labels.json:
  {"labels":[{"id":"L1","old_text":"Percision","new_text":"Precision","lang":"en",
              "font_size":12,"box_width":120,"must_keep":["µg/mL"]}]}

Checks per label: forbidden symbol spellings, language version, estimated width
(0.55 x font size per character), and suggests line breaks at safe points.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

CJK = re.compile(r"[\u4e00-\u9fff]")
LATIN = re.compile(r"[A-Za-z]")


def est_width(text: str, font_size: float) -> float:
    w = 0.0
    for ch in text:
        w += font_size * (0.95 if CJK.match(ch) else 0.55)
    return w


def symbol_problems(text: str) -> list:
    out = []
    if re.search(r"(?<![A-Za-z])[uμ]g/", text) and "µg/" not in text and "μg/" not in text:
        out.append("unit written with u instead of µ (µg/mL)")
    if re.search(r"\b\d+\s*degC\b", text) or re.search(r"\b\d+\s*C\b(?!O)", text):
        out.append("temperature degree sign missing (should be °C)")
    if re.search(r"\b\d+\s*[xX]\s*\d+", text):
        out.append("multiplication sign: use × not x")
    if re.search(r"\bCO2\b|\bH2O\b|\bO2\b", text):
        out.append("subscript missing (e.g. CO₂ not CO2)")
    if "±" not in text and re.search(r"\+\s*/\s*-", text):
        out.append("use ± for plus/minus")
    if re.search(r"<=\s*\d", text) or re.search(r">=\s*\d", text):
        out.append("use ≤ / ≥ instead of <= / >=")
    return out


def lang_problem(text: str, lang: str):
    has_cjk = bool(CJK.search(text))
    has_latin = bool(LATIN.search(text))
    lang = (lang or "").lower()
    if lang in ("zh", "zh-cn", "中文"):
        if not has_cjk:
            return "lang=zh but no Chinese characters"
    elif lang in ("en", "english", "英文"):
        if has_cjk:
            return "lang=en but Chinese characters present"
    elif lang in ("bilingual", "双語", "双语", "zh+en", "zh_en"):
        if not (has_cjk and has_latin):
            return "lang=bilingual but one language is missing"
    return None


def suggest_breaks(text: str, font_size: float, box_width: float) -> list:
    if est_width(text, font_size) <= box_width:
        return []
    parts = re.split(r"(?<=[ ；;/,·])|(?<=\s)", text)
    lines, cur = [], ""
    for p in parts:
        if cur and est_width(cur + p, font_size) > box_width:
            lines.append(cur.strip())
            cur = p
        else:
            cur += p
    if cur.strip():
        lines.append(cur.strip())
    return lines


def check_label(lb: dict) -> list:
    problems = []
    new = str(lb.get("new_text") or "")
    old = str(lb.get("old_text") or "")
    fs = float(lb.get("font_size") or 12)
    bw = lb.get("box_width")
    for p in symbol_problems(new):
        problems.append(p)
    lp = lang_problem(new, lb.get("lang") or "")
    if lp:
        problems.append(lp)
    for mk in (lb.get("must_keep") or []):
        if mk and mk not in new:
            problems.append("must_keep token missing: %s" % mk)
    if bw:
        w = est_width(new, fs)
        if w > float(bw):
            br = suggest_breaks(new, fs, float(bw))
            problems.append("estimated width %.0f > box %.0f; break as: %s" % (w, float(bw), " | ".join(br)))
    if old == new:
        problems.append("unchanged label (check it was a target)")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--labels", default="labels.json")
    c.add_argument("--out", default="/app/output")
    a = ap.parse_args(argv)
    try:
        data = json.load(open(a.labels, encoding="utf-8"))
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    labels = data.get("labels") or []
    rows, nbad = [], 0
    for lb in labels:
        ps = check_label(lb)
        if ps:
            nbad += 1
        rows.append({"id": lb.get("id"), "ok": not ps, "problems": ps,
                     "new_text": lb.get("new_text"), "lang": lb.get("lang"),
                     "est_width": round(est_width(str(lb.get("new_text") or ""), float(lb.get("font_size") or 12)), 1)})
    res = {"ok": nbad == 0, "n": len(labels), "failed": nbad, "rows": rows}
    os.makedirs(a.out, exist_ok=True)
    json.dump(res, open(os.path.join(a.out, "label_check.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps({"ok": res["ok"], "n": res["n"], "failed": res["failed"]}, ensure_ascii=False))
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())

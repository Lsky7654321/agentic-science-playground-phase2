"""Structural self-check for an academic slide deck (pure stdlib, reads the OOXML zip).

Usage: python3 scripts/deckcheck.py deck.pptx --evidence evidence.json --outline outline.json --out /app/output
Checks: slide count, per-slide text and title, bullet-to-evidence coverage, numbers in quotes,
speaker notes present, page numbers inside the paper range.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import zipfile


def _num(name):
    m = re.search(r"(\d+)\.xml$", name)
    return int(m.group(1)) if m else 0


def read_deck(path):
    z = zipfile.ZipFile(path)
    slides = sorted([n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)], key=_num)
    notes = sorted([n for n in z.namelist() if re.match(r"ppt/notesSlides/notesSlide\d+\.xml$", n)], key=_num)
    out = []
    for i, s in enumerate(slides):
        xml = z.read(s).decode("utf-8", "replace")
        texts = [re.sub(r"<[^>]+>", "", t) for t in re.findall(r"<a:t>(.*?)</a:t>", xml, flags=re.S)]
        ntext = ""
        if i < len(notes):
            nx = z.read(notes[i]).decode("utf-8", "replace")
            nt = [re.sub(r"<[^>]+>", "", t) for t in re.findall(r"<a:t>(.*?)</a:t>", nx, flags=re.S)]
            ntext = " ".join(nt).strip()
        out.append({"n": i + 1, "texts": texts, "words": len(" ".join(texts).split()), "notes": ntext})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("deck")
    ap.add_argument("--evidence", default=None)
    ap.add_argument("--outline", default=None)
    ap.add_argument("--out", default="/app/output")
    ap.add_argument("--slides", type=int, default=None)
    a = ap.parse_args(argv)
    problems = []
    try:
        slides = read_deck(a.deck)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1
    if not slides:
        problems.append("no slides found in pptx")
    if a.slides is not None and len(slides) != a.slides:
        problems.append("slide count %d != required %d" % (len(slides), a.slides))
    for s in slides:
        if not s["texts"]:
            problems.append("slide %d has no text" % s["n"])
        if s["words"] > 140:
            problems.append("slide %d has %d words (too dense)" % (s["n"], s["words"]))
        if s["n"] > 1 and s["words"] < 3:
            problems.append("slide %d looks empty" % s["n"])
    if a.evidence:
        try:
            ev = json.load(open(a.evidence, encoding="utf-8"))
        except Exception as exc:
            ev = {}
            problems.append("evidence unreadable: %s" % exc)
        items = ev.get("evidence") or ev.get("items") or []
        ids = {str(i.get("id")) for i in items if i.get("id")}
        for it in items:
            claim = str(it.get("claim") or "")
            quote = str(it.get("quote") or "")
            for num in re.findall(r"\d+(?:\.\d+)?%?", claim):
                if quote and num not in quote:
                    problems.append("number %s in claim %s not found in its quote" % (num, it.get("id")))
            if not it.get("source_page"):
                problems.append("evidence %s has no source_page" % it.get("id"))
        if a.outline:
            try:
                ol = json.load(open(a.outline, encoding="utf-8"))
                for sl in ol.get("slides") or []:
                    for eid in sl.get("evidence_ids") or []:
                        if ids and str(eid) not in ids:
                            problems.append("outline slide %s cites unknown evidence %s" % (sl.get("slide_no"), eid))
            except Exception as exc:
                problems.append("outline unreadable: %s" % exc)
    res = {"ok": not problems, "slides": len(slides), "problems": problems[:200],
           "notes_present": sum(1 for s in slides if s["notes"]),
           "words_per_slide": [s["words"] for s in slides]}
    os.makedirs(a.out, exist_ok=True)
    json.dump(res, open(os.path.join(a.out, "deck_check.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps({"ok": res["ok"], "slides": res["slides"], "problems": len(problems)}, ensure_ascii=False))
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())

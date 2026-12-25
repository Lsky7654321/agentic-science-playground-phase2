"""Probe an editable template and check/adapt a deck to it.

  python3 scripts/templatefit.py probe --pptx t.pptx [--out template.json]
  python3 scripts/templatefit.py fit --template t.pptx --deck d.pptx --out fitted.pptx --log fit_log.json

`probe` reports: slide size (in), layout names + their placeholder types, theme
fonts (major/minor), theme colours, slide count.
`fit` makes the deck use the template's slide size and theme fonts: runs whose
font name is not a template font are switched to the template's minor font
(logged); nothing else (text, images, notes, order) is changed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile


def theme_of(path):
    fonts, colors = {"major": None, "minor": None}, {}
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if re.match(r"ppt/theme/theme\d+\.xml$", n):
                xml = z.read(n).decode("utf-8", "replace")
                mj = re.search(r"<a:majorFont>\s*<a:latin typeface=\"([^\"]*)\"", xml)
                mn = re.search(r"<a:minorFont>\s*<a:latin typeface=\"([^\"]*)\"", xml)
                if mj:
                    fonts["major"] = mj.group(1)
                if mn:
                    fonts["minor"] = mn.group(1)
                for tag in ("dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3",
                            "accent4", "accent5", "accent6"):
                    m = re.search(r"<a:%s>\s*<a:srgbClr val=\"([0-9A-Fa-f]{6})\"" % tag, xml)
                    if m:
                        colors[tag] = m.group(1)
                break
    return fonts, colors


def probe(path):
    from pptx import Presentation
    from pptx.util import Emu
    prs = Presentation(path)
    fonts, colors = theme_of(path)
    layouts = []
    for lay in prs.slide_layouts:
        ph = []
        for p in lay.placeholders:
            try:
                ph.append(p.placeholder_format.type.name if hasattr(p.placeholder_format.type, "name") else str(p.placeholder_format.type))
            except Exception:
                ph.append("?")
        layouts.append({"name": lay.name, "placeholders": ph})
    used = []
    for s in prs.slides:
        try:
            used.append(s.slide_layout.name)
        except Exception:
            used.append("?")
    return {"file": path.split("/")[-1], "width_in": round(Emu(prs.slide_width).inches, 3) if hasattr(prs, "slide_width") else None,
            "height_in": round(Emu(prs.slide_height).inches, 3) if hasattr(prs, "slide_height") else None,
            "slides": len(prs.slides), "layouts": layouts, "layouts_used": used,
            "theme_fonts": fonts, "theme_colors": colors}


def fit(template, deck, out, logpath):
    from pptx import Presentation
    t = Presentation(template); d = Presentation(deck)
    tf, _ = theme_of(template)
    log, changed = [], 0
    size_changed = (d.slide_width, d.slide_height) != (t.slide_width, t.slide_height)
    d.slide_width, d.slide_height = t.slide_width, t.slide_height
    log.append({"action": "set_slide_size", "changed": size_changed,
                "to": [round(t.slide_width / 914400, 3), round(t.slide_height / 914400, 3)]})
    allowed = {x for x in (tf.get("major"), tf.get("minor")) if x}
    for si, slide in enumerate(d.slides, 1):
        for sh in slide.shapes:
            if not getattr(sh, "has_text_frame", False):
                continue
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    nm = r.font.name
                    if nm and allowed and nm not in allowed:
                        r.font.name = tf.get("minor") or tf.get("major")
                        changed += 1
                        log.append({"action": "font", "slide": si, "from": nm, "to": r.font.name})
    d.save(out)
    json.dump({"template": template.split("/")[-1], "deck": deck.split("/")[-1],
               "size_changed": size_changed, "fonts_changed": changed, "log": log[:500]},
              open(logpath, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps({"size_changed": size_changed, "fonts_changed": changed, "out": out}, ensure_ascii=False))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("probe"); a.add_argument("--pptx", required=True); a.add_argument("--out", default=None)
    b = sub.add_parser("fit"); b.add_argument("--template", required=True); b.add_argument("--deck", required=True)
    b.add_argument("--out", required=True); b.add_argument("--log", default="fit_log.json")
    args = ap.parse_args(argv)
    if args.cmd == "probe":
        res = probe(args.pptx)
        if args.out:
            json.dump(res, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(json.dumps(res, ensure_ascii=False)[:1500])
        return 0
    return fit(args.template, args.deck, args.out, args.log)


if __name__ == "__main__":
    sys.exit(main())

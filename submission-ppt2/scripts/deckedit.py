"""Edit an existing editable deck in place and log every change.

Usage:
  python3 scripts/deckedit.py inspect --deck in.pptx
  python3 scripts/deckedit.py apply --deck in.pptx --edits edits.json --out out.pptx --log edit_log.json

edits.json: {"edits":[{"slide":2,"find":"old wording","replace":"new wording"},
                       {"slide":3,"find":"old","replace":"new"}]}
The edit is applied to the text of shapes (runs first, then paragraph text),
keeping fonts/colours of the original run; nothing else (layout, images,
speaker notes) is touched.  Every applied edit is written to the log; an edit
whose find-text is not present is recorded as `failed` and the script exits 3.
"""
from __future__ import annotations

import argparse
import json
import sys


def _iter_text_frames(prs):
    for si, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if not getattr(sh, "has_text_frame", False):
                continue
            tf = sh.text_frame
            for pi, para in enumerate(tf.paragraphs):
                for ri, run in enumerate(para.runs):
                    yield si, sh, para, ri, run


def inspect(prs):
    out = []
    for si, slide in enumerate(prs.slides, 1):
        texts = []
        for sh in slide.shapes:
            if getattr(sh, "has_text_frame", False) and sh.text_frame.text.strip():
                texts.append(sh.text_frame.text.strip())
        note = ""
        if slide.has_notes_slide:
            note = slide.notes_slide.notes_text_frame.text.strip()
        out.append({"slide": si, "texts": texts, "notes": note,
                    "shapes": len(slide.shapes)})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("inspect"); a.add_argument("--deck", required=True); a.add_argument("--out", default=None)
    b = sub.add_parser("apply")
    b.add_argument("--deck", required=True); b.add_argument("--edits", required=True)
    b.add_argument("--out", required=True); b.add_argument("--log", default="edit_log.json")
    args = ap.parse_args(argv)
    from pptx import Presentation
    prs = Presentation(args.deck)
    if args.cmd == "inspect":
        res = {"slides": inspect(prs)}
        if args.out:
            json.dump(res, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        else:
            print(json.dumps(res, ensure_ascii=False, indent=2)[:3000])
        return 0

    edits = json.load(open(args.edits, encoding="utf-8")).get("edits", [])
    log, failed = [], 0
    for ed in edits:
        si = int(ed.get("slide", 0)); find = ed.get("find", ""); rep = ed.get("replace", "")
        done = False
        for s, sh, para, ri, run in list(_iter_text_frames(prs)):
            if s != si:
                continue
            if run.text and find in run.text:
                run.text = run.text.replace(find, rep); done = True
                log.append({"slide": si, "shape": sh.name, "find": find, "replace": rep,
                            "status": "applied", "where": "run"})
                break
        if not done:                      # fallback: paragraph-level text rebuild
            for s, sh, para, ri, run in list(_iter_text_frames(prs)):
                if s != si:
                    continue
                if find in para.text:
                    texts = [r.text for r in para.runs]
                    joined = "".join(texts)
                    if find in joined:
                        newtxt = joined.replace(find, rep)
                        para.runs[0].text = newtxt
                        for r in para.runs[1:]:
                            r.text = ""
                        log.append({"slide": si, "shape": sh.name, "find": find, "replace": rep,
                                    "status": "applied", "where": "paragraph"})
                        done = True
                        break
        if not done:
            failed += 1
            log.append({"slide": si, "find": find, "replace": rep, "status": "failed"})
    prs.save(args.out)
    json.dump({"edits": log, "applied": len(log) - failed, "failed": failed},
              open(args.log, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps({"applied": len(log) - failed, "failed": failed, "out": args.out}, ensure_ascii=False))
    return 0 if failed == 0 else 3


if __name__ == "__main__":
    sys.exit(main())

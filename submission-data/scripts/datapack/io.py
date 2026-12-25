"""Robust table I/O: encoding repair, delimiter sniffing, CSV/XLSX.

Real instrument exports arrive as: UTF-8 read as Latin-1 (mojibake), a BOM,
semicolons instead of commas, quoted newlines, or an XLSX with a merged header.
This module absorbs that so the rest of the pipeline only ever sees a clean grid
of strings.
"""
from __future__ import annotations

import csv
import io
import os
import re
from typing import Optional, Sequence

_ENCODINGS = ["utf-8-sig", "utf-8", "gb18030", "cp1252", "latin-1"]


def _score_text(text: str) -> float:
    """Lower is better: count replacement chars and classic mojibake markers."""
    if not text:
        return 0
    bad = text.count("\ufffd") * 5
    bad += len(re.findall(r"[ÃÂÐÑ][\x80-\xbf\u0080-\u00bf]", text)) * 3
    bad += text.count("ï¿½") * 5
    bad += len(re.findall(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", text)) * 4
    # a Latin file decoded as gb18030 yields a few stray CJK ideographs (e.g. a
    # cp1252 micro sign read as '礸').  Real Chinese text is mostly CJK, not 1%.
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    if cjk and cjk / max(1, len(text)) < 0.05:
        bad += cjk * 4
    return bad


def decode_bytes(raw: bytes) -> tuple[str, str]:
    """Return (text, encoding_used), preferring the decoding that reads cleanly."""
    best = None
    for enc in _ENCODINGS:
        try:
            text = raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
        score = _score_text(text)
        if best is None or score < best[0]:
            best = (score, text, enc)
        if score == 0:
            break
    if best is None:
        return raw.decode("utf-8", "replace"), "utf-8"
    return best[1], best[2]


def repair_mojibake(text: str) -> tuple[str, bool]:
    """UTF-8 bytes that were decoded as Latin-1: 'Âµg' -> 'µg'."""
    if not text:
        return text, False
    try:
        fixed = text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text, False
    if _score_text(fixed) < _score_text(text) or ("Â" in text or "Ã" in text) and len(fixed) < len(text):
        return fixed, True
    return text, False


def sniff_delimiter(sample: str) -> str:
    counts = {d: sample.count(d) for d in [",", ";", "\t", "|"]}
    best = max(counts, key=lambda k: counts[k])
    return best if counts[best] > 0 else ","


def read_text_table(path: str, delimiter: Optional[str] = None) -> dict:
    """Read a delimited text table -> {header, rows, meta}."""
    with open(path, "rb") as fh:
        raw = fh.read()
    text, enc = decode_bytes(raw)
    fixed_text, moji = repair_mojibake(text)
    if moji:
        text = fixed_text
    lines = text.splitlines()
    # skip leading blank lines
    while lines and not lines[0].strip():
        lines.pop(0)
    if not lines:
        return {"header": [], "rows": [], "meta": {"encoding": enc, "delimiter": ",", "mojibake_repaired": moji, "empty": True}}
    sample = "\n".join(lines[:20])
    delim = delimiter or sniff_delimiter(sample)
    reader = csv.reader(io.StringIO("\n".join(lines)), delimiter=delim)
    grid = [[c.strip() for c in row] for row in reader]
    grid = [r for r in grid if any(c != "" for c in r)]
    header = grid[0] if grid else []
    rows = grid[1:]
    width = len(header)
    # pad / trim ragged rows, noting it
    ragged = 0
    for r in rows:
        if len(r) != width:
            ragged += 1
            r[:] = (r + [""] * width)[:width]
    return {"header": header, "rows": rows,
            "meta": {"encoding": enc, "delimiter": delim, "mojibake_repaired": moji,
                     "ragged_rows": ragged, "n_rows": len(rows), "n_cols": width}}


def read_xlsx(path: str) -> list[dict]:
    """Each sheet becomes a text table (values as strings, None -> '')."""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = []
    for ws in wb.worksheets:
        grid = []
        for row in ws.iter_rows(values_only=True):
            grid.append(["" if v is None else str(v).strip() for v in row])
        grid = [r for r in grid if any(c != "" for c in r)]
        if not grid:
            continue
        header = grid[0]
        out.append({"name": ws.title, "header": header, "rows": grid[1:],
                    "meta": {"encoding": "xlsx", "delimiter": "xlsx",
                             "n_rows": len(grid) - 1, "n_cols": len(header)}})
    wb.close()
    return out


def list_tables(input_dir: str) -> list[dict]:
    """Every data file in the directory, with its shape."""
    out = []
    for name in sorted(os.listdir(input_dir)):
        p = os.path.join(input_dir, name)
        if not os.path.isfile(p):
            continue
        low = name.lower()
        if low.endswith((".csv", ".tsv", ".txt")) and not low.startswith("task"):
            try:
                t = read_text_table(p, delimiter="\t" if low.endswith(".tsv") else None)
                out.append({"file": name, "name": name, "header": t["header"],
                            "rows": t["rows"], "meta": t["meta"]})
            except Exception as exc:                     # noqa: BLE001
                out.append({"file": name, "name": name, "header": [], "rows": [],
                            "meta": {"error": f"{type(exc).__name__}: {exc}"}})
        elif low.endswith(".xlsx"):
            try:
                for t in read_xlsx(p):
                    t["file"] = name
                    out.append(t)
            except Exception as exc:                     # noqa: BLE001
                out.append({"file": name, "name": name, "header": [], "rows": [],
                            "meta": {"error": f"{type(exc).__name__}: {exc}"}})
    return out


def write_csv(path: str, header: Sequence[str], rows: Sequence[Sequence[str]]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(list(header))
        for r in rows:
            w.writerow(list(r))

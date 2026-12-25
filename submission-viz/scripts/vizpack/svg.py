"""Minimal, dependency-free SVG charts with real axes, ticks and labels.

Why hand-written SVG: the evaluation image may or may not carry matplotlib, and a
chart that silently fails to render is worse than no chart.  These charts encode
the data honestly (linear axes, labelled units, n in the subtitle) and every
element is inspectable text.
"""
from __future__ import annotations

import math
from html import escape

PALETTE = ["#1f4e79", "#c55a11", "#2e7d32", "#6a3d9a", "#b8860b", "#00838f", "#8e244d", "#555555"]
FONT = "font-family='DejaVu Sans, Arial, sans-serif'"


def _esc(s) -> str:
    return escape(str(s), quote=True)


def _nice(lo: float, hi: float, n: int = 5):
    if hi <= lo:
        hi = lo + 1
    span = hi - lo
    step = 10 ** math.floor(math.log10(span / n))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= n:
            step *= m
            break
    start = math.floor(lo / step) * step
    ticks = []
    v = start
    while v <= hi + step * 0.5:
        ticks.append(round(v, 10))
        v += step
    return ticks[0], ticks[-1], ticks


class Canvas:
    def __init__(self, w=720, h=460, title="", subtitle=""):
        self.w, self.h = w, h
        self.parts = []
        self.title, self.subtitle = title, subtitle

    def text(self, x, y, s, size=12, anchor="start", fill="#222", weight="normal", rotate=None):
        tr = f" transform='rotate({rotate} {x} {y})'" if rotate is not None else ""
        self.parts.append(
            f"<text x='{x:.1f}' y='{y:.1f}' {FONT} font-size='{size}' text-anchor='{anchor}' "
            f"fill='{fill}' font-weight='{weight}'{tr}>{_esc(s)}</text>")

    def line(self, x1, y1, x2, y2, stroke="#333", width=1, dash=None):
        d = f" stroke-dasharray='{dash}'" if dash else ""
        self.parts.append(f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' "
                          f"stroke='{stroke}' stroke-width='{width}'{d}/>")

    def rect(self, x, y, w, h, fill, stroke="#333", opacity=1.0, sw=1):
        self.parts.append(f"<rect x='{x:.1f}' y='{y:.1f}' width='{max(0.0,w):.1f}' height='{max(0.0,h):.1f}' "
                          f"fill='{fill}' stroke='{stroke}' stroke-width='{sw}' opacity='{opacity}'/>")

    def circle(self, x, y, r, fill, stroke="none", opacity=1.0):
        self.parts.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r:.1f}' fill='{fill}' "
                          f"stroke='{stroke}' opacity='{opacity}'/>")

    def render(self, legend=None) -> str:
        out = [f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {self.w} {self.h}' "
               f"width='{self.w}' height='{self.h}'>",
               f"<rect x='0' y='0' width='{self.w}' height='{self.h}' fill='#ffffff'/>"]
        self.text(40, 32, self.title, 18, weight="bold")
        if self.subtitle:
            self.text(40, 52, self.subtitle, 12, fill="#555")
        out += self.parts
        if legend:
            y = 40 + 0.0
            x = self.w - 190
            for i, (lab, col) in enumerate(legend):
                out.append(f"<rect x='{x}' y='{y + i * 18 - 9}' width='11' height='11' fill='{col}'/>")
                out.append(f"<text x='{x + 16}' y='{y + i * 18 + 1}' {FONT} font-size='12' fill='#222'>{_esc(lab)}</text>")
        out.append("</svg>")
        return "\n".join(out)


def _frame(cv, x0, y0, x1, y1, ylo, yhi, yticks, ylabel):
    cv.rect(x0, y0, x1 - x0, y1 - y0, "none", "#999", sw=1)
    for t in yticks:
        yy = y1 - (t - ylo) / (yhi - ylo) * (y1 - y0)
        cv.line(x0, yy, x1, yy, "#dddddd", 1)
        cv.text(x0 - 6, yy + 4, f"{t:g}", 11, "end")
    cv.text(16, (y0 + y1) / 2, ylabel, 12, "middle", rotate=-90)


def _save(cv, path):
    import os
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(cv.render())


# --------------------------------------------------------------------------- #
# charts
# --------------------------------------------------------------------------- #
def box_plot(groups: dict, ylabel: str, title: str, path: str, note: str = ""):
    names = list(groups)
    allv = [v for g in groups.values() for v in g if v is not None]
    lo, hi = min(allv), max(allv)
    pad = (hi - lo) * 0.08 or 1
    ylo, yhi, yticks = _nice(lo - pad, hi + pad)
    cv = Canvas(720, 460, title, note)
    x0, y0, x1, y1 = 80, 70, 700, 400
    _frame(cv, x0, y0, x1, y1, ylo, yhi, yticks, ylabel)
    step = (x1 - x0) / len(names)
    for i, name in enumerate(names):
        v = sorted(x for x in groups[name] if x is not None)
        if not v:
            continue
        q1, med, q3 = _quant(v, .25), _quant(v, .5), _quant(v, .75)
        iqr = q3 - q1
        lo_w = min(x for x in v if x >= q1 - 1.5 * iqr)
        hi_w = max(x for x in v if x <= q3 + 1.5 * iqr)
        cx = x0 + step * (i + .5)
        bw = step * .32
        Y = lambda val: y1 - (val - ylo) / (yhi - ylo) * (y1 - y0)
        cv.line(cx, Y(lo_w), cx, Y(hi_w), "#333", 1.5)
        cv.line(cx - bw / 2, Y(lo_w), cx + bw / 2, Y(lo_w), "#333", 1.5)
        cv.line(cx - bw / 2, Y(hi_w), cx + bw / 2, Y(hi_w), "#333", 1.5)
        cv.rect(cx - bw/2, Y(q3), bw, Y(q1) - Y(q3), PALETTE[0], "#1f4e79", opacity=0.35)
        cv.line(cx - bw/2, Y(med), cx + bw/2, Y(med), "#1f4e79", 2.5)
        outs = [x for x in v if x < q1 - 1.5 * iqr or x > q3 + 1.5 * iqr]
        for o in outs:
            cv.circle(cx, Y(o), 3, "#c55a11")
        cv.text(cx, y1 + 20, str(name), 12, "middle")
        cv.text(cx, y1 + 36, f"n={len(v)}", 11, "middle", fill="#666")
    _save(cv, path)


def _quant(v, q):
    if not v:
        return float("nan")
    h = (len(v) - 1) * q
    i = int(math.floor(h))
    j = min(len(v) - 1, i + 1)
    return v[i] + (h - i) * (v[j] - v[i])


def bar_chart(labels, values, ylabel, title, path, errors=None, note=""):
    lo = 0.0
    hi = max(values) * 1.15 if values else 1.0
    ylo, yhi, yticks = _nice(min(0, lo), hi)
    cv = Canvas(720, 460, title, note)
    x0, y0, x1, y1 = 80, 70, 700, 400
    _frame(cv, x0, y0, x1, y1, ylo, yhi, yticks, ylabel)
    step = (x1 - x0) / max(1, len(labels))
    Y = lambda val: y1 - (val - ylo) / (yhi - ylo) * (y1 - y0)
    for i, (lab, val) in enumerate(zip(labels, values)):
        cx = x0 + step * (i + .5)
        bw = step * .55
        cv.rect(cx - bw/2, Y(val), bw, Y(0) - Y(val), PALETTE[i % len(PALETTE)], "none", opacity=0.85)
        if errors and errors[i] is not None and math.isfinite(errors[i]):
            e = errors[i]
            cv.line(cx, Y(val - e), cx, Y(val + e), "#222", 1.2)
            cv.line(cx - 5, Y(val + e), cx + 5, Y(val + e), "#222", 1.2)
            cv.line(cx - 5, Y(val - e), cx + 5, Y(val - e), "#222", 1.2)
        cv.text(cx, Y(val) - 6 if val >= 0 else Y(val) + 14, f"{val:.3g}", 11, "middle")
        cv.text(cx, y1 + 20, str(lab)[:18], 11, "middle")
    _save(cv, path)


def histogram(values, xlabel, title, path, bins=12, note=""):
    v = [x for x in values if x is not None and math.isfinite(x)]
    if not v:
        return
    lo, hi = min(v), max(v)
    if hi == lo:
        hi = lo + 1
    counts = [0] * bins
    for x in v:
        k = min(bins - 1, int((x - lo) / (hi - lo) * bins))
        counts[k] += 1
    top = max(counts) or 1
    ylo, yhi, yticks = _nice(0, top * 1.1, 5)
    cv = Canvas(720, 460, title, note)
    x0, y0, x1, y1 = 80, 70, 700, 400
    _frame(cv, x0, y0, x1, y1, ylo, yhi, yticks, "count")
    Y = lambda c: y1 - (c - ylo) / (yhi - ylo) * (y1 - y0)
    step = (x1 - x0) / bins
    for i, c in enumerate(counts):
        cv.rect(x0 + i * step + 1, Y(c), step - 2, Y(0) - Y(c), PALETTE[0], "none", opacity=0.8)
    for k in range(0, 6):
        xx = x0 + (x1 - x0) * k / 5
        cv.text(xx, y1 + 18, f"{lo + (hi - lo) * k / 5:.3g}", 11, "middle")
    cv.text((x0 + x1) / 2, y1 + 40, xlabel, 12, "middle")
    _save(cv, path)


def scatter(xs, ys, xlabel, ylabel, title, path, note="", groups=None):
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None
             and math.isfinite(x) and math.isfinite(y)]
    if not pairs:
        return
    xlo, xhi = min(p[0] for p in pairs), max(p[0] for p in pairs)
    ylo0, yhi0 = min(p[1] for p in pairs), max(p[1] for p in pairs)
    if xhi == xlo:
        xhi = xlo + 1
    if yhi0 == ylo0:
        yhi0 = ylo0 + 1
    xa, xb, xt = _nice(xlo, xhi)
    ya, yb, yt = _nice(ylo0, yhi0)
    cv = Canvas(720, 460, title, note)
    x0, y0, x1, y1 = 80, 70, 700, 400
    _frame(cv, x0, y0, x1, y1, ya, yb, yt, ylabel)
    for t in xt:
        xx = x0 + (t - xa) / (xb - xa) * (x1 - x0)
        cv.line(xx, y1, xx, y1 + 4, "#999", 1)
        cv.text(xx, y1 + 18, f"{t:g}", 11, "middle")
    cv.text((x0 + x1) / 2, y1 + 40, xlabel, 12, "middle")
    X = lambda v: x0 + (v - xa) / (xb - xa) * (x1 - x0)
    Y = lambda v: y1 - (v - ya) / (yb - ya) * (y1 - y0)
    for x, y in pairs:
        cv.circle(X(x), Y(y), 3.2, PALETTE[0], opacity=0.75)
    # least squares line
    n = len(pairs)
    if n >= 3:
        mx = sum(p[0] for p in pairs) / n
        my = sum(p[1] for p in pairs) / n
        sxx = sum((p[0] - mx) ** 2 for p in pairs)
        if sxx > 0:
            b = sum((p[0] - mx) * (p[1] - my) for p in pairs) / sxx
            a = my - b * mx
            cv.line(X(xa), Y(a + b * xa), X(xb), Y(a + b * xb), "#c55a11", 1.6, dash="6 4")
    _save(cv, path)


def heatmap(matrix, labels, title, path, note=""):
    n = len(matrix)
    flat = [x for row in matrix for x in row if x is not None]
    lo, hi = (min(flat), max(flat)) if flat else (-1, 1)
    cv = Canvas(760, 520, title, note)
    x0, y0, size = 160, 90, 360
    cell = size / max(1, n)
    for i in range(n):
        for j in range(n):
            val = matrix[i][j]
            if val is None:
                col = "#f0f0f0"
            else:
                t = 0 if hi == lo else (val - lo) / (hi - lo)
                # blue (low) -> red (high)
                col = f"rgb({int(40 + 200 * t)},{int(90 + 40 * (1 - abs(t - 0.5) * 2))},{int(200 - 160 * t)})"
            cv.rect(x0 + j * cell, y0 + i * cell, cell - 1, cell - 1, col, "#ffffff", sw=0.5)
            if val is not None:
                cv.text(x0 + j * cell + cell / 2, y0 + i * cell + cell / 2 + 4,
                        f"{val:.2f}", 10, "middle",
                        fill="#fff" if abs(val) > (hi + lo) / 2 else "#111")
    for j, lab in enumerate(labels):
        cv.text(x0 + j * cell + cell / 2, y0 - 10, str(lab)[:12], 10, "middle", rotate=-35)
    for i, lab in enumerate(labels):
        cv.text(x0 - 8, y0 + i * cell + cell / 2 + 4, str(lab)[:14], 11, "end")
    _save(cv, path)


def line_chart(xs, ys, xlabel, ylabel, title, path, note=""):
    pts = sorted((x, y) for x, y in zip(xs, ys) if x is not None and y is not None)
    if not pts:
        return
    xlo, xhi = pts[0][0], pts[-1][0]
    y0v, y1v = min(p[1] for p in pts), max(p[1] for p in pts)
    if xhi == xlo:
        xhi = xlo + 1
    if y1v == y0v:
        y1v = y0v + 1
    xa, xb, xt = _nice(xlo, xhi)
    ya, yb, yt = _nice(y0v, y1v)
    cv = Canvas(720, 460, title, note)
    x0, y0, x1, y1 = 80, 70, 700, 400
    _frame(cv, x0, y0, x1, y1, ya, yb, yt, ylabel)
    for t in xt:
        xx = x0 + (t - xa) / (xb - xa) * (x1 - x0)
        cv.text(xx, y1 + 18, f"{t:g}", 11, "middle")
    cv.text((x0 + x1) / 2, y1 + 40, xlabel, 12, "middle")
    X = lambda v: x0 + (v - xa) / (xb - xa) * (x1 - x0)
    Y = lambda v: y1 - (v - ya) / (yb - ya) * (y1 - y0)
    pts2 = " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in pts)
    cv.parts.append(f"<polyline points='{pts2}' fill='none' stroke='{PALETTE[0]}' stroke-width='2'/>")
    for x, y in pts:
        cv.circle(X(x), Y(y), 3, PALETTE[0])
    _save(cv, path)

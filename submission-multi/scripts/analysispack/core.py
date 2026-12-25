"""Statistical core: describe, check assumptions, choose the test, effect size, CI.

Design rules:

* the choice of test is derived from the data (normality + variance + design),
  not from a default;
* every comparison reports its assumptions, the test chosen and *why*;
* effect size and interval accompany every p value;
* small n, zero variance and non-normal data are reported, never patched over.
"""
from __future__ import annotations

import math
import random
from typing import Optional, Sequence

from . import pdist


# --------------------------------------------------------------------------- #
# descriptive
# --------------------------------------------------------------------------- #
def _mean(v):
    return sum(v) / len(v) if v else float("nan")


def _sd(v):
    if len(v) < 2:
        return float("nan")
    m = _mean(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def quantile(sorted_v, q):
    if not sorted_v:
        return float("nan")
    n = len(sorted_v)
    h = (n - 1) * q
    lo = int(math.floor(h))
    hi = min(n - 1, lo + 1)
    return sorted_v[lo] + (h - lo) * (sorted_v[hi] - sorted_v[lo])


def describe(values: Sequence[float], raw_count: Optional[int] = None) -> dict:
    v = sorted(float(x) for x in values if x is not None and math.isfinite(x))
    n = len(v)
    out = {"n": n, "missing": (raw_count - n) if raw_count is not None else None,
           "mean": _mean(v), "sd": _sd(v), "se": (_sd(v) / math.sqrt(n)) if n > 1 else None,
           "median": quantile(v, 0.5) if n else None,
           "q1": quantile(v, 0.25) if n else None, "q3": quantile(v, 0.75) if n else None,
           "min": v[0] if n else None, "max": v[-1] if n else None}
    if n:
        out["iqr"] = out["q3"] - out["q1"]
        m = out["mean"]; s = out["sd"]
        out["skew"] = (sum(((x - m) / s) ** 3 for x in v) / n) if n > 2 and s > 0 else None
        out["kurtosis_excess"] = (sum(((x - m) / s) ** 4 for x in v) / n - 3) if n > 3 and s > 0 else None
        lo, hi = out["q1"] - 1.5 * out["iqr"], out["q3"] + 1.5 * out["iqr"]
        outs = [x for x in v if x < lo or x > hi]
        out["outliers_iqr"] = outs
        out["n_outliers_iqr"] = len(outs)
    round_ = lambda x: None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(x, 6)
    return {k: (round_(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else x)
            for k, x in out.items()}


# --------------------------------------------------------------------------- #
# assumptions
# --------------------------------------------------------------------------- #
def _skew_kurt(v):
    n = len(v); m = _mean(v); s = _sd(v)
    if n < 4 or s == 0:
        return None
    g1 = sum((x - m) ** 3 for x in v) / n / (s ** 3)
    b2 = sum((x - m) ** 4 for x in v) / n / (s ** 4)
    return g1, b2


def dagostino_pearson(v) -> Optional[dict]:
    """Approximate normality check from skewness and kurtosis (no scipy needed)."""
    n = len(v)
    sk = _skew_kurt(v)
    if sk is None or n < 8:
        return None
    g1, b2 = sk
    y = g1 * math.sqrt(((n + 1) * (n + 3)) / (6.0 * (n - 2)))
    beta1 = (3.0 * (n * n + 27 * n - 70) * (n + 1) * (n + 3)) / ((n - 2.0) * (n + 5) * (n + 7) * (n + 9))
    w2 = -1 + math.sqrt(max(1e-12, 2 * (beta1 - 1)))
    if w2 <= 1:
        return None
    delta = 1.0 / math.sqrt(math.log(math.sqrt(w2)))
    alpha = math.sqrt(2.0 / (w2 - 1))
    z1 = delta * math.log(y / alpha + math.sqrt((y / alpha) ** 2 + 1))
    z2 = (b2 - 3.0) / math.sqrt(24.0 / max(n, 4))
    k2 = z1 * z1 + z2 * z2
    return {"statistic": round(k2, 4), "p": round(float(pdist.chi2_p(k2, 2)), 6),
            "note": "D'Agostino-Pearson K2 approximation (skewness + kurtosis)"}

def shapiro(v) -> Optional[dict]:
    try:
        from scipy import stats  # type: ignore
        if 3 <= len(v) <= 5000:
            r = stats.shapiro(v)
            return {"statistic": round(float(r[0]), 6), "p": round(float(r[1]), 6),
                    "note": "Shapiro-Wilk"}
    except Exception:
        pass
    if 8 <= len(v):
        return dagostino_pearson(v)
    return None


def levene(a, b) -> dict:
    """Brown-Forsythe: one-way ANOVA on |x - median|."""
    ga = [abs(x - quantile(sorted(a), 0.5)) for x in a]
    gb = [abs(x - quantile(sorted(b), 0.5)) for x in b]
    r = anova([ga, gb])
    return {"statistic": r.get("F"), "p": r.get("p"), "note": "Brown-Forsythe (median-centred Levene)"}


def anova(groups) -> dict:
    k = len(groups)
    ns = [len(g) for g in groups]
    N = sum(ns)
    if k < 2 or N - k <= 0:
        return {"F": None, "p": None}
    grand = sum(sum(g) for g in groups) / N
    ssb = sum(n * (_mean(g) - grand) ** 2 for n, g in zip(ns, groups))
    ssw = sum(sum((x - _mean(g)) ** 2 for x in g) for g in groups)
    dfb, dfw = k - 1, N - k
    if ssw == 0:
        return {"F": None, "p": None, "note": "zero within-group variance"}
    F = (ssb / dfb) / (ssw / dfw)
    return {"F": round(F, 4), "df1": dfb, "df2": dfw, "p": round(float(pdist.f_p_two(F, dfb, dfw)), 6),
            "ss_between": round(ssb, 4), "ss_within": round(ssw, 4),
            "eta_squared": round(ssb / (ssb + ssw), 6) if (ssb + ssw) > 0 else None}


# --------------------------------------------------------------------------- #
# tests
# --------------------------------------------------------------------------- #
def ttest_welch(a, b) -> dict:
    na, nb = len(a), len(b)
    ma, mb = _mean(a), _mean(b)
    va, vb = _sd(a) ** 2, _sd(b) ** 2
    se = math.sqrt(va / na + vb / nb)
    if se == 0:
        return {"t": None, "df": None, "p": None, "note": "zero standard error"}
    t = (ma - mb) / se
    df = (va / na + vb / nb) ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
    return {"t": round(t, 4), "df": round(df, 2), "p": round(float(pdist.t_p_two(t, df)), 6),
            "diff": round(ma - mb, 6), "se": round(se, 6)}


def ttest_student(a, b) -> dict:
    na, nb = len(a), len(b)
    va, vb = _sd(a) ** 2, _sd(b) ** 2
    sp2 = ((na - 1) * va + (nb - 1) * vb) / (na + nb - 2)
    se = math.sqrt(sp2 * (1 / na + 1 / nb))
    if se == 0:
        return {"t": None, "df": None, "p": None, "note": "zero standard error"}
    t = (_mean(a) - _mean(b)) / se
    df = na + nb - 2
    return {"t": round(t, 4), "df": df, "p": round(float(pdist.t_p_two(t, df)), 6),
            "diff": round(_mean(a) - _mean(b), 6), "se": round(se, 6)}


def _ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1
        for t in range(i, j + 1):
            r[order[t]] = avg
        i = j + 1
    return r


def mann_whitney(a, b) -> dict:
    n1, n2 = len(a), len(b)
    combined = list(a) + list(b)
    ranks = _ranks(combined)
    r1 = sum(ranks[:n1])
    U1 = r1 - n1 * (n1 + 1) / 2.0
    U2 = n1 * n2 - U1
    U = min(U1, U2)
    mu = n1 * n2 / 2.0
    # tie correction
    from collections import Counter
    cnt = Counter(combined)
    N = n1 + n2
    tie = sum(t ** 3 - t for t in cnt.values())
    var = n1 * n2 / 12.0 * ((N + 1) - tie / (N * (N - 1)))
    if var <= 0:
        return {"U": U, "z": None, "p": None}
    z = (U - mu) / math.sqrt(var)
    p = float(pdist.norm_sf_two(z))
    rb = 1 - 2 * U / (n1 * n2)
    return {"U": round(U, 2), "z": round(z, 4), "p": round(p, 6),
            "rank_biserial": round(rb, 4)}


def wilcoxon(diffs) -> dict:
    d = [x for x in diffs if x != 0]
    n = len(d)
    if n < 1:
        return {"W": None, "p": None, "note": "no non-zero differences"}
    r = _ranks([abs(x) for x in d])
    wpos = sum(ri for ri, x in zip(r, d) if x > 0)
    wneg = sum(ri for ri, x in zip(r, d) if x < 0)
    mu = n * (n + 1) / 4.0
    sd = math.sqrt(n * (n + 1) * (2 * n + 1) / 24.0)
    z = (wpos - mu) / sd if sd > 0 else 0.0
    p = float(pdist.norm_sf_two(z))
    return {"W": wpos, "W_neg": wneg, "n": n, "z": round(z, 4), "p": round(min(1.0, p), 6)}


def kruskal(groups) -> dict:
    allv = [x for g in groups for x in g]
    ranks = _ranks(allv)
    n = len(allv)
    k = len(groups)
    idx = 0
    h = 0.0
    for g in groups:
        rs = sum(ranks[idx:idx + len(g)])
        idx += len(g)
        h += rs * rs / len(g)
    h = 12.0 / (n * (n + 1)) * h - 3 * (n + 1)
    df = k - 1
    eps2 = (h - k + 1) / (n - k) if n > k else None
    return {"H": round(h, 4), "df": df, "p": round(float(pdist.chi2_p(h, df)), 6),
            "epsilon_squared": round(eps2, 4) if eps2 is not None else None}


def chi2_contingency(table) -> dict:
    """table: list of rows of counts."""
    rows = len(table); cols = len(table[0]) if table else 0
    n = sum(sum(r) for r in table)
    if n == 0 or rows < 2 or cols < 2:
        return {"chi2": None, "p": None}
    rt = [sum(r) for r in table]
    ct = [sum(table[i][j] for i in range(rows)) for j in range(cols)]
    chi = 0.0
    for i in range(rows):
        for j in range(cols):
            e = rt[i] * ct[j] / n
            if e > 0:
                chi += (table[i][j] - e) ** 2 / e
    df = (rows - 1) * (cols - 1)
    v = math.sqrt(chi / n / (min(rows, cols) - 1)) if n else None
    return {"chi2": round(chi, 4), "df": df, "p": round(float(pdist.chi2_p(chi, df)), 6),
            "cramers_v": round(v, 4) if v else None, "n": n}


# --------------------------------------------------------------------------- #
# effect size and intervals
# --------------------------------------------------------------------------- #
def cohen_d(a, b) -> dict:
    na, nb = len(a), len(b)
    va, vb = _sd(a) ** 2, _sd(b) ** 2
    sp = math.sqrt(((na - 1) * va + (nb - 1) * vb) / (na + nb - 2)) if na + nb > 2 else float("nan")
    if not sp or sp == 0:
        return {"d": None}
    d = (_mean(a) - _mean(b)) / sp
    J = 1 - 3 / (4 * (na + nb) - 9)
    return {"d": round(d, 4), "hedges_g": round(d * J, 4), "pooled_sd": round(sp, 6)}


def bootstrap_ci(a, b, fn, n_boot: int = 2000, alpha: float = 0.05, seed: int = 20260101) -> dict:
    rng = random.Random(seed)
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return {"ci_low": None, "ci_high": None}
    stats = []
    for _ in range(n_boot):
        sa = [a[rng.randrange(na)] for _ in range(na)]
        sb = [b[rng.randrange(nb)] for _ in range(nb)]
        v = fn(sa, sb)
        if v is not None and math.isfinite(v):
            stats.append(v)
    if not stats:
        return {"ci_low": None, "ci_high": None}
    stats.sort()
    lo = stats[int((alpha / 2) * len(stats))]
    hi = stats[min(len(stats) - 1, int((1 - alpha / 2) * len(stats)))]
    return {"ci_low": round(lo, 6), "ci_high": round(hi, 6), "method": f"percentile bootstrap B={n_boot}",
            "seed": seed}

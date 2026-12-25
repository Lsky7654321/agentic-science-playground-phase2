"""Cell semantics: missing vs below-LOD vs sentinel vs zero, numbers, units.

The distinctions the rubric cares about:

    "" / NA / n.d.          -> missing (no value recorded)
    "<0.01"                 -> below detection limit (a censored value, not zero)
    -999 / -9999            -> storage sentinel (a code, not a measurement)
    0                       -> a real zero, kept

Getting these wrong is the difference between a clean table and a lie.
"""
from __future__ import annotations

import math
import re
import unicodedata
from typing import Optional

MISSING_TOKENS = {
    "", "na", "n/a", "n.a.", "nan", "null", "none", "missing", "nd", "n.d.",
    "n.d", "n/d", "nr", "nc", "not detected", "notdetected", "未检出", "未检测",
    "缺失", "缺", "无", "-", "--", "---", "—", "–", "−", "…", "...", "؟",
}

# "not detected" is a censored observation, not an absence of record
NOT_DETECTED_TOKENS = {"nd", "n.d.", "n.d", "not detected", "未检出", "未检测"}

DEFAULT_SENTINELS = {-999.0, -9999.0, -99999.0, 9999.0, 99999.0}

_SCI = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)[eE][+-]?\d+$")
_NUM = re.compile(r"^[+-]?(?:\d[\d ,.]*|\d*\.\d+)$")
_LOD = re.compile(r"^\s*(?:<|≤|<=|＜|<span[^>]*>)?\s*([0-9][0-9.,]*)\s*$")


def _nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s or "").replace("\u00a0", " ").replace("\u2212", "-").strip()


def is_missing_token(s: str) -> bool:
    return _nfkc(s).lower() in MISSING_TOKENS


def parse_number(s: str) -> Optional[float]:
    """Numbers with thousands separators, decimal commas, scientific notation."""
    t = _nfkc(s).replace(" ", "")
    if not t:
        return None
    if t.lower() in ("nan", "na", "null"):
        return None
    t = t.rstrip("%")
    if _SCI.match(t.replace(",", "")) or re.match(r"^[+-]?(\d+\.?\d*|\.\d+)[eE][+-]?\d+$", t):
        try:
            return float(t.replace(",", ""))
        except ValueError:
            return None
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):          # 1.234,56  -> European
            t = t.replace(".", "").replace(",", ".")
        else:                                      # 1,234.56 -> US
            t = t.replace(",", "")
    elif "," in t:
        parts = t.split(",")
        if len(parts) == 2 and len(parts[1]) == 3 and parts[0].lstrip("+-").isdigit():
            t = t.replace(",", "")                # 1,234 -> thousands
        else:
            t = t.replace(",", ".")               # 0,41 -> decimal comma
    t = t.replace(" ", "")
    if not re.match(r"^[+-]?(\d+\.?\d*|\.\d+)$", t):
        return None
    try:
        v = float(t)
        return v if math.isfinite(v) else None
    except ValueError:
        return None


def classify(raw: str, sentinel_codes: Optional[set[float]] = None) -> dict:
    """One cell -> {kind, value, note}. kind in number|missing|below_lod|sentinel|text."""
    s = (raw or "").strip()
    if s == "":
        return {"kind": "missing", "value": None, "note": "空值"}
    low = _nfkc(s).lower()
    if low in NOT_DETECTED_TOKENS or low == "nd":
        return {"kind": "missing", "value": None, "note": "未检出 (ND)，按缺失记录并保留原词"}
    if low in MISSING_TOKENS:
        return {"kind": "missing", "value": None, "note": f"缺失标记 {s!r}"}
    m = _LOD.match(s)
    if m and ("<" in s or "≤" in s or "＜" in s):
        return {"kind": "below_lod", "value": None, "note": f"低于检出限 {m.group(1)}"}
    num = parse_number(s)
    if num is not None:
        sents = DEFAULT_SENTINELS if sentinel_codes is None else set(sentinel_codes)
        if num in sents:
            return {"kind": "sentinel", "value": num, "note": f"哨兵码 {num:g}"}
        return {"kind": "number", "value": num, "note": ""}
    return {"kind": "text", "value": None, "note": "非数值文本"}


# --------------------------------------------------------------------------- #
# units
# --------------------------------------------------------------------------- #
_MU = "µμu"
_PREFIX = {"n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "": 1.0,
           "k": 1e3, "M": 1e6, "c": 1e-2}

# dimension -> {unit: factor to the dimension's base unit}
_MASS_CONC = {"g/L": 1.0, "mg/mL": 1.0, "mg/L": 1e-3, "µg/mL": 1e-3, "μg/mL": 1e-3,
              "ug/mL": 1e-3, "mcg/mL": 1e-3, "µg/L": 1e-6, "μg/L": 1e-6,
              "ng/mL": 1e-6, "ng/L": 1e-9, "pg/mL": 1e-9, "g/mL": 1e3, "kg/L": 1e3}
_MOLAR = {"M": 1.0, "mM": 1e-3, "µM": 1e-6, "μM": 1e-6, "uM": 1e-6, "nM": 1e-9, "pM": 1e-12}
_MASS = {"kg": 1e3, "g": 1.0, "mg": 1e-3, "µg": 1e-6, "μg": 1e-6, "ug": 1e-6, "ng": 1e-9}
_VOL = {"L": 1.0, "mL": 1e-3, "µL": 1e-6, "μL": 1e-6, "uL": 1e-6}
_LEN = {"km": 1e3, "m": 1.0, "cm": 1e-2, "mm": 1e-3, "µm": 1e-6, "μm": 1e-6, "um": 1e-6, "nm": 1e-9}
_TIME = {"s": 1.0, "ms": 1e-3, "min": 60.0, "h": 3600.0, "d": 86400.0}

_DIMS = {"mass_concentration": _MASS_CONC, "molar_concentration": _MOLAR, "mass": _MASS,
         "volume": _VOL, "length": _LEN, "time": _TIME}


def _norm(u: str) -> str:
    return (u or "").strip().replace("μ", "µ").replace(" ", "")


def unit_info(u: str) -> Optional[dict]:
    u = _norm(u)
    if not u:
        return None
    for dim, table in _DIMS.items():
        if u in table:
            return {"dimension": dim, "factor": table[u]}
    if u in ("°C", "C", "℃"):
        return {"dimension": "temperature", "factor": 1.0, "offset": 0.0}
    if u in ("K",):
        return {"dimension": "temperature", "factor": 1.0, "offset": -273.15}
    if u in ("°F", "F"):
        return {"dimension": "temperature", "factor": 5 / 9, "offset": 32.0}
    if u in ("%", "percent"):
        return {"dimension": "percent", "factor": 1.0}
    return None


def convert(value: float, from_unit: str, to_unit: str) -> Optional[tuple[float, float]]:
    """Return (converted, factor). Only within one dimension; None if incompatible."""
    a, b = unit_info(from_unit), unit_info(to_unit)
    if not a or not b or a["dimension"] != b["dimension"]:
        return None
    if a["dimension"] == "temperature":
        if a.get("offset") is not None:                 # normalise to Celsius first
            c = value * a["factor"] + (a["offset"] or 0.0) if from_unit.startswith("°F") else value + (a["offset"] or 0.0)
        else:
            c = value
        if to_unit in ("°F", "F"):
            return c * 9 / 5 + 32, 1.0
        if to_unit == "K":
            return c + 273.15, 1.0
        return c, 1.0
    factor = a["factor"] / b["factor"]
    return value * factor, factor


def is_convertible(from_unit: str, to_unit: str) -> bool:
    a, b = unit_info(from_unit), unit_info(to_unit)
    return bool(a and b and a["dimension"] == b["dimension"])

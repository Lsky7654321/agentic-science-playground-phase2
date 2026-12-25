#!/usr/bin/env python3
"""ARM entrypoint: inventory + auto charts, result.json written early and on error."""
from __future__ import annotations
import json, os, sys, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
INPUT = os.environ.get("CASE_DIR") or "/input"; OUT = os.environ.get("OUT_DIR") or "/app/output"

def _write(status, reason, extra=None):
    try:
        os.makedirs(OUT, exist_ok=True)
        payload = {"schema_version": "viz-report/1.0", "case_id": None, "status": status,
                   "status_reason": reason, "figures": [], "uncertainty": [{"what": "runtime", "detail": reason}]}
        if extra: payload.update(extra)
        json.dump(payload, open(os.path.join(OUT, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass

def main() -> int:
    _write("cannot_determine", "run started; no figure yet")
    try:
        from vizpack.cli import main as cli
    except Exception as exc:
        _write("cannot_determine", f"skill failed to import: {type(exc).__name__}: {exc}", {"traceback": traceback.format_exc()[-4000:]})
        return 0
    try:
        cli(["inventory", "--input", INPUT, "--out", OUT])
        inv = json.load(open(os.path.join(OUT, "inventory.json"), encoding="utf-8"))
        t = inv["tables"][0]["name"] if inv.get("tables") else None
        if t:
            cli(["auto", "--input", INPUT, "--out", OUT, "--table", t])
            cli(["verify", "--out", OUT])
            _write("success", "figures generated from the first table", {"figures": json.load(open(os.path.join(OUT, "figures.json"), encoding="utf-8"))})
    except Exception as exc:
        _write("partial", f"auto chart failed: {type(exc).__name__}: {exc}", {"traceback": traceback.format_exc()[-4000:]})
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        _write("cannot_determine", "entrypoint crashed", {"traceback": traceback.format_exc()[-4000:]})
        sys.exit(0)

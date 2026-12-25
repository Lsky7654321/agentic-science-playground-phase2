#!/usr/bin/env python3
"""ARM entrypoint: run the multi-step analysis, result.json written early."""
from __future__ import annotations
import json, os, sys, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
INPUT = os.environ.get("CASE_DIR") or "/input"; OUT = os.environ.get("OUT_DIR") or "/app/output"

def _write(status, reason, extra=None):
    try:
        os.makedirs(OUT, exist_ok=True)
        payload = {"schema_version": "multi-analysis/1.0", "case_id": None, "status": status,
                   "status_reason": reason, "summary": {}, "steps": [], "figures": [],
                   "uncertainty": [{"what": "runtime", "detail": reason}]}
        if extra: payload.update(extra)
        json.dump(payload, open(os.path.join(OUT, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass

def main() -> int:
    _write("cannot_determine", "run started; analysis not finished yet")
    try:
        from analysispack import main as M
    except Exception as exc:
        _write("cannot_determine", f"skill failed to import: {type(exc).__name__}: {exc}", {"traceback": traceback.format_exc()[-4000:]})
        return 0
    try:
        r = M.run(INPUT, OUT)
        r["case_id"] = None
        _write(r["status"], r["status_reason"], {k: v for k, v in r.items() if k not in ("status", "status_reason")})
    except Exception as exc:
        _write("partial", f"analysis failed: {type(exc).__name__}: {exc}", {"traceback": traceback.format_exc()[-4000:]})
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        _write("cannot_determine", "entrypoint crashed", {"traceback": traceback.format_exc()[-4000:]})
        sys.exit(0)

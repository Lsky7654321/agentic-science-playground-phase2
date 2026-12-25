#!/usr/bin/env python3
"""ARM entrypoint: inspect -> apply -> verify, with an honest result written early."""
from __future__ import annotations
import json, os, sys, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

INPUT = os.environ.get("CASE_DIR") or "/input"
OUT = os.environ.get("OUT_DIR") or "/app/output"


def _write(status, reason, extra=None):
    try:
        os.makedirs(OUT, exist_ok=True)
        payload = {"schema_version": "data-cleanse/1.0", "case_id": None,
                   "status": status, "status_reason": reason,
                   "counts": {}, "tables": [], "checks": {},
                   "uncertainty": [{"what": "runtime", "detail": reason}]}
        if extra: payload.update(extra)
        json.dump(payload, open(os.path.join(OUT, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)
    except Exception:
        pass


def main() -> int:
    _write("cannot_determine", "run started; cleaning not completed yet")
    try:
        from datapack.cli import main as cli
    except Exception as exc:
        _write("cannot_determine", f"skill failed to import: {type(exc).__name__}: {exc}",
               {"traceback": traceback.format_exc()[-4000:]})
        return 0
    for step in ("inspect", "apply", "verify"):
        argv = [step, "--input", INPUT, "--out", OUT] if step != "verify" else [step, "--out", OUT]
        try:
            cli(argv)
        except SystemExit as exc:
            if int(exc.code or 0) not in (0, None) and step != "verify":
                _write("partial", f"{step} exited {exc.code}")
        except Exception as exc:
            _write("partial", f"{step} failed: {type(exc).__name__}: {exc}",
                   {"traceback": traceback.format_exc()[-4000:]})
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        _write("cannot_determine", "entrypoint crashed", {"traceback": traceback.format_exc()[-4000:]})
        sys.exit(0)

"""Entry point: python3 scripts/run.py inventory|describe|compare|sql ..."""
from __future__ import annotations
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from statpack.cli import main  # noqa: E402
if __name__ == "__main__":
    raise SystemExit(main())

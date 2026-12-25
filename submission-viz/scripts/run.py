"""Entry point: python3 scripts/run.py inventory|chart|auto|verify ..."""
from __future__ import annotations
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vizpack.cli import main  # noqa: E402
if __name__ == "__main__":
    raise SystemExit(main())

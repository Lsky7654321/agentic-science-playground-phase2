"""Entry point: python3 scripts/run.py run --input /input --out /app/output [--alpha 0.05]"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysispack import main as M  # noqa: E402

if __name__ == "__main__":
    p = argparse.ArgumentParser(prog="multi-analysis")
    s = p.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("run"); a.add_argument("--input", default="/input"); a.add_argument("--out", default="/app/output"); a.add_argument("--alpha", type=float, default=0.05)
    b = s.add_parser("verify"); b.add_argument("--out", default="/app/output")
    args = p.parse_args()
    if args.cmd == "verify":
        r = json.load(open(os.path.join(args.out, "result.json"), encoding="utf-8"))
        print(json.dumps({"status": r.get("status"), "summary": r.get("summary")}, ensure_ascii=False)); sys.exit(0)
    r = M.run(args.input, args.out, args.alpha)
    print(json.dumps({"status": r["status"], "summary": r["summary"]}, ensure_ascii=False))

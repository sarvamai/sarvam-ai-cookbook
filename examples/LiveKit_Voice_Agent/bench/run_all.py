"""Run every config over the caller corpus, one process per take, configs interleaved per caller.

    python bench/run_all.py                                  # 4 scripts x 2 voices x 3 configs
    python bench/run_all.py --voices shreya_hi_conversational --configs blog tuned

Takes run one at a time, so they don't compete for CPU or network. Interleaving the configs (rotated so
none always runs first) keeps network drift from favouring one. A failed take is reported and skipped.
"""
import argparse
import subprocess
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parent
SCRIPTS = ["A_cooperative", "B_delay", "C_english", "D_dispute"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--voices", nargs="+", default=["shreya_hi_conversational", "rahul_hi_conversational"])
    ap.add_argument("--configs", nargs="+", default=["blog", "tuned", "defaults_balanced"])
    ap.add_argument("--timeout", type=int, default=400, help="seconds per take")
    a = ap.parse_args()
    i, failed = 0, 0
    for script in SCRIPTS:
        for voice in a.voices:
            order = a.configs[i % len(a.configs):] + a.configs[: i % len(a.configs)]
            i += 1
            for cfg in order:
                cmd = [sys.executable, str(BENCH / "blog_e2e.py"), "--config", cfg,
                       "--caller", f"syn/{script}__{voice}"]
                try:
                    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=a.timeout)
                    ok = r.returncode == 0
                    print(r.stdout.strip().splitlines()[-1] if ok and r.stdout.strip() else f"FAILED {cfg} {script} {voice}")
                except subprocess.TimeoutExpired:
                    ok = False
                    print(f"TIMEOUT {cfg} {script} {voice}")
                failed += not ok
    print(f"done, {failed} failed")


if __name__ == "__main__":
    main()

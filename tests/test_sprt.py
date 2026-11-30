#!/usr/bin/env python3
"""
Pass/fail tests for tools/sprt.py. Run from repo root:
    python tests/test_sprt.py          (~3-5 min: includes the block-bootstrap calibration)
Exit code 1 if any test fails.
"""
import math
import os
import subprocess
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from sprt import SPRT, KILL, PASS, CONTINUE  # noqa: E402

MU_GOOD, MU_BAD, SIGMA = 0.054, -0.10, 0.747
results = []


def check(name, cond, detail=""):
    results.append(bool(cond))
    print(f"{'PASS' if cond else 'FAIL'}  {name}  {detail}")


# T1 Wald boundaries
t = SPRT(MU_GOOD, MU_BAD, SIGMA, 0.10, 0.05)
check("T1 boundaries = ln((1-b)/a), ln(b/(1-a))",
      abs(t.upper - math.log(0.95 / 0.10)) < 1e-12 and abs(t.lower - math.log(0.05 / 0.90)) < 1e-12,
      f"upper={t.upper:.3f} lower={t.lower:.3f}")

# T2 obvious streams decide the obvious way
check("T2a steady -1R losses -> KILL", SPRT(MU_GOOD, MU_BAD, SIGMA).run([-1.0] * 600) == KILL)
check("T2b steady +1R wins -> PASS", SPRT(MU_GOOD, MU_BAD, SIGMA).run([1.0] * 600) == PASS)
check("T2c no data -> CONTINUE", SPRT(MU_GOOD, MU_BAD, SIGMA).state == CONTINUE)

# T3 bad input refused
try:
    SPRT(MU_GOOD, MU_BAD, SIGMA).step(float("nan"))
    check("T3 NaN trade raises", False)
except ValueError:
    check("T3 NaN trade raises", True)

# T4 independent normal trades, deff=1: Wald error rates within nominal (+MC tolerance)
rng = np.random.default_rng(1)
N = 2000
fk = np.mean([SPRT(MU_GOOD, MU_BAD, SIGMA, deff=1.0).run(rng.normal(MU_GOOD, SIGMA, 600)) == KILL for _ in range(N)])
fp = np.mean([SPRT(MU_GOOD, MU_BAD, SIGMA, deff=1.0).run(rng.normal(MU_BAD, SIGMA, 600)) == PASS for _ in range(N)])
check("T4 iid: false KILL <= 0.12, false PASS <= 0.07", fk <= 0.12 and fp <= 0.07, f"falseKILL={fk:.3f} falsePASS={fp:.3f}")

# T5 calibration on the real dependence: week-block bootstrap of backtest residuals, <=4 trades/week
bt = pd.read_csv(os.path.join(ROOT, "backtest_tiered_20260422_1546.csv"))
bt["R"] = bt["pnl"] / 6000.0
bt["wk"] = pd.to_datetime(bt["entry_date"]).dt.to_period("W")
blocks = [g["R"].values - bt["R"].mean() for _, g in bt.groupby("wk")]


def history(mu, n=600, per_week=4):
    out = []
    while len(out) < n:
        b = blocks[rng.integers(len(blocks))]
        if len(b) > per_week:
            b = rng.choice(b, per_week, replace=False)
        out.extend(b + mu)
    return out[:n]


def oc(mu, deff, n=1200):
    st, ns = [], []
    for _ in range(n):
        s = SPRT(MU_GOOD, MU_BAD, SIGMA, deff=deff)
        st.append(s.run(history(mu)))
        ns.append(s.n)
    return np.array(st), np.array(ns)


sg, ng = oc(MU_GOOD, 2.4)
sb, nb = oc(MU_BAD, 2.4)
fk, fp = (sg == KILL).mean(), (sb == PASS).mean()
check("T5 block bootstrap, deff=2.4: false KILL <= 0.12, false PASS <= 0.05", fk <= 0.12 and fp <= 0.05,
      f"falseKILL={fk:.3f} falsePASS={fp:.3f}")
print(f"      bad system killed: median {np.median(nb[sb == KILL]):.0f} trades, 90th pct {np.percentile(nb[sb == KILL], 90):.0f}")
print(f"      good system: PASS {np.mean(sg == PASS):.0%} (median {np.median(ng[sg == PASS]):.0f} trades), "
      f"undecided at 600: {np.mean(sg == 'INCONCLUSIVE_MAX_TRADES'):.0%}")

# T6 ignoring dependence is unsafe: deff=1 on the same data breaks the false-KILL target
s1, _ = oc(MU_GOOD, 1.0, n=800)
check("T6 deff=1 on dependent data exceeds alpha (proves the correction is needed)",
      (s1 == KILL).mean() > 0.15, f"falseKILL(deff=1)={(s1 == KILL).mean():.3f}")

# T7 CLI runs on the real paper record
out = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "sprt.py"), "--file",
                      os.path.join(ROOT, "paper_trades.csv")], capture_output=True, text=True)
check("T7 CLI runs on paper_trades.csv", out.returncode == 0 and "STATE:" in out.stdout,
      out.stdout.strip().splitlines()[-1] if out.stdout else out.stderr[-200:])

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)

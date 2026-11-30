#!/usr/bin/env python3
"""
tools/sprt.py — Sequential probability ratio test (Wald) used as a KILL SWITCH.

Why a kill switch and not a "prove it works" gate (see reports/3/POWER_SPRT.md):
confirming an edge of the size the backtest claims needs ~900 trades before costs
(~2,400 after costs). Live trading at ~15 trades/month can never do that.
What it CAN do quickly is tell "behaving like the backtest" from "clearly broken".

Hypotheses, on per-trade R = pnl / RISK_PER_TRADE, after costs:
    H_good:  mean R = mu_good   (backtest after exact costs: +0.054 R; replace with Phase 5 honest number)
    H_bad:   mean R = mu_bad    (a clearly losing system)
Errors:
    alpha = P(KILL   | system is good)   false kill
    beta  = P(PASS   | system is bad)    false pass   <- the expensive one with real money
Dependence: trades opened in the same week are correlated (design effect ~3.1),
so each trade's log-likelihood increment is divided by `deff` (2.4, calibrated at the live
pace of <=4 trades/week; recalibrate if the pace changes).
Calibrated by week-block bootstrap of the backtest: tests/test_sprt.py.

CLI (repo root):
    python tools/sprt.py                       # status on paper_trades.csv, default params
    python tools/sprt.py --mu-good 0.066 --mu-bad -0.10 --cost-pct 0.25
"""
import argparse
import math
import os
import sys

RISK_PER_TRADE = 6000.0

KILL, PASS, CONTINUE, MAXED = "KILL", "PASS", "CONTINUE", "INCONCLUSIVE_MAX_TRADES"


class SPRT:
    def __init__(self, mu_good, mu_bad, sigma, alpha=0.10, beta=0.05, deff=2.4, max_trades=600):
        if not mu_good > mu_bad:
            raise ValueError("mu_good must be > mu_bad")
        if sigma <= 0 or deff < 1:
            raise ValueError("sigma > 0 and deff >= 1 required")
        self.mu_good, self.mu_bad, self.sigma = mu_good, mu_bad, sigma
        self.alpha, self.beta, self.deff, self.max_trades = alpha, beta, deff, max_trades
        # log LR of H_bad vs H_good: crossing upper -> KILL, lower -> PASS
        self.upper = math.log((1 - beta) / alpha)
        self.lower = math.log(beta / (1 - alpha))
        self.llr, self.n, self.state = 0.0, 0, CONTINUE

    def step(self, r):
        if self.state != CONTINUE:
            return self.state
        if not math.isfinite(r):
            raise ValueError("non-finite trade result")
        d = self.mu_bad - self.mu_good
        self.llr += (d / self.sigma ** 2) * (r - (self.mu_good + self.mu_bad) / 2) / self.deff
        self.n += 1
        if self.llr >= self.upper:
            self.state = KILL
        elif self.llr <= self.lower:
            self.state = PASS
        elif self.n >= self.max_trades:
            self.state = MAXED
        return self.state

    def run(self, rs):
        for r in rs:
            if self.step(r) != CONTINUE:
                break
        return self.state


def _exact_cost(row):
    """Charges for one recorded paper trade via costs.py (partial exit = second sell order)."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import costs
    q, entry = int(row["qty"]), float(row["entry"])
    pe = row.get("partial_exit_price")
    try:
        pe = float(pe)
    except (TypeError, ValueError):
        pe = float("nan")
    if math.isfinite(pe) and q >= 2:
        h = q // 2
        return costs.trade_cost(q * entry, [h * pe, (q - h) * float(row["exit_price"])], sell_days=["p", "x"])
    return costs.trade_cost(q * entry, [q * float(row["exit_price"])])


def paper_R(path, cost_pct=None):
    """cost_pct=None -> exact charges from costs.py; a number -> flat %% of capital (sensitivity only)."""
    import pandas as pd
    pt = pd.read_csv(path)
    c = pt[pt["status"] == "closed"].dropna(subset=["pnl"]).copy()
    if cost_pct is None:
        c["net"] = c["pnl"] - c.apply(_exact_cost, axis=1)
    else:
        c["net"] = c["pnl"] - c["capital"].astype(float) * cost_pct / 100.0
    c = c.sort_values(["exit_date", "id"])          # information arrives at exit
    return c, (c["net"] / RISK_PER_TRADE).tolist()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="paper_trades.csv")
    ap.add_argument("--mu-good", type=float, default=0.054,
                    help="after-cost mean R if the system works (backtest T10 after exact costs, Session 4)")
    ap.add_argument("--mu-bad", type=float, default=-0.10, help="after-cost mean R of a broken system")
    ap.add_argument("--sigma", type=float, default=0.747)
    ap.add_argument("--deff", type=float, default=2.4, help="calibrated: tests/test_sprt.py, <=4 trades/week")
    ap.add_argument("--alpha", type=float, default=0.10)
    ap.add_argument("--beta", type=float, default=0.05)
    ap.add_argument("--cost-pct", type=float, default=None,
                    help="flat round-trip %% of capital (sensitivity only); default = exact costs.py charges")
    a = ap.parse_args()
    c, rs = paper_R(a.file, a.cost_pct)
    t = SPRT(a.mu_good, a.mu_bad, a.sigma, a.alpha, a.beta, a.deff)
    path = []
    for r, (_, row) in zip(rs, c.iterrows()):
        st = t.step(r)
        path.append((row["exit_date"], row["id"], t.llr, st))
        if st != CONTINUE:
            break
    print(f"H_good mu={a.mu_good:+.3f}R  H_bad mu={a.mu_bad:+.3f}R  sigma={a.sigma}  deff={a.deff}  "
          f"alpha={a.alpha} beta={a.beta}  cost={'exact costs.py' if a.cost_pct is None else str(a.cost_pct) + '%'}")
    print(f"boundaries: KILL at llr >= {t.upper:.2f}   PASS at llr <= {t.lower:.2f}")
    print(f"trades used: {t.n}   llr: {t.llr:.2f}   STATE: {t.state}")
    if t.state == KILL:
        print(f"  killed at {path[-1][1]} (exit {path[-1][0]})")
    sys.exit(0)


if __name__ == "__main__":
    main()

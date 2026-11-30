#!/usr/bin/env python3
"""
tools/benchmark.py — The null to beat: Nifty200 Momentum 30 ETF, buy and hold, same costs.py model.

Long history: NSE Indices' own TRI CAGRs (whitepaper "momentum-strategy-whitepaper_2026", as on
27-Feb-2026: N200M30 TRI 10y 20.16%, Nifty 200 TRI 10y 15.74%), minus ETF expense ratio.
Recent history: ETF prices from yfinance (MOMENTUM.NS, listed Aug 2022).
Bot side: backtest trades with exact costs + annual STCG tax, expressed per rupee actually deployed.

Usage (repo root): python tools/benchmark.py
"""
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import costs  # noqa: E402
from apply_costs import backtest_frame, fy  # noqa: E402

CAPITAL = 600_000
TRI_10Y = {"Nifty200 Momentum 30 TRI": 0.2016, "Nifty 200 TRI": 0.1574}   # NSE Indices, to 27-Feb-2026
ETF_ER = {"Nifty200 Momentum 30 TRI": 0.0030, "Nifty 200 TRI": 0.0005}   # cheapest ETF expense ratios (approx.)
BACKTEST = os.path.join(ROOT, "backtest_tiered_20260422_1546.csv")


def etf_buy_hold(cagr, er, years=10, capital=CAPITAL):
    """Buy once, hold, sell at the end: ETF STT 0.001% on sale only, LTCG 12.5% above 1.25L + cess."""
    buy = costs.leg("buy", capital)
    buy_cost = buy["total"] - buy["stt"]                       # no STT on ETF purchase
    v = capital * (1 + cagr - er) ** years
    sell = costs.leg("sell", v)
    sell_cost = sell["total"] - sell["stt"] + round(0.00001 * v)
    gain = v - capital - buy_cost - sell_cost
    end = v - buy_cost - sell_cost - costs.ltcg_tax(gain)
    return end, (end / capital) ** (1 / years) - 1


def bot_per_rupee():
    bt = pd.read_csv(BACKTEST)
    f = backtest_frame(BACKTEST)
    hold = (pd.to_datetime(bt.exit_date) - pd.to_datetime(bt.entry_date)).dt.days.clip(lower=1)
    rupee_days = (bt.capital * hold).sum()
    yt = costs.YearTax()
    f["fy"] = f.exit_date.map(fy)
    for y, g in f.groupby("fy"):
        yt.close_year(y, g.pnl.sum(), g.stt.sum(), g.other.sum())
    tax = sum(v["tax"] for v in yt.years.values())
    gross = f.pnl.sum()
    net = gross - f.stt.sum() - f.other.sum()
    days = pd.bdate_range(pd.to_datetime(bt.entry_date).min(), pd.to_datetime(bt.exit_date).max())
    dep = pd.Series(0.0, index=days)
    for e, x, c in zip(pd.to_datetime(bt.entry_date), pd.to_datetime(bt.exit_date), bt.capital):
        dep[(dep.index >= e) & (dep.index < x)] += c
    return {"gross": gross / rupee_days * 365, "after_costs": net / rupee_days * 365,
            "after_tax": (net - tax) / rupee_days * 365, "median_deployed": dep.median(), "max_deployed": dep.max()}


def etf_recent(path=None):
    import yfinance as yf
    d = yf.download("MOMENTUM.NS", period="max", progress=False, auto_adjust=False)
    if isinstance(d.columns, pd.MultiIndex):
        d.columns = d.columns.get_level_values(0)
    c = d["Close"].dropna()
    out = {}
    for a, b in [("2024-01-01", "2026-12-31"), ("2025-01-01", "2025-12-31"), ("2026-04-17", "2026-11-26")]:
        x = c[(c.index >= a) & (c.index <= b)]
        out[f"{a}..{b}"] = (x.iloc[-1] / x.iloc[0] - 1, (x / x.cummax() - 1).min())
    return out


if __name__ == "__main__":
    print("10-year buy & hold of Rs 6L, after ETF costs + LTCG at sale:")
    for k, cagr in TRI_10Y.items():
        end, r = etf_buy_hold(cagr, ETF_ER[k])
        print(f"  {k:26s} -> Rs {end:>10,.0f}  = {r:.1%}/yr after tax  (~Rs {(end - CAPITAL) / 120:,.0f}/month)")
    b = bot_per_rupee()
    print("\nBot backtest T10, return per rupee actually deployed (simple, best case = always fully invested):")
    print(f"  before costs {b['gross']:.1%}/yr | after costs {b['after_costs']:.1%}/yr | after costs+tax {b['after_tax']:.1%}/yr")
    print(f"  capital it actually used: median Rs {b['median_deployed']:,.0f}, max Rs {b['max_deployed']:,.0f} (live has Rs 6L, cap Rs 3.6L)")
    print("\nETF (MOMENTUM.NS) recent periods: return, max drawdown")
    for k, (r, dd) in etf_recent().items():
        print(f"  {k}: {r:+.1%}  maxDD {dd:.1%}")

#!/usr/bin/env python3
"""
tools/replay_exits.py — Re-run every paper trade through the LIVE exit logic
(scoreboard.process_trade) on clean daily bars and compare with what is recorded.

Purpose: find paper-trade rows whose recorded outcome differs from what the
bot's own rules produce on clean data (NaN price days, missed SL/target, etc.).

Read-only. Writes nothing unless --out is given (writes a report CSV there).

Usage (repo root):
    python tools/replay_exits.py                    # print mismatches
    python tools/replay_exits.py --out replay.csv   # also save full report
"""
import argparse
import math
import os
import sys
from datetime import date

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import scoreboard as sb  # noqa: E402  (live logic, imported not re-implemented)

PNL_TOL = 10.0     # Rs (paise rounding in SL fills is not a mismatch)
PRICE_TOL = 0.05   # Rs


def original_levels(row):
    """Recover the as-alerted SL. Live SL is overwritten to entry after a partial.
    analyzer: sl = entry - 2*ATR, target = entry + 3*ATR  ->  sl = entry - (2/3)(target-entry)."""
    entry, target = float(row["entry"]), float(row["target"])
    return round(entry - (2.0 / 3.0) * (target - entry), 2)


def fresh_trade(row):
    t = {k: ("" if (isinstance(v, float) and math.isnan(v)) else v) for k, v in row.items()}
    t.update({
        "status": "open", "qty_open": int(row["qty"]), "qty_closed": 0,
        "sl": original_levels(row), "exit_date": "", "exit_price": "",
        "exit_reason": "", "partial_exit_price": "", "partial_exit_date": "",
        "partial_pnl": "", "pnl": "", "result": "", "days_held": "",
    })
    return t


def load_bars(tickers, start):
    import yfinance as yf
    out = {}
    for i in range(0, len(tickers), 4):  # batch size <= 4 (known yfinance duplicate bug)
        batch = tickers[i:i + 4]
        raw = yf.download(batch, start=start, interval="1d", progress=False,
                          auto_adjust=False, group_by="ticker")  # raw = what live saw (it only uses the latest bar)
        for t in batch:
            df = raw[t] if len(batch) > 1 else raw
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            out[t] = df.dropna(subset=["High", "Low", "Close"])
    return out


def replay(row, bars):
    t = fresh_trade(row)
    entry_d = date.fromisoformat(row["date"])
    for ts, b in bars.iterrows():
        d = ts.date()
        if d < entry_d:   # live scoreboard processes the trade-date bar itself (date = day after signal)
            continue
        bar = {"high": float(b["High"]), "low": float(b["Low"]),
               "close": float(b["Close"]), "date": d.isoformat()}
        if sb.process_trade(t, bar, trade_date=d):
            return t
    return t  # still open


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="paper_trades.csv")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    pt = pd.read_csv(a.file, dtype={"id": str})
    pt = pt[pt["status"].isin(["closed"])].copy()
    bars = load_bars(sorted(pt["ticker"].unique()), start=pt["date"].min())

    rows = []
    for _, r in pt.iterrows():
        rep = replay(r.to_dict(), bars[r["ticker"]])
        rec_pnl = r["pnl"]
        rp = rep.get("pnl")
        rows.append({
            "id": r["id"], "ticker": r["ticker"], "date": r["date"],
            "rec_exit_date": r["exit_date"], "rep_exit_date": rep.get("exit_date"),
            "rec_reason": r["exit_reason"], "rep_reason": rep.get("exit_reason"),
            "rec_exit_price": r["exit_price"], "rep_exit_price": rep.get("exit_price"),
            "rec_pnl": rec_pnl, "rep_pnl": rp,
            "rep_partial_pnl": rep.get("partial_pnl"),
            "rep_result": rep.get("result"), "rep_days_held": rep.get("days_held"),
        })
    rep = pd.DataFrame(rows)

    def mismatch(x):
        if pd.isna(x.rec_pnl) or x.rep_pnl in ("", None):
            return "MISSING_PNL" if pd.isna(x.rec_pnl) else "REPLAY_OPEN"
        if x.rec_reason != x.rep_reason or x.rec_exit_date != x.rep_exit_date:
            return "DIFF_EXIT"
        if abs(float(x.rec_pnl) - float(x.rep_pnl)) > PNL_TOL:
            return "DIFF_PNL"
        return "OK"

    rep["check"] = rep.apply(mismatch, axis=1)
    print(rep["check"].value_counts().to_string())
    bad = rep[rep.check != "OK"]
    if len(bad):
        cols = ["id", "ticker", "check", "rec_exit_date", "rep_exit_date", "rec_reason",
                "rep_reason", "rec_exit_price", "rep_exit_price", "rec_pnl", "rep_pnl"]
        print(bad[cols].to_string(index=False))
    ok = rep[rep.rep_pnl.astype(str) != ""]
    print(f"\nTotal PnL  recorded={pt.pnl.sum():,.0f}  replay={pd.to_numeric(ok.rep_pnl).sum():,.0f}")
    if a.out:
        rep.to_csv(a.out, index=False)


if __name__ == "__main__":
    main()

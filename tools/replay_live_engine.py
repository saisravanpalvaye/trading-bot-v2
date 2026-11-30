#!/usr/bin/env python3
"""
tools/replay_live_engine.py — Day-by-day replay of the LIVE pipeline on clean history.

Each trading day D, in the same order as the GitHub jobs:
  1. scoreboard (3:35 PM): scoreboard.process_trade on bar D for every open trade
  2. brain (8 PM):         monthly floor + consecutive-loss multiplier (brain.py logic),
                           Nifty regime + VIX as of D, analyzer.run_screener on data up to D
  3. alert:                alert.log_paper_trades (capital gate 60%, max 2/sector/day,
                           already-open skip) with trade date = next trading day

Live modules are IMPORTED, not re-implemented. Only the data source differs:
yfinance raw daily bars (split-adjusted, not dividend-adjusted — what the live job saw),
sliced to "as of D". Stock history is cut to ~2y (FETCH_PERIOD), sectors/Nifty to 60d.

Usage (repo root):
    python tools/replay_live_engine.py --start 2026-04-17 --end 2026-11-27 --out reports/x.csv
Writes the simulated paper_trades rows to --out. Read-only for the repo otherwise.
"""
import argparse
import contextlib
import csv
import io
import os
import pickle
import sys
import tempfile
from datetime import date

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import config  # noqa: E402
import analyzer  # noqa: E402
import alert  # noqa: E402
import brain  # noqa: E402
import scoreboard as sb  # noqa: E402

STOCK_BARS = 500    # ~2y of trading days (fetcher FETCH_PERIOD = "2y")
INDEX_BARS = 42     # ~60 calendar days (sector / Nifty fetch period="60d")
CACHE = os.path.join(tempfile.gettempdir(), "replay_live_cache.pkl")


def _dl(tickers, start):
    import yfinance as yf
    out = {}
    for i in range(0, len(tickers), 4):
        batch = tickers[i:i + 4]
        raw = yf.download(batch, start=start, interval="1d", progress=False,
                          auto_adjust=False, group_by="ticker", threads=False)
        for t in batch:
            try:
                df = raw[t] if (isinstance(raw.columns, pd.MultiIndex) and t in raw.columns.get_level_values(0)) else raw
                if isinstance(df.columns, pd.MultiIndex):
                    lvl = [i for i in range(df.columns.nlevels) if "Close" in df.columns.get_level_values(i)][0]
                    df.columns = df.columns.get_level_values(lvl)
                df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
                df = df.dropna(subset=["high", "low", "close"])
                if len(df):
                    out[t] = df
            except (KeyError, IndexError):
                print(f"  no data: {t}")
    return out


def load_data(start_data):
    if os.path.exists(CACHE):
        with open(CACHE, "rb") as f:
            c = pickle.load(f)
        if c.get("start") <= start_data:
            return c
    stocks = _dl(list(config.WATCHLIST), start_data)
    proxies = sorted({p for p in config.SECTOR_PROXY.values() if p})
    idx = _dl(proxies + ["^NSEI", "^INDIAVIX"], start_data)
    c = {"start": start_data, "stocks": stocks, "index": idx}
    with open(CACHE, "wb") as f:
        pickle.dump(c, f)
    return c


def nifty_rsi_adx(df):
    """Same formulas as fetcher.fetch_nifty on the last 60 days."""
    close, hi, lo = df["close"], df["high"], df["low"]
    d = close.diff()
    g = d.clip(lower=0).ewm(com=13, adjust=False, min_periods=14).mean()
    l_ = (-d.clip(upper=0)).ewm(com=13, adjust=False, min_periods=14).mean()
    rsi = float((100 - 100 / (1 + g / l_.replace(0, np.nan))).iloc[-1])
    tr = pd.concat([(hi - lo), (hi - close.shift()).abs(), (lo - close.shift()).abs()], axis=1).max(axis=1)
    atr_ = tr.ewm(span=14, adjust=False).mean()
    up = (hi - hi.shift()).clip(lower=0); dn = (lo.shift() - lo).clip(lower=0)
    up = up.where(up > dn, 0); dn = dn.where(dn > up, 0)
    pdi = up.ewm(span=14, adjust=False).mean() / atr_ * 100
    ndi = dn.ewm(span=14, adjust=False).mean() / atr_ * 100
    dx = (abs(pdi - ndi) / (pdi + ndi).replace(0, np.nan) * 100).fillna(0)
    adx = float(dx.ewm(span=14, adjust=False).mean().iloc[-1])
    return round(rsi, 1), round(adx, 1)


def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def monthly_pnl(rows, d):
    m = d.strftime("%Y-%m")
    tot = 0.0
    for r in rows:
        if r.get("status") == "closed" and str(r.get("exit_date", "")).startswith(m):
            try:
                tot += float(r.get("pnl") or 0)
            except ValueError:
                pass
    return tot


def _screener_with_rsi_div():
    """run_screener exactly as live before 2026-11-23 (RSI_DIVERGENCE detector enabled)."""
    import inspect, textwrap
    src = textwrap.dedent(inspect.getsource(analyzer.run_screener))
    assert "# _weekly_rsi_divergence," in src
    src = src.replace("# _weekly_rsi_divergence,", "_weekly_rsi_divergence,")
    ns = dict(vars(analyzer))
    exec(src, ns)
    return ns["run_screener"]


def run(start, end, out, rsi_div_until=None, picks_out=None):
    s0, e0 = pd.Timestamp(start), pd.Timestamp(end)
    data = load_data((s0 - pd.Timedelta(days=800)).strftime("%Y-%m-%d"))
    stocks, idx = data["stocks"], data["index"]
    days = [d for d in idx["^NSEI"].index if s0 <= d <= e0]
    all_days = list(idx["^NSEI"].index)

    tmp = tempfile.mkdtemp()
    pt_path, tl_path = os.path.join(tmp, "paper_trades.csv"), os.path.join(tmp, "trade_log.csv")
    analyzer.PAPER_TRADES_FILE = pt_path          # _open_tickers() reads this
    sb._send = lambda *a, **k: None
    alert._send_telegram = lambda *a, **k: None
    stats = {"days": 0, "vix_avoid": 0, "floor": 0, "picks": 0}
    screener_old = _screener_with_rsi_div() if rsi_div_until else None
    cut = date.fromisoformat(rsi_div_until) if rsi_div_until else None
    pick_log = []

    for D in days:
        d = D.date()
        # ── 1. scoreboard on bar D ─────────────────────────
        rows = read_rows(pt_path)
        for t in rows:
            if t.get("status") not in ("open", "partial"):
                continue
            if date.fromisoformat(t["date"]) > d:
                continue
            df = stocks.get(t["ticker"])
            if df is None or D not in df.index:
                continue
            b = df.loc[D]
            bar = {"high": float(b["high"]), "low": float(b["low"]),
                   "close": float(b["close"]), "date": d.isoformat()}
            with contextlib.redirect_stdout(io.StringIO()):
                sb.process_trade(t, bar, pt_path, d)
        if rows:
            sb._save_all_trades(rows, pt_path)
            sb.rebuild_trade_log(rows, tl_path)

        # ── 2. brain at 8 PM on day D ──────────────────────
        stats["days"] += 1
        if monthly_pnl(rows, d) < -abs(config.MONTHLY_LOSS_FLOOR):
            stats["floor"] += 1
            continue
        size_mult = brain.get_size_multiplier(tl_path) if os.path.exists(tl_path) else 1.0
        vix_df = idx.get("^INDIAVIX")
        vix_val = None
        if vix_df is not None and len(vix_df[vix_df.index <= D]):
            vix_val = round(float(vix_df[vix_df.index <= D]["close"].iloc[-1]), 1)
        vix_action = analyzer.get_vix_action(vix_val)
        if vix_action == "avoid":
            stats["vix_avoid"] += 1
        n = idx["^NSEI"][idx["^NSEI"].index <= D].tail(INDEX_BARS)
        n_rsi, n_adx = nifty_rsi_adx(n)
        all_data = {t: df[df.index <= D].tail(STOCK_BARS) for t, df in stocks.items()}
        sector_data = {p: (idx[p][idx[p].index <= D].tail(INDEX_BARS) if p in idx else None)
                       for p in {p for p in config.SECTOR_PROXY.values() if p}}
        with contextlib.redirect_stdout(io.StringIO()):
            fn = screener_old if (cut and d < cut) else analyzer.run_screener
            picks, regime, _ = fn(all_data, sector_data, n_rsi, n_adx,
                                  vix_val, vix_action, size_mult)
        i = all_days.index(D)
        if i + 1 >= len(all_days):
            continue
        trade_date = all_days[i + 1].date().isoformat()
        for pk in picks:
            pick_log.append({"trade_date": trade_date, "ticker": pk["ticker"], "setup_type": pk["setup_type"],
                             "sl": pk["sl"], "target": pk["target"], "partial_tgt": pk["partial_tgt"],
                             "qty": pk["qty"], "hold_days": pk["hold_days"], "conf_score": pk["conf_score"],
                             "entry": pk["entry"], "conf_label": pk["conf_label"], "regime": regime,
                             "vix": vix_val, "already_open": pk["already_open"]})
        if not picks:
            continue
        # ── 3. alert: trade date = next trading day ────────
        with contextlib.redirect_stdout(io.StringIO()):
            alert.log_paper_trades(picks, trade_date, pt_path)
        stats["picks"] += len(picks)

    # finish open trades on remaining bars
    rows = read_rows(pt_path)
    for D in [x for x in all_days if x > e0]:
        for t in rows:
            if t.get("status") in ("open", "partial") and D in stocks.get(t["ticker"], pd.DataFrame()).index:
                b = stocks[t["ticker"]].loc[D]
                with contextlib.redirect_stdout(io.StringIO()):
                    sb.process_trade(t, {"high": float(b["high"]), "low": float(b["low"]),
                                         "close": float(b["close"]), "date": D.date().isoformat()},
                                     pt_path, D.date())
    pd.DataFrame(rows).to_csv(out, index=False)
    if picks_out:
        pd.DataFrame(pick_log).to_csv(picks_out, index=False)
    print(f"days={stats['days']} vix_avoid_days={stats['vix_avoid']} floor_days={stats['floor']} "
          f"raw_picks={stats['picks']} logged_trades={len(rows)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rsi-div-until", default=None, help="enable RSI_DIVERGENCE before this date (live until 2026-11-23)")
    ap.add_argument("--picks-out", default=None, help="also write every raw pick per night")
    a = ap.parse_args()
    run(a.start, a.end, a.out, a.rsi_div_until, a.picks_out)

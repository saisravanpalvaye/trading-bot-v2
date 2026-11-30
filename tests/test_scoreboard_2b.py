#!/usr/bin/env python3
"""
Scenario tests for the Session 2b scoreboard fixes. Run from repo root:
    python tests/test_scoreboard_2b.py
Prints PASS/FAIL per scenario; exit code 1 if any fail.
"""
import csv
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import scoreboard as sb  # noqa: E402
import brain  # noqa: E402
PAPER_FIELDS = sb.PAPER_FIELDS

NAN = float("nan")
results = []


def check(name, cond, detail=""):
    results.append(cond)
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  — {detail}" if detail and not cond else ""))


def trade(**kw):
    t = {k: "" for k in PAPER_FIELDS}
    t.update(dict(id="PT-T1", date="2026-11-16", ticker="BHEL.NS", setup_type="TREND_PULLBACK",
                  conf_label="BUY", entry=436.30, sl=400.0, target=480.0, partial_tgt=470.0,
                  qty=205, qty_open=205, qty_closed=0, hold_days=8, status="open"))
    t.update(kw)
    return t


def run_monitor(rows, bar):
    d = tempfile.mkdtemp()
    pt, tl = os.path.join(d, "pt.csv"), os.path.join(d, "tl.csv")
    with open(pt, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=PAPER_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    sb._fetch_price = lambda ticker: dict(bar)
    sb._send = lambda *a, **k: None
    sb.monitor_and_close(pt, tl)
    with open(pt, newline="") as f:
        out = {r["id"]: r for r in csv.DictReader(f)}
    with open(tl, newline="") as f:
        log = list(csv.DictReader(f))
    return out, log


# S1 — the real failure: day-cap day with an empty (NaN) bar must NOT close the trade
out, log = run_monitor([trade()], dict(high=NAN, low=NAN, close=NAN, date="2026-11-26"))
check("S1 NaN bar on day-cap day leaves trade open", out["PT-T1"]["status"] == "open",
      out["PT-T1"]["status"])

# S2 — validator rejects NaN (NaN used to pass every comparison)
check("S2 is_valid_price_bar rejects NaN", sb.is_valid_price_bar(dict(high=NAN, low=NAN, close=NAN)) is False)

# S3 — late run: clock is past midnight but latest bar is 25 Nov -> only 7 days -> stay open
out, _ = run_monitor([trade()], dict(high=420.5, low=408.95, close=413.5, date="2026-11-25"))
check("S3 bar dated day 7 does not day-cap (wall clock ignored)", out["PT-T1"]["status"] == "open",
      out["PT-T1"]["status"])

# S4 — bar dated the 8th trading day closes DAY_CAP at that bar's close
out, log = run_monitor([trade()], dict(high=425.5, low=412.4, close=418.95, date="2026-11-26"))
r = out["PT-T1"]
ok = (r["status"] == "closed" and r["exit_reason"] == "DAY_CAP" and r["exit_date"] == "2026-11-26"
      and abs(float(r["pnl"]) - 205 * (418.95 - 436.30)) < 0.01)
check("S4 8th-day bar closes DAY_CAP with finite pnl", ok, str({k: r[k] for k in ("status", "exit_reason", "exit_date", "pnl")}))

# S5 — trade_log rebuilt: running twice never duplicates
closed = trade(id="PT-T2", status="closed", exit_date="2026-11-20", exit_price=440, exit_reason="DAY_CAP",
               pnl=760.0, result="WIN", days_held=8, qty_open=0)
_, log1 = run_monitor([closed, trade()], dict(high=420.5, low=408.95, close=413.5, date="2026-11-25"))
_, log2 = run_monitor([closed, trade()], dict(high=420.5, low=408.95, close=413.5, date="2026-11-25"))
check("S5 trade_log has no duplicates across re-runs",
      [x["id"] for x in log1] == ["PT-T2"] and [x["id"] for x in log2] == ["PT-T2"],
      f"{[x['id'] for x in log1]} / {[x['id'] for x in log2]}")

# S6 — NaN-pnl closed row is excluded from trade_log, so the monthly floor stays finite
bad = trade(id="PT-T3", status="closed", exit_date="2026-11-21", exit_price="nan", exit_reason="DAY_CAP",
            pnl="nan", result="LOSS", qty_open=0)
d = tempfile.mkdtemp()
tl = os.path.join(d, "tl.csv")
sb.rebuild_trade_log([closed, bad], tl)
with open(tl, newline="") as f:
    ids = [x["id"] for x in csv.DictReader(f)]
check("S6 NaN-pnl row excluded from trade_log", ids == ["PT-T2"], str(ids))
mp = brain.get_monthly_pnl(tl)
check("S6b monthly PnL is finite (floor can trip)", isinstance(mp, (int, float)) and math.isfinite(mp), str(mp))

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)

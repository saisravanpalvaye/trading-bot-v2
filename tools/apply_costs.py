#!/usr/bin/env python3
"""
tools/apply_costs.py — Apply costs.py (exact charges) + annual STCG tax to a trade list.
Usage (repo root):
    python tools/apply_costs.py backtest_tiered_20260422_1546.csv     # backtest format
    python tools/apply_costs.py --paper                               # paper_trades + replay pnl
"""
import argparse, os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import costs  # noqa: E402

RISK = 6000.0


def fy(d):
    d = pd.Timestamp(d)
    return d.year if d.month >= 4 else d.year - 1          # Indian FY (Apr-Mar), labelled by start year


def charges_row(qty, entry, sells):
    """sells: list of (qty, price, day). Returns (stt, other_charges)."""
    buy = costs.leg("buy", qty * entry)
    stt, other, seen = buy["stt"], buy["total"] - buy["stt"], set()
    for q, p, day in sells:
        s = costs.leg("sell", q * p, dp=day not in seen)
        seen.add(day)
        stt += s["stt"]; other += s["total"] - s["stt"]
    return stt, other


def backtest_frame(path):
    b = pd.read_csv(path)
    out = []
    for r in b.itertuples():
        q = int(r.qty)
        if bool(r.partial_taken) and q >= 2:
            h = q // 2
            sells = [(h, r.partial_tgt, "p"), (q - h, r.exit, "x")]
        else:
            sells = [(q, r.exit, "x")]
        stt, oth = charges_row(q, r.entry, sells)
        out.append(dict(date=r.entry_date, exit_date=r.exit_date, pnl=r.pnl, stt=stt, other=oth))
    return pd.DataFrame(out)


def paper_frame():
    pt = pd.read_csv("paper_trades.csv")
    rp = pd.read_csv("reports/replay_exits_2026-11-30.csv")[["id", "rep_pnl", "rep_exit_date", "rep_exit_price"]]
    p = pt[pt.status == "closed"].merge(rp, on="id")
    out = []
    for r in p.itertuples():
        q = int(r.qty)
        if pd.notna(r.partial_exit_price) and q >= 2:
            h = q // 2
            sells = [(h, r.partial_exit_price, "p"), (q - h, r.rep_exit_price, "x")]
        else:
            sells = [(q, r.rep_exit_price, "x")]
        stt, oth = charges_row(q, r.entry, sells)
        out.append(dict(date=r.date, exit_date=r.rep_exit_date, pnl=r.rep_pnl, stt=stt, other=oth))
    return pd.DataFrame(out)


def report(df, name):
    df = df.copy()
    df["cost"] = df.stt + df.other
    df["net"] = df.pnl - df.cost
    pf = lambda x: x[x > 0].sum() / -x[x < 0].sum()
    yt = costs.YearTax()
    df["fy"] = df.exit_date.map(fy)
    for y, g in df.groupby("fy"):
        yt.close_year(y, g.pnl.sum(), g.stt.sum(), g.other.sum())
    tax = sum(v["tax"] for v in yt.years.values())
    gross, cost, net = df.pnl.sum(), df.cost.sum(), df.net.sum()
    print(f"\n{name}: {len(df)} trades")
    print(f"  before costs : PF {pf(df.pnl):.2f}  mean {df.pnl.mean()/RISK:+.3f} R  total Rs {gross:>12,.0f}")
    print(f"  after costs  : PF {pf(df.net):.2f}  mean {df.net.mean()/RISK:+.3f} R  total Rs {net:>12,.0f}   "
          f"(costs Rs {cost:,.0f} = {cost/len(df):,.0f}/trade, {df.cost.mean()/RISK:.3f} R; {cost/gross:.0%} of gross)" if gross > 0 else
          f"  after costs  : PF {pf(df.net):.2f}  mean {df.net.mean()/RISK:+.3f} R  total Rs {net:>12,.0f}   (costs Rs {cost:,.0f} = {df.cost.mean()/RISK:.3f} R/trade)")
    share = f"{tax/net:.0%} of after-cost profit" if net > 0 else "paid in profitable years although the period lost money"
    print(f"  after tax    : total Rs {net - tax:>12,.0f}   (STCG tax Rs {tax:,.0f}; {share})")
    return df, yt


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?")
    ap.add_argument("--paper", action="store_true")
    a = ap.parse_args()
    if a.paper:
        report(paper_frame(), "PAPER (replayed exits)")
    else:
        df = backtest_frame(a.file)
        d, yt = report(df, f"BACKTEST {os.path.basename(a.file)}")
        print("  by FY:"); 
        for y, v in yt.years.items():
            print(f"    FY{y}-{str(y+1)[2:]}: gross {v['gross']:>10,.0f}  charges {v['stt']+v['other_charges']:>9,.0f}  "
                  f"tax {v['tax']:>9,.0f}  after-tax {v['after_tax']:>10,.0f}  carry-fwd {v['carry_forward']:>8,.0f}")
        report(df[df.date >= "2024-01-01"], "BACKTEST 2024 onward")

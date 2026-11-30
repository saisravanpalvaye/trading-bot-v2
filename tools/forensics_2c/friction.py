import pandas as pd, pickle, tempfile, os, sys, io, contextlib, math
sys.path.insert(0,'.'); import scoreboard as sb
c=pickle.load(open(os.path.join(tempfile.gettempdir(),"replay_live_cache.pkl"),"rb")); S=c["stocks"]
orig_valid=sb.is_valid_price_bar
def sim(r, next_open=False, no3pct=False, gap_sl=False):
    df=S.get(r["ticker"]); bars=df[df.index>=pd.Timestamp(r["date"])]
    if not len(bars): return None
    entry=float(bars.iloc[0]["open"]) if next_open else float(r["entry"])
    t={k:"" for k in sb.PAPER_FIELDS}; t.update(dict(date=r["date"],ticker=r["ticker"],entry=entry,
        sl=round(float(r["entry"])-(2/3)*(float(r["target"])-float(r["entry"])),2),target=r["target"],partial_tgt=r["partial_tgt"],
        qty=int(r["qty"]),qty_open=int(r["qty"]),qty_closed=0,hold_days=int(r["hold_days"]),status="open"))
    sb.is_valid_price_bar=(lambda b: all(math.isfinite(float(b[k])) for k in ("high","low","close"))) if no3pct else orig_valid
    for ts,b in bars.iterrows():
        bar={"high":float(b.high),"low":float(b.low),"close":float(b.close),"date":ts.date().isoformat()}
        sl_before=float(t["sl"]); open_=float(b.open)
        with contextlib.redirect_stdout(io.StringIO()):
            ex=sb.process_trade(t,bar,trade_date=ts.date())
        if ex:
            if gap_sl and ex=="SL" and open_<sl_before:   # stop order fills at the open on a gap-down
                t["pnl"]=float(t["pnl"])-int(float(t.get("qty",0)) - int(float(t.get("qty_closed",0) or 0)))*(sl_before-open_)
            sb.is_valid_price_bar=orig_valid
            return float(t["pnl"]), float(t["capital"] or 0) if t.get("capital") not in ("",None) else None
    sb.is_valid_price_bar=orig_valid; return None
def st(x):
    x=pd.Series([v for v in x if v is not None]).dropna(); return f"n={len(x):3d} WR={(x>0).mean():.0%} PF={x[x>0].sum()/-x[x<0].sum():.2f} PnL={x.sum():>9,.0f}"
pt=pd.read_csv("paper_trades.csv"); p=pt[(pt.status=='closed')&(pt.exit_reason!='DEMERGER_EXIT')].to_dict('records')
base=[sim(r) for r in p]; pnl=lambda L:[x[0] if x else None for x in L]
print("paper set, replay (base)           ", st(pnl(base)))
nx=[sim(r,next_open=True) for r in p]; print("+ entry at next open               ", st(pnl(nx)))
n3=[sim(r,no3pct=True) for r in p]; print("+ SL honoured on >3% wick days     ", st(pnl(n3)))
g=[sim(r,gap_sl=True) for r in p]; print("+ SL fills at open on gap-down     ", st(pnl(g)))
allf=[sim(r,next_open=True,no3pct=True,gap_sl=True) for r in p]; print("all three realistic fills          ", st(pnl(allf)))
cap=sum(float(r["capital"]) for r in p)
for c_ in (0.0015,0.0025,0.0035):
    x=[v-float(r["capital"])*c_ if v is not None else None for v,r in zip(pnl(allf),p)]
    print(f"  + round-trip costs {c_*100:.2f}% of capital (PLACEHOLDER, Session 4) ", st(x))
print(f"turnover: {len(p)} trades, avg capital/trade Rs {cap/len(p):,.0f}")

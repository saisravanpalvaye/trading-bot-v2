import pandas as pd, subprocess, json, pickle, tempfile, os, sys, io, contextlib
from datetime import date
sys.path.insert(0,'.'); import scoreboard as sb
c=pickle.load(open(os.path.join(tempfile.gettempdir(),"replay_live_cache.pkl"),"rb")); S=c["stocks"]
def sim(p):
    df=S.get(p["ticker"]); 
    if df is None: return None
    t={k:"" for k in sb.PAPER_FIELDS}; t.update(dict(date=p["trade_date"],ticker=p["ticker"],entry=p["entry"],sl=p["sl"],target=p["target"],partial_tgt=p["partial_tgt"],qty=int(p["qty"]),qty_open=int(p["qty"]),qty_closed=0,hold_days=int(p["hold_days"]),status="open"))
    for ts,b in df[df.index>=pd.Timestamp(p["trade_date"])].iterrows():
        with contextlib.redirect_stdout(io.StringIO()):
            if sb.process_trade(t,{"high":b.high,"low":b.low,"close":b.close,"date":ts.date().isoformat()},trade_date=ts.date()): return float(t["pnl"])
    return None
def st(x):
    x=pd.Series(x).dropna(); return f"n={len(x):4d} WR={(x>0).mean():.0%} PF={x[x>0].sum()/-x[x<0].sum():.2f} avg/trade={x.mean():>6,.0f}"
# live picks with full fields
log=subprocess.run(["git","log","origin/main","--format=%h","--","signals.json"],capture_output=True,text=True).stdout.split()
seen=set(); L=[]
for h in log:
    try: s=json.loads(subprocess.run(["git","show",f"{h}:signals.json"],capture_output=True,text=True).stdout)
    except Exception: continue
    d=s.get("date")
    if d in seen: continue
    seen.add(d)
    for p in s.get("picks") or []:
        if p.get("already_open"): continue
        L.append(dict(trade_date=d,**{k:p.get(k) for k in ["ticker","setup_type","entry","sl","target","partial_tgt","qty","hold_days"]}))
L=pd.DataFrame(L); L=L[(L.trade_date>="2026-04-20")&(L.trade_date<="2026-11-27")]
E_=pd.read_csv("reports/2c/eng_picks.csv"); 
# need levels for engine picks: rerun quality from cache is heavy -> use engine picks file lacks sl; recompute from live set where matched, else skip
print("live picks (not already open):",len(L))
L["pnl"]=[sim(r) for r in L.to_dict("records")]
print("ALL live picks, every one taken:      ",st(L.pnl))
for s_,g in L.groupby("setup_type"): print("   ",f"{s_:20s}",st(g.pnl))
pt=pd.read_csv("paper_trades.csv"); k=lambda d:d.trade_date+"|"+d.ticker
taken=set(pt.date+"|"+pt.ticker)
print("  live picks that became paper trades:",st(L[k(L).isin(taken)].pnl))
print("  live picks NOT taken (gates/floor): ",st(L[~k(L).isin(taken)].pnl))
L.to_csv("reports/2c/live_allpicks_pnl.csv",index=False)

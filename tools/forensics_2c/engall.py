import pandas as pd, sys; sys.argv=['x']
exec(open('tools/forensics_2c/allpicks.py').read().split("# live picks with full fields")[0])
E_=pd.read_csv("reports/2c/eng_picks.csv"); E_=E_[(~E_.already_open)&(E_.trade_date>="2026-04-20")]
E_["pnl"]=[sim(r) for r in E_.to_dict("records")]
print("ALL engine picks, every one taken:", st(E_.pnl))
for s_,g in E_.groupby("setup_type"): print("   ",f"{s_:20s}",st(g.pnl))
e=pd.read_csv("reports/2c/engine_gated_trades.csv"); e=e[e.status=='closed']
print("engine path (gated) trades:        ", st(e.pnl), e.setup_type.value_counts().to_dict())
E_["taken"]=(E_.trade_date+"|"+E_.ticker).isin(set(e.date+"|"+e.ticker))
print("  engine picks taken:   ",st(E_[E_.taken].pnl)); print("  engine picks skipped: ",st(E_[~E_.taken].pnl))
print("score vs pnl (engine all picks):"); print(E_.groupby("conf_score").pnl.agg(['count','mean']).round(0))
L=pd.read_csv("reports/2c/live_allpicks_pnl.csv")
k=lambda d:d.trade_date+"|"+d.ticker; both=set(k(L))&set(k(E_))
print("live-only picks:  ",st(L[~k(L).isin(both)].pnl)); print("engine-only picks:",st(E_[~k(E_).isin(both)].pnl)); print("common picks:     ",st(L[k(L).isin(both)].pnl))
E_.to_csv("reports/2c/eng_allpicks_pnl.csv",index=False)

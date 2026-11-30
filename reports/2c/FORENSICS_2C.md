# Session 2c: why the backtest said PF 1.40 and paper says 0.72

Date: 2026-11-30. Window: signal dates 2026-04-17 → 2026-11-26 (the paper-trading period).
Every PF below is **before costs** unless the row says otherwise. All rows were recomputed from the CSVs in this folder.

## The waterfall

| Step | What changes | PF | Δ | Evidence |
|---|---|---|---|---|
| A | Reference backtest (T10), full 10 years | **1.40** | | `backtest_tiered_20260422_1546.csv`, 3,930 trades |
| B | Same backtest engine, **only the live window** | **1.02** | **−0.38** | rerun of `backtest_tiered_hold.py`, 209 trades |
| C | **Live code** (`analyzer.run_screener`, RSI_DIV on until 23 Nov), clean data, every pick taken | 1.09 | +0.07 | `tools/replay_live_engine.py`, 711 picks |
| D | Picks the live bot **actually generated** (live yfinance data), every pick taken | 0.95 | −0.14 | 170 `signals.json` files from git, 514 picks |
| E | Only the picks that **became paper trades** (capital gate, sector cap, floor) | **0.72** | **−0.23** | 99 trades |
| F | Paper as **recorded** (before replay) | 0.77 | +0.05 | record errors, mostly the 28-Jul restore block |
| G | + realistic fills (next-open entry, SL honoured on >3% wick days, gap-down SL fills) | 0.67 | −0.05 | `tools/forensics_2c/friction.py` |
| H | + costs, **placeholder 0.25% round trip** (real model = Session 4) | 0.58 | −0.09 | sensitivity: 0.15% → 0.62, 0.35% → 0.55 |

## What each gap is

**B, the window: biggest single effect (−0.38).** The old backtest engine itself makes PF 1.02 in this window. This isn't new: 2025 was PF 0.83 and 2024-06→2026-04 was 1.10. The 10-year 1.40 is driven by strong years (2017 1.85, 2020 1.60, 2021 1.57, 2023 2.09). A PF ≤ 0.72 over 106 trades happened in **5%** of rolling windows in the backtest. So the paper result is a bad-tail outcome, but not proof the strategy broke.

**C, code drift: about zero in aggregate, but a different strategy underneath.** The live code and the backtest code score similarly here (1.09 vs 1.02) with different trades:
- Live never detects BREAKOUT_PULLBACK (18% of backtest trades).
- Live OVERSOLD_EXHAUSTION confirms on daily RSI ≤ 52; the backtest uses ≤ 45. So live OE fires ~10× more often than the backtest ever tested.
- The backtest's weekly candles lag one extra week (`iloc[:-1]` after already excluding the current week).
- Live has VIX, bearish-regime, monthly-floor and capital gates. The backtest has none.
- `config.NIFTY50` contains non-Nifty-50 names (ABB, APOLLOTYRE, HAVELLS…), so the "OE only on Nifty 50" gate leaks.

**D, live data and operations (−0.14).** The engine reproduces 78% of live picks with identical setup and entry. The picks only the live bot made score PF 0.79 (171 picks). The picks only clean data made score 1.31 (368 picks), concentrated on the 14 nights the live monthly floor had tripped, plus fetch gaps. Regime label agreed on only 66% of nights.

**E, selection (−0.23): a mechanism, not luck.** With only Rs 3.6L deployable (~3 positions), the gate fills slots by `conf_score`. The score gives RSI_DIVERGENCE **+2**, TREND_PULLBACK +1, OE 0, which is the reverse of realised quality:

| Setup | all live picks PF | share of skipped picks | share of taken picks |
|---|---|---|---|
| OVERSOLD_EXHAUSTION | 1.27 | 48% | 37% |
| TREND_PULLBACK | 0.88 | 37% | 35% |
| RSI_DIVERGENCE | 0.57 | 15% | **29%** |

Picks taken: PF 0.72. Picks skipped: PF 1.01. The score also doesn't rank within a setup: score 5 averages −Rs 496 per pick, score 3 averages +Rs 723.

**G, fills.** Next-open entry is neutral here. Honouring the stop on days the low is more than 3% under the close (the scoreboard ignores those as "bad data") costs about −Rs 7.8K. Together: −0.05 PF.

**H, costs.** At about Rs 94K per trade and 105 trades, every 0.10% of round-trip cost is about Rs 10K. The real STT/stamp/GST/DP/tax model is Session 4.

## How sure is any of this?

Bootstrap by entry night (trades on the same night resampled together):

| Set | PF | 95% CI | P(PF > 1) |
|---|---|---|---|
| Paper replay (106) | 0.71 | 0.40 – 1.31 | 14% |
| Live picks, all (514) | 0.95 | 0.65 – 1.35 | 39% |
| Engine picks, all (711) | 1.09 | 0.79 – 1.50 | 70% |
| Engine OE picks (378) | 1.31 | 0.84 – 2.01 | 88% |

Seven months can't separate most of these. Three conclusions are robust:

1. **The 1.40 does not describe the recent market.** The backtest engine itself says about 1.0–1.1 for 2024–26.
2. **Confidence-score ordering is anti-predictive** in this window, and it decides which trades get capital.
3. **The live bot is not the backtested strategy** (BP missing, OE rule different, Nifty 50 list wrong).

## What NOT to conclude

- **Do not switch to "OE only".** Live OE (daily RSI ≤ 52) was never backtested over 10 years; this is its first look, on 7 months. Acting on it now is exactly the data snooping in the trial log. It becomes a Phase 5 pre-registered hypothesis, tested on the full history with `replay_live_engine.py` and a sealed holdout.
- **Do not re-weight the score from this window.** Same reason.

## Reproduce

```
python tools/replay_exits.py --out reports/replay_exits_2026-11-30.csv
python tools/replay_live_engine.py --start 2026-04-17 --end 2026-11-27 \
    --out reports/2c/engine_gated_trades.csv --rsi-div-until 2026-11-23 --picks-out reports/2c/eng_picks.csv
python tools/forensics_2c/allpicks.py     # live picks from git history, all taken
python tools/forensics_2c/engall.py       # engine picks, all taken
python tools/forensics_2c/friction.py     # fills + cost sensitivity
```
Data: yfinance raw daily bars (split-adjusted, not dividend-adjusted), downloaded 2026-11-30.
3 of 126 watchlist tickers have no Yahoo data (LTIM, GUJGASLTD, PIRAMALENT). The live bot can't fetch them either; none were traded on paper.

## Bugs found here (not fixed: each is its own decision)

| # | Bug | Where |
|---|---|---|
| 1 | BREAKOUT_PULLBACK scored but never detected | `analyzer.py` |
| 2 | OE daily RSI ≤ 52 live vs ≤ 45 in backtest | `analyzer._daily_oversold_confirm` vs backtest |
| 3 | `NIFTY50` list contains non-Nifty-50 stocks | `config.py` |
| 4 | Backtest weekly candles lag one extra week | `backtest_tiered_hold._detect_weekly` |
| 5 | `_open_tickers()` blocks only `open`, not `partial` → re-entry possible while a partial is running | `analyzer.py` |
| 6 | PIRAMALENT still in `WATCHLIST` (DECISIONS says removed) | `config.py` |
| 7 | Backtest crashes at the end (`beats_v6_45` undefined) after saving its CSV | `backtest_tiered_hold.py` |
| 8 | SL check skips days where low is >3% under close; a real stop order would fill | `scoreboard.is_valid_price_bar` |

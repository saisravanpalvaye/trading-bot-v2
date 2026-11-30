# TRIAL_LOG.md — every strategy / filter variant tested so far

Built 2026-11-30 from repo `trading-bot-v2` @ `aef885b`: DECISIONS.md, git history (381 commits),
backtest script docstrings, every backtest CSV (stats recomputed from the CSVs, not copied from
docstrings), paper_trades.csv, and the intraday ORB result.

**Rule from today:** every new test gets a row here *before* it is run. Rows are never deleted.

## Shared conditions of all swing backtests (T01–T13)

These apply to every row unless stated, and every one of them flatters results:

- Data: yfinance `auto_adjust=True`, **today's** constituent list (survivorship bias)
- Entry at **signal-day close** (not tradable; live order fills at next open)
- **No costs, taxes or slippage**
- `END = date.today()` → window changes on every run, so no result is reproducible
- Position / deployment cap not simulated (ticker-first loop)
- All runs on the same 2015/16–2026 data → every row below is in-sample

## Swing trials

PF / WR / n recomputed from the CSV where one exists. "Decided on" = what evidence drove the keep/reject.

| ID | Date | Change tested | Universe | n | WR | PF | Decision | Decided on | Artifact (in `archive/backtests/` unless noted) |
|---|---|---|---|---|---|---|---|---|---|
| T01 | 2026-03-25 | Original 3-setup engine (OE RSI<50, TP, RSI_DIV), hold 6 | 48 | 3,434 | 52.1% | 1.33 | Baseline | Backtest | `backtest_20260325_2349.csv` |
| T02a | ~2026-04-16 | v3: MOMENTUM_BREAKOUT | 48 | | | | Rejected | Backtest | `backtest_v3_*.csv` (combined: n 1,462, WR 51.8%, PF 1.24) |
| T02b | ~2026-04-16 | v3: BREAKOUT_PULLBACK | 48 | | 56% (docstring) | | **Kept → v4** | Backtest | same |
| T02c | ~2026-04-16 | v3: SECTOR_ROTATION | 48 | | | | Rejected | Backtest | same |
| T03 | 2026-04-16 | v4: **7 changes at once** — OE RSI 50→38; drop TELECOM & HOSPITAL (by WR); add BP; partial at 2×ATR; sector hard block; fixed-fractional Rs 6K; hold 6→8 | 45 | 1,440 | 54.6% | 1.45 | Kept | Backtest | `backtest_v4_*.csv` |
| T04 | 2026-04-16 | v5: + relative-strength filter (RS>1 on TP/BP) | 45 | 1,142 | 54.6% | 1.41 | Rejected | Backtest | `backtest_v5_*.csv` |
| T05 | 2026-04-16 | v6: SL/TGT 1.5/2.5 → 2.0/3.0 ATR, sector-proxy fixes, dup block | 45 | 1,472 | 57.8% | 1.48 | Kept | Backtest | `backtest_v6_*.csv` |
| T06 | 2026-04-16 | v6b: target 3.0→2.5 ATR, MIN_RR 1.5→1.2 | 45 | 1,472 | 57.8% | 1.45 | Rejected | Backtest | `backtest_v6b_*.csv` |
| T07 | 2026-04-16 | v6 on Nifty 200 universe | 129 | 4,052 | 55.5% | 1.37 | Kept | Backtest | `backtest_v6n200_*.csv` |
| T08 | 2026-04-16 | n200b: OE Nifty-50 only + max 6 positions + drop 4 tickers (by WR) | **19 ⚠** | **229 ⚠** | 58.5% | 1.48 | Rejected | Backtest | `backtest_v6n200b_*.csv` — only 19 tickers traded: run was likely broken |
| T09 | 2026-04-16 | n200c: OE Nifty-50 only + drop IRFC, RAILTEL, M&MFIN, LICHSGFIN (by WR) | 125 | 3,930 | 55.8% | 1.39 | Kept | Backtest | `backtest_v6n200c_*.csv` |
| T10 | 2026-04-22 | Tiered hold: WATCH 5d, BUY 8d | 125 | 3,930 | 56.4% | 1.40 | **Live** | Backtest | `backtest_tiered_*.csv` |
| T11 | ≤2026-04 | VIX_AVOID 26 vs 22 | ? | ? | ? | ? | Rejected ("worse") | Backtest | none |
| T12 | ≤2026-04 | Seasonal gates | ? | ? | ? | ? | Rejected ("curve fitting") | Backtest | none |
| T13 | 2026-04-09 | Trailing SL (BE at +2%, trail at +4%) | live | ? | ? | ? | Unclear — superseded by partial/BE? | Live | commit 2026-04-09 |
| T14 | mid-2026 | "Corrected" backtest rebuild — **4,493 trades, 55.1% WR, PF 1.36** | ? | 4,493 | 55.1% | 1.36 | Authoritative baseline | Backtest | **⚠ No CSV or script in repo reproduces this** |

## Decisions made on paper (live) data

| ID | Date | Change | Evidence | Decision | Note |
|---|---|---|---|---|---|
| L01 | 2026-11-23 | Disable RSI_DIVERGENCE | 29 paper trades, 34% WR, −Rs 47K | Disabled | Chosen after seeing losses → "PF without RSI_DIV" (1.04 today) is in-sample |
| L02 | 2026-11-23 | ML filter, Logistic Regression, shadow mode | Trained on `trade_log.csv` | Shadow, not evaluated | ⚠ trade_log.csv has 23 duplicate IDs with conflicting PnL — training labels are corrupted |
| L03 | flagged | Score-6 tier underperformance | paper | Not acted on | Must not be acted on without a pre-registered test |

## Intraday trials

| ID | Date | Change | n | WR | PF | Decision | Artifact (in `archive/backtests/` unless noted) |
|---|---|---|---|---|---|---|---|
| I01 | 2026-11-27 | ORB, 30 Nifty-100 stocks, 2y Upstox 1-min, with costs + slippage | 357 | 27.5% | 0.46 | **Rejected** (≈0 edge before costs) | `claude/intraday-orb-backtest-result.md` |
| I02 | pending | ORB `--stop low` variant | | | | Not run — do not run (same family) | |
| I03 | 2026-10 | Panic-day gap fill | | | | Invalidated (bad Yahoo opens); idea dropped | |

## Trial count for deflated Sharpe / PBO

- **Documented swing configurations:** T01–T14 = **16** (T02 counts 3).
- Undocumented choices sit inside T03 (7 changes chosen together; TELECOM/HOSPITAL dropped by WR) and inside every parameter in DECISIONS.md ("tested at 26", etc.).
- **Agreed floor: N = 16. Sensitivity: N = 30 and N = 50.** Any future Sharpe is deflated at all three, and must pass at N = 30.
- Intraday is a separate family (N = 2 so far).

## Discrepancies found while building this log (inputs to Session 2, not fixed here)

1. **Authoritative baseline (T14: 4,493 trades, PF 1.36) cannot be found in the repo.** The newest in-repo reference is T10 (3,930 trades, PF 1.40).
2. **The live bot is not the backtested bot.** Setup mix:

   | Setup | Backtest T10 share | Paper share | Backtest PF | Paper PF |
   |---|---|---|---|---|
   | TREND_PULLBACK | 61% | 34% | 1.43 | 0.83 |
   | RSI_DIVERGENCE | 20% | 26% | 1.30 | 0.38 |
   | BREAKOUT_PULLBACK | 18% | **0%** | 1.39 | — |
   | OVERSOLD_EXHAUSTION | **0.7%** (29 in 10 y) | **39%** (39 in 7 mo) | 3.75 | 1.32 |

   - `analyzer.py` scores and labels BREAKOUT_PULLBACK but never detects it.
   - `config.NIFTY50` contains non-Nifty-50 stocks (e.g. ABB, APOLLOTYRE, HAVELLS), so the OE "Nifty 50 only" gate is leaking.
3. T08 traded only 19 of ~125 tickers → broken run, so its rejection proves nothing.
4. v4 docstring quotes the old system at "1.96x PF"; the T01 CSV gives 1.33.
5. `DECISIONS.md` in the repo was last committed 2026-04-22; the mid-2026 rewrite is not on GitHub.
6. Paper record: `trade_log.csv` has 23 duplicate IDs; 7 closed DAY_CAP trades in `paper_trades.csv` have no exit price/PnL; paper entry = signal-day close.

## Session 1 pass/fail

| Test | Result |
|---|---|
| Every backtest script and CSV in the repo maps to a row | PASS (10 scripts, 10 CSVs → T01–T10) |
| Every exclusion / filter in DECISIONS.md maps to a row | PASS (universe exclusions → T03/T09; VIX → T11; seasonal → T12; RS → T04; OE gate → T08/T09; tiered → T10) |
| Trial count written before any Sharpe is deflated | PASS (N = 16 floor; 30 / 50 sensitivity) |
| Authoritative baseline reproducible from the repo | **FAIL** (T14 missing) |

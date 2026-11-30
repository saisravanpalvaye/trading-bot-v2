> **Updated in Session 4:** H_good is now +0.054 R (backtest after exact costs from `costs.py`), and costs are exact per trade. Status: CONTINUE, LLR 1.25. See `reports/4/COSTS_TAX.md`.

# Session 3: power analysis and the sequential test that replaces the 50–60 trade gate

Date: 2026-11-30. Inputs: `backtest_tiered_20260422_1546.csv` (T10, 3,930 trades), `paper_trades.csv`, `reports/replay_exits_2026-11-30.csv`.
Unit: **R** = trade PnL ÷ Rs 6,000 (the fixed risk per trade).

## 1. The numbers that drive everything

| | trades | mean R | sd R | Sharpe/trade | design effect |
|---|---|---|---|---|---|
| Backtest, 10 y | 3,930 | +0.108 | 0.747 | 0.145 | 3.1 |
| Backtest, 2024 onward | 896 | +0.050 | 0.769 | 0.065 | 3.2 |
| Paper (replayed) | 106 | −0.098 | 0.681 | −0.144 | 3.2 |

- **Design effect ~3:** trades opened in the same week move together, so *n* trades carry the information of about *n*/3 independent ones.
- **Placeholder cost** 0.25% of ~Rs 1L per trade = **0.042 R** (the real model is Session 4). That is 40% of the backtest's claimed edge.

## 2. Power: how many trades to show the edge is not zero?

One-sided 5% test, 80% power, design effect 3.1, live pace ≈ 14.5 trades/month.

| If the true edge is… | trades needed | months at live pace |
|---|---|---|
| Backtest 10 y, before costs (+0.108 R) | ~920 | ~63 |
| Backtest 10 y, after costs (+0.066 R) | ~2,430 | ~167 |
| Backtest 2024+, before costs (+0.050 R) | ~4,280 | ~295 |
| Backtest 2024+, after costs (+0.008 R) | ~154,000 | never |

Power of the old gate, **even if the 10-year backtest were exactly true** (before costs):

| closed trades | 30 | 55 | 106 | 200 |
|---|---|---|---|---|
| chance the gate detects the edge | 12% | 15% | 21% | 32% |

**Conclusion: live or paper trading can never prove this system has an edge.** The edge per trade is too small relative to its noise, and trades come too slowly. Proof has to come from history: a long, clean, costed backtest with a sealed holdout (Phases 1 and 5). Live trading can only (a) check the implementation and (b) catch a system that is clearly broken.

## 3. The replacement: an SPRT kill switch

`tools/sprt.py`, a Wald sequential test on after-cost R per trade, in exit order.

| Setting | Value | Meaning |
|---|---|---|
| H_good | mean R = **+0.066** | backtest 10 y after placeholder costs. **Must be replaced by the Phase 5 honest number** |
| H_bad | mean R = **−0.10** | a clearly losing system (~Rs 600 lost per trade) |
| α (false KILL of a good system) | 0.10 | |
| β (false PASS of a bad system) | 0.05 | the expensive error with real money, so it's set tighter |
| Boundaries | KILL at LLR ≥ 2.25, PASS at LLR ≤ −2.89 | |
| Dependence correction | each trade's LLR ÷ **2.4** | calibrated, see below |
| Max | 600 trades → INCONCLUSIVE | |

### Calibration (tests/test_sprt.py, 9/9 PASS)

Simulated histories by resampling whole weeks of the 10-year backtest (keeps the real within-week correlation), capped at 4 trades/week (live pace), shifted to the true edge:

| True system | KILL | PASS | trades to decide |
|---|---|---|---|
| Good (+0.066) | **8.9%** (target ≤ 10%) | 79% | PASS: median ~263 (~18 months); 12% undecided at 600 |
| Bad (−0.10) | 100% | **0.0%** (target ≤ 5%) | KILL: median ~144 (~10 months), 90% within ~320 |
| Same, **no** correction (deff = 1) | good system killed **29%** of the time | | the correction is required |

The divisor 2.4 is the smallest that meets both targets (2.2 → 10.9% false kills; 2.6 → slower). If the trading pace changes (more than about 4 trades/week), rerun the calibration.

## 4. Where the bot stands today

Run over all 106 closed paper trades in exit order:

| H_good | Costs | LLR (KILL at 2.25) | State |
|---|---|---|---|
| +0.066 | 0.25% | **1.30** | CONTINUE (58% of the way to KILL) |
| +0.066 | 0 | 0.79 | CONTINUE |
| +0.008 | 0.25% | 0.60 | CONTINUE |

Seven months of PF 0.72–0.77 is bad, but not yet decisive against a system that is truly good. This agrees with Session 2c (95% CI 0.40–1.31) and with the backtest, where 5% of 106-trade windows were this bad.

## 5. Proposed new decision rules (replace "50–60 closed trades, WR within 5%")

1. **Edge evidence comes from history, never from paper.** Going live requires a Phase 5 result: honest engine, real costs and tax, sealed holdout, beats the benchmark ETF.
2. **The paper or real-money month checks implementation only.** Pass means: `replay_live_engine.py` reproduces ≥ 90% of nightly picks, and `replay_exits.py` matches ≥ 95% of exits.
3. **The SPRT kill switch runs from the first trade, paper or real.** On KILL: stop trading, no parameter tweaks, back to research. PASS is *not* required to keep trading (it takes ~18 months).
4. **H_good is set from the Phase 5 honest backtest after costs.** If that edge is below about +0.03 R, the kill switch can't tell good from bad in a reasonable time, and the system should not trade real money.
5. The old win-rate gate is retired. Win rate isn't the target: return after costs and tax is.

## Reproduce

```
python tools/sprt.py                      # current status on paper_trades.csv
python tools/sprt.py --mu-good 0.066 --mu-bad -0.10 --cost-pct 0.25
python tests/test_sprt.py                 # 9 pass/fail checks incl. calibration (~10 s)
```

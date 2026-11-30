# Session 4: exact Indian cost and tax model

Date: 2026-11-30. Module: `costs.py` (single source of truth). Tests: `tests/test_costs.py` **14/14 PASS**.
Applied by: `tools/apply_costs.py`, and `tools/sprt.py` (now uses exact charges by default).

## 1. Rates used (verified 2026-11-30)

| Item | Delivery (swing) | Intraday | Source |
|---|---|---|---|
| STT | 0.1% buy + 0.1% sell | 0.025% sell | NSE circular FATAX73524. Budget 2026 raised only F&O STT; cash equity unchanged |
| Stamp duty | 0.015% buy | 0.003% buy | Upstox charges page |
| NSE transaction | 0.00307% each side (Rs 306.99/cr + IPFT Rs 0.01/cr) | same | NSE circular FA73061, w.e.f. 1-Mar-2026 |
| SEBI fee | Rs 10/cr each side | same | Upstox charges page |
| Brokerage | Rs 20 per order | min(Rs 20, 0.05%) | Upstox charges / help centre |
| DP | Rs 20 per scrip per day, sells only | none | Upstox help centre |
| GST | 18% on brokerage + exchange + SEBI + DP | same | Upstox help centre |
| STCG (listed, STT paid, ≤ 12 m) | 20% + 4% cess = **20.8%** | n/a | Income-tax Act 2025 s.196 (ex-111A); cess 4% on tax + surcharge |
| LTCG (> 12 m, for the ETF benchmark) | 12.5% above Rs 1.25 L/yr + cess | n/a | s.198 (ex-112A) |
| Intraday | n/a | speculative business income at your slab rate; losses offset only speculative gains | |

Not modelled: surcharge (only above Rs 50 L income; capped at 15% on equity gains), the 8-year carry-forward limit, and slippage.
Two points need a CA: (1) whether your frequent swing trading is capital gains or business income (`costs.business_tax` covers the second); (2) deducting brokerage, stamp, GST and DP from capital gains as transfer expenses (STT is never deductible).

**Ground truth comes later:** the first real-money trade's Upstox contract note must match `costs.trade_cost` to within Rs 1.

## 2. Break-even: what every trade must earn just to pay costs

| Swing position | Round trip | In R (Rs 6,000 risk) |
|---|---|---|
| Rs 25,000 | Rs 126 = 0.51% | 0.021 R |
| Rs 50,000 | Rs 182 = 0.36% | 0.030 R |
| **Rs 94,000 (paper average)** | **Rs 280 = 0.30%** | **0.047 R** |
| Rs 94,000 with a partial exit | Rs 327 = 0.35% | 0.055 R |
| Rs 1,50,000 | Rs 405 = 0.27% | 0.067 R |

**STT is 67% of the swing cost.** Brokerage is 14%, so changing broker barely matters.

| Intraday position | Round trip |
|---|---|
| Rs 50,000 | 0.13% |
| Rs 2,00,000 | 0.059% (matches the 0.06% the ORB backtest assumed, so that result stands) |

After costs, profitable years lose **20.8%** to STCG tax. Losses only carry forward; they're never refunded.

## 3. What this does to the numbers

| | before costs | after exact costs | after tax |
|---|---|---|---|
| Backtest T10, 10 y (3,930 trades) | PF 1.40, +0.108 R, Rs 25.5 L | **PF 1.18, +0.054 R**, Rs 12.7 L | **Rs 8.3 L** |
| Backtest, 2024 onward (896) | PF 1.16, +0.050 R | **PF 0.98, −0.006 R** | **−Rs 0.70 L** (Rs 35 K tax still paid in FY24-25) |
| Paper, replayed exits (106) | PF 0.71, −0.098 R | **PF 0.60, −0.146 R**, −Rs 0.93 L | −Rs 0.93 L |

- **Costs consume 50% of the backtest's 10-year gross profit**, and tax takes another 35% of what's left. About **33%** of the gross reaches you.
- 10-year after-tax is Rs 8.3 L, about **Rs 6.6 K/month**, and that's from a backtest that still has close-price fills, survivorship bias and unlimited concurrent positions. The Rs 20 K/month target isn't reachable with this system at this capital.
- Since 2024 the backtest itself loses money after costs.

## 4. Knock-on changes

- `tools/sprt.py`: H_good = **+0.054 R** (backtest after exact costs), with costs computed per trade from `costs.py`. Recalibrated: false KILL 8.8%, false PASS 0.0%, bad system killed in a median of ~161 trades. **Status today: CONTINUE (LLR 1.25 of 2.25).**
- Power (Session 3) at the after-cost edge: Sharpe/trade 0.072 → about **3,700 trades** to prove it. Again: history only, never paper.
- Go-live rule 4 (edge ≥ +0.03 R after costs): the 10-year backtest passes (+0.054) but 2024 onward fails (−0.006). Phase 5 decides which applies.
- Phase 4 (ETF benchmark): an ETF held over 12 months pays LTCG 12.5% only when sold, above Rs 1.25 L/yr, with almost no turnover cost. The swing bot pays about 0.30% per trade plus 20.8% every profitable year. That gap is the bar.

## Reproduce

```
python tests/test_costs.py
python tools/apply_costs.py backtest_tiered_20260422_1546.csv
python tools/apply_costs.py --paper
python tools/sprt.py
```

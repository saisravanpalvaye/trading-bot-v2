# Session 5: the null to beat. Verdict: **the ETF wins**

Date: 2026-11-30. Tool: `python tools/benchmark.py`. Same `costs.py` charges and tax for both sides.

## 1. Ten years, Rs 6 L, after costs and tax

| | return/yr after costs + tax | Rs 6 L becomes | per month |
|---|---|---|---|
| **Nifty200 Momentum 30 ETF**, buy & hold (TRI 20.16% − 0.30% ER, LTCG at sale) | **18.5% (compounded)** | Rs 32.9 L | ~Rs 22.4 K |
| Nifty 200 ETF, buy & hold (TRI 15.74%) | 14.6% (compounded) | Rs 23.4 L | ~Rs 14.5 K |
| **Swing bot backtest T10**, per rupee actually deployed (best case: always fully invested) | **6.2% (simple)** | about Rs 9.7 L | ~Rs 3.1 K |
| same, before costs | 19.1% | | |

Source for the index CAGRs: NSE Indices, *Momentum strategy whitepaper 2026* (TRI, 10 years to 27-Feb-2026).

- Even **before costs**, the bot only matches the ETF. After costs it earns half; after tax, a third.
- The backtest's "Rs 8.3 L after tax" needed a median **Rs 12.5 L** (peak Rs 44 L) in open positions. With Rs 6 L and the 60% deployment cap, it would earn less, not more.
- Tax structure favours the ETF: it pays 12.5% LTCG **once, at sale**, above Rs 1.25 L/yr, and the fund's internal rebalancing isn't taxed to you. The bot pays 20.8% STCG **every profitable year**, plus ~0.30% per round trip.

## 2. The benchmark is not a free lunch

| ETF (MOMENTUM.NS) | return | max drawdown |
|---|---|---|
| Jan 2024 → Nov 2026 | +11.7% | −30.8% |
| 2025 | −5.5% | −21.4% |
| Paper window, 17-Apr → 26-Nov-2026 | −2.7% | −13.6% |
| Index, 2008 crisis (NSE) | | **−67.7%** |
| Index, 1 year to 30-Oct-2026 (NSE factsheet, TRI) | −8.48% | |

Momentum is in a weak patch right now, and its worst drawdown is deeper than the Nifty 200's (−63.7%). Over the paper window, the bot lost about 15.5% of Rs 6 L after costs (−Rs 93 K); the ETF lost 2.7%.

## 3. The bar for any strategy of yours (Phase 5)

Over the same period, after `costs.py` charges and tax, on the capital it actually needs:

1. Return per year **> buy-and-hold Nifty200 Momentum 30 ETF** (historically ~18.5%/yr after tax)
2. Sharpe after costs + tax > the ETF's, with a deflated-Sharpe / SPA test against the ETF return series
3. Max drawdown no worse than the ETF's over the same window
4. If a strategy can't clear (1), **the honest answer is the ETF**, plus contributions from salary (the capital path already noted in the overview)

## Caveats

- Only ~4 years of ETF prices exist, so the 10-year figure uses NSE's TRI minus the expense ratio. Real tracking difference may add another 0.2–0.5%/yr.
- The bot figure is generous: still close-price fills, survivorship-biased universe, no live gates. Its true number is lower.
- The 10-year window includes very strong momentum years (2017, 2020–21, 2023). Phase 5 must compare over identical dates.

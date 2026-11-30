# archive/ — superseded code kept as evidence

Nothing in the live pipeline imports anything in this folder. Do not run these files.
They are kept only so that the rows in `TRIAL_LOG.md` (T01–T09) can be checked.

| File | Trial |
|---|---|
| `backtests/backtest.py` + `backtest_20260325_2349.csv` | T01 original engine |
| `backtests/backtest_v3.py` + CSV | T02 three new setups |
| `backtests/backtest_v4.py` + CSV | T03 v4 (7 changes) |
| `backtests/backtest_v5.py` + CSV | T04 RS filter (rejected) |
| `backtests/backtest_v6.py` + CSV | T05 v6 |
| `backtests/backtest_v6b.py` + CSV | T06 closer target (rejected) |
| `backtests/backtest_v6_n200.py` + CSV | T07 Nifty 200 universe |
| `backtests/backtest_v6_n200b.py` + CSV | T08 n200b (broken run) |
| `backtests/backtest_v6_n200c.py` + CSV | T09 n200c |

The current reference backtest is `backtest_tiered_hold.py` in the repo root (T10).

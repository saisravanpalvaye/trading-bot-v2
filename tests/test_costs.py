#!/usr/bin/env python3
"""Pass/fail tests for costs.py. Run from repo root: python tests/test_costs.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import costs  # noqa: E402

results = []


def check(name, cond, detail=""):
    results.append(bool(cond))
    print(f"{'PASS' if cond else 'FAIL'}  {name}  {detail}")


# C1 published worked example (Zerodha STT article): intraday 500 @100 buy, 500 @105 sell -> STT Rs 13
#    (their example uses the average price; on sell value 52,500 x 0.025% = 13.1 -> 13)
s = costs.leg("sell", 500 * 105, "intraday")
check("C1 intraday STT on sell side rounds to Rs 13", s["stt"] == 13, f"stt={s['stt']}")
check("C1b intraday buy has no STT", costs.leg("buy", 50_000, "intraday")["stt"] == 0)

# C2 delivery Rs 1,00,000 buy: STT 100, stamp 15, exchange 3.07, SEBI 0.10, brokerage 20, no DP
b = costs.leg("buy", 100_000, "delivery")
exp_gst = 0.18 * (20 + 3.07 + 0.10)
ok = (b["stt"] == 100 and abs(b["stamp"] - 15) < 1e-9 and abs(b["exchange"] - 3.07) < 1e-9
      and abs(b["sebi"] - 0.10) < 1e-9 and b["dp"] == 0 and abs(b["gst"] - exp_gst) < 1e-9)
check("C2 delivery buy Rs 1L components", ok, f"total={b['total']:.2f}")

# C3 delivery sell Rs 1L: STT 100, no stamp, DP 20, GST includes DP
sl = costs.leg("sell", 100_000, "delivery")
ok = sl["stt"] == 100 and sl["stamp"] == 0 and sl["dp"] == 20 and abs(sl["gst"] - 0.18 * (20 + 3.07 + 0.10 + 20)) < 1e-9
check("C3 delivery sell Rs 1L: DP charged, GST on DP", ok, f"total={sl['total']:.2f}")

# C4 round trip Rs 1L delivery = C2 + C3 (~Rs 297, ~0.30%)
rt = costs.trade_cost(100_000, [100_000])
check("C4 round trip Rs 1L delivery ~0.30%", abs(rt - (b["total"] + sl["total"])) < 1e-9 and 0.0028 < rt / 1e5 < 0.0032,
      f"Rs {rt:.2f} = {rt / 1e3:.3f}%")

# C5 partial exit: two sells on different days -> 2 DP + 2 brokerage; same day -> 1 DP
two_days = costs.trade_cost(100_000, [50_000, 50_000], sell_days=["d1", "d2"])
same_day = costs.trade_cost(100_000, [50_000, 50_000], sell_days=["d1", "d1"])
check("C5 DP once per scrip per day", abs((two_days - same_day) - 20 * 1.18) < 1e-6, f"diff={two_days - same_day:.2f}")

# C6 intraday brokerage = min(20, 0.05%)
check("C6 intraday brokerage capped", costs.leg("buy", 10_000, "intraday")["brokerage"] == 5.0
      and costs.leg("buy", 1_000_000, "intraday")["brokerage"] == 20.0)

# C7 taxes
check("C7a STCG 20% + 4% cess", abs(costs.stcg_tax(100_000) - 20_800) < 1e-9)
check("C7b no STCG tax on a net loss", costs.stcg_tax(-5_000) == 0)
check("C7c LTCG 12.5% above 1.25L + cess", abs(costs.ltcg_tax(225_000) - 13_000) < 1e-9)
check("C7d business income at slab", abs(costs.business_tax(100_000, 0.30) - 31_200) < 1e-9)

# C8 carry-forward of losses across years, STT not deductible
y = costs.YearTax()
r1 = y.close_year(2025, gross_pnl=-50_000, stt_paid=10_000, other_charges=5_000)
r2 = y.close_year(2026, gross_pnl=100_000, stt_paid=10_000, other_charges=5_000)
ok = (r1["tax"] == 0 and r1["carry_forward"] == 55_000
      and abs(r2["tax"] - costs.stcg_tax(100_000 - 5_000 - 55_000)) < 1e-9 and r2["carry_forward"] == 0)
check("C8 loss carried forward and set off; STT not deductible", ok, f"tax2026={r2['tax']:.0f}")
y2 = costs.YearTax()
y2.close_year(2025, -10_000, 0, 0)
y2.close_year(2026, 0, 0, 0)
check("C8b a zero year keeps the carry-forward", y2.carry_forward == 10_000)

# C9 bad input refused
try:
    costs.leg("hold", 1000)
    check("C9 bad side raises", False)
except ValueError:
    check("C9 bad side raises", True)

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)

"""
costs.py — Indian equity cash-market cost + tax model (NSE, Upstox). Single source of truth.

Every rate below has a source and an "as of" date. Re-verify before relying on it;
the real check is reconciliation against Upstox contract notes (first real-money trade).

Rates as of 2026-11-30:
| Item                  | Delivery (CNC)                   | Intraday (MIS)                    | Source |
|-----------------------|----------------------------------|-----------------------------------|--------|
| STT                   | 0.1% buy + 0.1% sell             | 0.025% sell                       | NSE circular FATAX73524 (rates w.e.f. 1-Apr-2026, unchanged for cash equity) |
| Stamp duty            | 0.015% buy                       | 0.003% buy                        | Upstox charges page |
| NSE transaction       | Rs 306.99/cr + IPFT Rs 0.01/cr = 0.00307% each side      | same  | NSE circular FA73061 (w.e.f. 1-Mar-2026) |
| SEBI turnover fee     | Rs 10/cr each side               | same                              | Upstox charges page |
| Brokerage (Upstox)    | Rs 20 per executed order         | min(Rs 20, 0.05%) per order       | Upstox charges page / help centre |
| DP (CDSL + Upstox)    | Rs 20 per scrip per day, sell only | none                            | Upstox help centre art. 257195 |
| GST                   | 18% on brokerage + exchange + SEBI + DP (+IPFT) | same               | Upstox help centre |
Tax (Income-tax Act 2025, tax year 2026-27; previously Act of 1961):
| STCG listed equity, STT paid, held <= 12m | 20% (s.196, ex-111A) | no 87A rebate on it |
| LTCG listed equity / equity ETF, > 12m    | 12.5% above Rs 1.25 lakh/yr (s.198, ex-112A) |
| Intraday equity                           | speculative business income, slab rate; losses only vs speculative gains |
| Health & Education Cess                   | 4% on tax + surcharge |
Surcharge (income > Rs 50 lakh; capped at 15% on equity capital gains) is NOT modelled.
Whether frequent swing trading is capital gains or business income is a CA decision:
both treatments are available below.
"""
from dataclasses import dataclass, field

AS_OF = "2026-11-30"

STT = {"delivery": {"buy": 0.001, "sell": 0.001}, "intraday": {"buy": 0.0, "sell": 0.00025}}
STAMP = {"delivery": 0.00015, "intraday": 0.00003}          # buy side only
EXCH = 0.0000307                                            # NSE txn 306.99/cr + IPFT 0.01/cr, each side
SEBI = 0.000001                                             # Rs 10 per crore, each side
BROKERAGE_FLAT = 20.0
INTRADAY_BROKERAGE_PCT = 0.0005
DP_PER_SCRIP_DAY = 20.0
GST = 0.18
STCG_RATE = 0.20
LTCG_RATE = 0.125
LTCG_EXEMPT = 125_000.0
CESS = 0.04


def leg(side, value, product="delivery", dp=True):
    """Charges for ONE executed order. side 'buy'|'sell', value = qty*price (Rs).
    dp: charge DP on this sell (False if another sell of the same scrip already happened that day)."""
    if side not in ("buy", "sell") or product not in ("delivery", "intraday"):
        raise ValueError("side buy|sell, product delivery|intraday")
    if value < 0:
        raise ValueError("value must be >= 0")
    brokerage = BROKERAGE_FLAT if product == "delivery" else min(BROKERAGE_FLAT, INTRADAY_BROKERAGE_PCT * value)
    stt = round(STT[product][side] * value)                 # contract notes round STT to the rupee
    stamp = STAMP[product] * value if side == "buy" else 0.0
    exch = EXCH * value
    sebi = SEBI * value
    dpc = DP_PER_SCRIP_DAY if (side == "sell" and product == "delivery" and dp) else 0.0
    gst = GST * (brokerage + exch + sebi + dpc)
    total = brokerage + stt + stamp + exch + sebi + dpc + gst
    return {"brokerage": brokerage, "stt": stt, "stamp": stamp, "exchange": exch, "sebi": sebi,
            "dp": dpc, "gst": gst, "total": total}


def trade_cost(buy_value, sell_values, product="delivery", sell_days=None):
    """Total charges for one position: one buy order, one or more sell orders.
    sell_days: list of dates (same length as sell_values) -> DP once per scrip per day."""
    total = leg("buy", buy_value, product)["total"]
    seen = set()
    for i, v in enumerate(sell_values):
        day = sell_days[i] if sell_days else i
        total += leg("sell", v, product, dp=day not in seen)["total"]
        seen.add(day)
    return total


def stcg_tax(net_stcg):
    """Tax on one year's NET short-term capital gain (after set-off of short-term losses)."""
    return max(0.0, net_stcg) * STCG_RATE * (1 + CESS)


def ltcg_tax(net_ltcg):
    return max(0.0, net_ltcg - LTCG_EXEMPT) * LTCG_RATE * (1 + CESS)


def business_tax(net_profit, slab_rate):
    """Business-income treatment: profit after ALL charges (incl. STT) at the marginal slab rate."""
    return max(0.0, net_profit) * slab_rate * (1 + CESS)


@dataclass
class YearTax:
    """Annual after-tax result for a stream of closed trades (capital-gains treatment).
    STT/charges are NOT deductible from capital gains; brokerage/stamp/exchange/GST are part of
    cost of acquisition / transfer expenses and ARE deducted. Net losses carry forward (8 years)."""
    carry_forward: float = 0.0
    years: dict = field(default_factory=dict)

    def close_year(self, year, gross_pnl, stt_paid, other_charges):
        taxable = gross_pnl - other_charges                  # STT not deductible
        if taxable <= 0:                                     # loss year: add to carry-forward
            self.carry_forward += -taxable
            tax = 0.0
        else:                                                # gain year: use up carried losses first
            used = min(self.carry_forward, taxable)
            self.carry_forward -= used
            tax = stcg_tax(taxable - used)
        after = gross_pnl - stt_paid - other_charges - tax
        self.years[year] = {"gross": gross_pnl, "stt": stt_paid, "other_charges": other_charges,
                            "tax": tax, "after_tax": after, "carry_forward": self.carry_forward}
        return self.years[year]

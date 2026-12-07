"""Hedged / non-directional net-debit NIFTY structures: build from the live chain, price, size, and choose.

Candidates (every sold leg covered, bought legs on both sides, net debit):
  hedged_call / hedged_put   directional buy at the money + a protective opposite buy 200 points out
  straddle                   buy the ATM call and put
  strangle_100 / _200        buy the call and put 100 / 200 points out of the money (cheaper)
  rev_iron_fly               buy the ATM call and put, sell both 200 points out (cheaper again, capped profit)
  rev_iron_condor            buy 100 out, sell 300 out on both sides
Pricing: Black-Scholes on each leg's own IV (from the chain) in trading time (backend/epm.py). Scenarios at the end of the session:
NIFTY makes the expected move (in the bias direction, or the better side for non-directional), NIFTY goes nowhere ("flat").
Stop: directional structures exit at their value when NIFTY moves HALF the expected move against the bias; non-directional structures
(whose adverse case is no movement) exit once they have lost half of what a flat session would cost them.
Expectancy: the structure's value at the close over the 1,000 simulated paths of the session map (whose volatility is already scaled to
what NIFTY actually delivered against implied (REALIZED_TO_IMPLIED, measured in quant/results/ivrank.json: NIFTY moved about 0.57 of the priced move,
i.e. a realized sigma of about 0.71 of implied), minus slippage and charges. Break-evens are at expiry.
Expiry day (the chain expires today): after 12:30 no non-directional structure that bets on an option 150+ points from the ATM strike
(on 113 expiry days since Oct 2024 such options bought after 12:30 expired worthless 98.9% of the time; quant/results/zero_dte.json).
Sizing: lots of 65; net debit within capital; loss at the stop within the per-trade streak budget; at most 2 lots. When no structure fits,
0 lots and the exact capital one lot of the best structure needs. Nothing here places an order.
"""
from __future__ import annotations

import math
from datetime import datetime

import epm as EPM

LOT = 65
REALIZED_TO_IMPLIED = 0.71
EXPIRY_FAR_OTM_PTS = 150               # expiry day: no bet on a bought option this far from the ATM strike after EXPIRY_FAR_OTM_AFTER
EXPIRY_FAR_OTM_AFTER = "12:30"
EXPIRY_WORTHLESS_NOTE = "on 98.9% of 8,459 tries over 113 expiry days since Oct 2024"
COST_PER_LEG = 25.0                    # brokerage, taxes and slippage per leg per lot, in rupees (round trip about 2 x this)


def _q(row: dict | None, kind: str, side: str) -> tuple[float | None, float | None]:
    o = (row or {}).get("ce" if kind == "CE" else "pe") or {}
    px = o.get("ask") if side == "B" else o.get("bid")
    px = px or o.get("ltp")
    return (float(px) if px else None, float(o.get("iv") or 0) / 100 or None)


def candidates(chain: dict, S: float, bias: int) -> list[dict]:
    rows = {float(r.get("k")): r for r in (chain or {}).get("rows") or [] if r.get("k") is not None}
    K = float((chain or {}).get("atm") or round(S / 50) * 50)
    spec = []
    if bias > 0:
        spec.append(("hedged_call", "directional", [("B", "CE", K), ("B", "PE", K - 200)]))
    if bias < 0:
        spec.append(("hedged_put", "directional", [("B", "PE", K), ("B", "CE", K + 200)]))
    spec += [("straddle", "non-directional", [("B", "CE", K), ("B", "PE", K)]),
             ("strangle_100", "non-directional", [("B", "CE", K + 100), ("B", "PE", K - 100)]),
             ("strangle_200", "non-directional", [("B", "CE", K + 200), ("B", "PE", K - 200)]),
             ("rev_iron_fly", "non-directional", [("B", "CE", K), ("B", "PE", K), ("S", "CE", K + 200), ("S", "PE", K - 200)]),
             ("rev_iron_condor", "non-directional", [("B", "CE", K + 100), ("B", "PE", K - 100), ("S", "CE", K + 300), ("S", "PE", K - 300)])]
    out = []
    for name, family, legs in spec:
        L = []
        for side, kind, k in legs:
            px, iv = _q(rows.get(k), kind, side)
            if not px or not iv:
                break
            L.append({"side": side, "kind": kind, "strike": k, "px": round(px, 2), "iv": iv})
        else:
            out.append({"name": name, "family": family, "legs": L, "bias": bias if family == "directional" else 0})
    return out


def value(legs: list, S: float, minutes_to_expiry: float) -> float:
    T = EPM.years(max(minutes_to_expiry, 1))
    return sum((1 if l["side"] == "B" else -1) * EPM.bs(S, l["strike"], T, l["iv"], l["kind"]) for l in legs)


def payoff_expiry(legs: list, S: float) -> float:
    return sum((1 if l["side"] == "B" else -1) * max(0.0, (S - l["strike"]) if l["kind"] == "CE" else (l["strike"] - S)) for l in legs)


def evaluate(c: dict, S: float, sigma: float, mins_left: float, mins_to_expiry: float, quantiles: list[float]) -> dict:
    debit = sum((1 if l["side"] == "B" else -1) * l["px"] for l in c["legs"])
    after = max(1.0, mins_to_expiry - mins_left)
    v_up, v_dn, v_flat = value(c["legs"], S + sigma, after), value(c["legs"], S - sigma, after), value(c["legs"], S, after)
    model_now = value(c["legs"], S, mins_to_expiry)
    adj = debit - model_now                                              # market vs model gap, carried into every scenario
    v_up, v_dn, v_flat = v_up + adj, v_dn + adj, v_flat + adj
    if c["bias"]:
        tgt = v_up if c["bias"] > 0 else v_dn
        stop = value(c["legs"], S - c["bias"] * 0.5 * sigma, max(1.0, mins_to_expiry - mins_left / 2)) + adj
    else:
        tgt = max(v_up, v_dn)
        stop = debit - 0.5 * max(0.0, debit - v_flat)
    stop = min(stop, debit - 0.5)
    costs = COST_PER_LEG * 2 * len(c["legs"])
    ev = sum(value(c["legs"], q, after) + adj for q in quantiles) / len(quantiles) - debit if quantiles else None    # quantiles already at realized volatility
    ks = [S + d for d in range(-1500, 1501, 5)]
    pay = [(k, payoff_expiry(c["legs"], k) - debit) for k in ks]
    be = [round((a[0] + b[0]) / 2) for a, b in zip(pay, pay[1:]) if (a[1] < 0) != (b[1] < 0)]
    return {**c, "net_debit": round(debit, 2), "net_debit_rs": round(debit * LOT), "target_exit": round(max(tgt, 0.05), 2), "stop_exit": round(max(stop, 0.05), 2),
            "loss_at_stop_rs": round((debit - max(stop, 0.05)) * LOT + costs), "gain_at_target_rs": round((tgt - debit) * LOT - costs),
            "ev_rs": round(ev * LOT - costs) if ev is not None else None, "value_if_flat": round(v_flat, 2), "breakevens": be,
            "max_loss_rs": round(debit * LOT + costs)}


def size(e: dict, equity: float, risk_pct: float) -> dict:
    budget = equity * risk_pct / 100
    by_risk = int(budget // max(1, e["loss_at_stop_rs"]))
    by_cash = int(equity // max(1, e["net_debit_rs"]))
    lots = max(0, min(2, by_risk, by_cash))
    need = max(math.ceil(e["loss_at_stop_rs"] * 100 / risk_pct) if risk_pct else 0, e["net_debit_rs"])
    return {"lots": lots, "risk_budget_rs": round(budget), "min_capital_one_lot_rs": need}


def select(chain: dict, S: float, bias: int, sigma: float, mins_left: float, now: datetime, equity: float, risk_pct: float, quantiles: list[float]) -> dict:
    exp = (chain or {}).get("expiry")
    try:
        mte = EPM.trading_minutes_to(datetime.fromisoformat(exp).date(), now) if exp else None
    except ValueError:
        mte = None
    if not mte:
        return {"ok": False, "why": "no live chain"}
    evs, rejected = [], [{"structure": "single-leg naked buy", "reason": "rejected: one bought leg without a protective opposite leg"},
                        {"structure": "unhedged directional spread", "reason": "rejected: bought legs on one side only"},
                        {"structure": "net credit structures", "reason": "rejected: live allows net-debit structures only"}]
    late_expiry = exp == now.strftime("%Y-%m-%d") and now.strftime("%H:%M") >= EXPIRY_FAR_OTM_AFTER
    atm = float((chain or {}).get("atm") or round(S / 50) * 50)
    for c in candidates(chain, S, bias):
        far = [l for l in c["legs"] if l["side"] == "B" and ((l["strike"] - atm) if l["kind"] == "CE" else (atm - l["strike"])) >= EXPIRY_FAR_OTM_PTS]
        if late_expiry and far and c["family"] == "non-directional":    # a hedged pair's protective leg is insurance, not the bet
            rejected.append({"structure": c["name"], "reason": f"expiry-day rule: after {EXPIRY_FAR_OTM_AFTER}, options {EXPIRY_FAR_OTM_PTS}+ points from the money "
                             f"expired worthless {EXPIRY_WORTHLESS_NOTE} (quant/results/zero_dte.json)"})
            continue
        e = evaluate(c, S, sigma, mins_left, mte, quantiles)
        e.update(size(e, equity, risk_pct))
        evs.append(e)
    if not evs:
        return {"ok": False, "why": "the chain is missing prices for these strikes", "rejected": rejected}
    for e in evs:
        if e["target_exit"] <= e["net_debit"]:
            e["ev_rs"] = min(e["ev_rs"] or 0, -1)                       # even the expected move does not pay for it: never chosen
    fit = [e for e in evs if e["lots"] >= 1 and (e["ev_rs"] or 0) > 0 and e["gain_at_target_rs"] >= e["loss_at_stop_rs"]]
    pref = (["hedged_call"] if bias > 0 else ["hedged_put"] if bias < 0 else []) + ["straddle", "strangle_100", "rev_iron_fly", "strangle_200", "rev_iron_condor"]
    for e in evs:
        if e not in fit:
            why = ("negative expectancy over the 1,000 paths (Rs " + format(e["ev_rs"], ",") + " a lot)" if (e["ev_rs"] or 0) <= 0 else
                   "reward below risk (target +Rs " + format(e["gain_at_target_rs"], ",") + " vs stop -Rs " + format(e["loss_at_stop_rs"], ",") + " a lot)" if e["gain_at_target_rs"] < e["loss_at_stop_rs"] else
                   "0 lots: needs Rs " + format(e["min_capital_one_lot_rs"], ",") + " for one lot")
            rejected.append({"structure": e["name"], "reason": why})
    chosen = min(fit, key=lambda e: pref.index(e["name"]) if e["name"] in pref else 99) if fit else None
    best = chosen or max(evs, key=lambda e: (e["ev_rs"] or -1e9))
    return {"ok": bool(chosen), "chosen": best, "lots": best["lots"] if chosen else 0, "expiry": exp, "minutes_to_expiry": mte, "rejected": rejected,
            "why": None if chosen else ("no hedged structure has positive expectancy and fits the capital and streak budget; showing the best one at 0 lots")}


def validation(research: dict, breakout: dict) -> dict:
    """The 4-check gate per family, from the lab's real-option results (research.json) and the straddle study (breakout.json)."""
    rows = [r for r in ((research or {}).get("options") or {}).get("rows") or [] if "hedge" in str(r.get("structure", "")).lower() and r.get("stats")]
    best = max(rows, key=lambda r: r["stats"].get("profitFactor") or 0) if rows else None
    d = {}
    if best:
        st = best["stats"]
        d = {"positive_backtest_expectancy": (st.get("profitFactor") or 0) >= 1.2 and st.get("trades", 0) >= 30 and (st.get("net") or 0) > 0,
             "profitable_every_year": all((v.get("net") or 0) > 0 for v in (best.get("byYear") or {}).values()) and bool(best.get("byYear")),
             "not_top5_dependent": (st.get("withoutTop5") or 0) > 0, "hedged_or_non_directional": True,
             "evidence": f"best hedged lab strategy: {best.get('signal', '')[:60]} - PF {st.get('profitFactor')}, {st.get('trades')} trades, without its 5 best trades Rs {st.get('withoutTop5'):,}"}
    sa = ((breakout or {}).get("straddle") or {}).get("all") or {}
    n = {"positive_backtest_expectancy": (sa.get("profit_factor") or 0) > 1, "profitable_every_year": False, "not_top5_dependent": False, "hedged_or_non_directional": True,
         "evidence": f"intraday straddle study: PF {sa.get('profit_factor')} over {sa.get('trades')} days (quant/results/breakout.json)" if sa else "no intraday non-directional backtest yet"}
    return {"directional": d, "non-directional": n}

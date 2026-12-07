"""Expiry-day (0DTE) NIFTY options: is there a high-win-rate way to trade the day an option expires, and does one trade or several do better?

Data: Upstox expired NIFTY weekly option 1-minute candles (price, volume, open interest) and NIFTY 1-minute candles, every expiry day
from Oct 2024 (weekly and monthly; Thursday expiries until Aug 2025, Tuesday since 1 Sep 2025; holiday-shifted Mondays included).

Rules applied (NSE / SEBI, checked Dec 2026): one NIFTY weekly expiry (Tuesday; the previous trading day when Tuesday is a holiday); the
monthly is the month's last expiry; contracts expiring today stop trading at 15:30 and settle in cash at NIFTY's closing price, which NSE
computes from the last 30 minutes (modelled as the mean of the 15:00-15:29 one-minute closes); lot 65 (current); premium paid in full
upfront; 2% extra ELM on every short option expiring that day (shown as the margin a credit trade needs); no calendar-spread margin relief
on expiry day; STT 0.1% on option sales and 0.125% of intrinsic value on a bought option that expires in the money.

Strategies, entered at 09:30, 11:00, 12:30, 13:30 or 14:30 and held to settlement, `dist` points out of the money from the ATM strike:
  buy_call / buy_put / buy_strangle   far-OTM buys (the "hero or zero" tickets)
  buy_trend / buy_fade                buy the side NIFTY has moved toward since the open / the opposite side
  sell_call_spread / sell_put_spread  sell the OTM option, buy the one 100 points further out (defined risk)
  sell_condor                         both spreads (iron condor)
  sell_trend_spread                   sell the spread on the side NIFTY is moving AWAY from
Fills at the option's 1-minute close with slippage (0.3%, at least Rs 0.10) against us, full charges, lot 65.

Monte Carlo: at each entry, 1,000 outcomes for the settlement, drawn from how NIFTY actually finished on EARLIER expiry days at the same
time of day, in units of the ATM straddle (the market's priced move), so fat tails and the realized-versus-priced gap are in the draws and
nothing from the future is used. "Conditional" draws only from earlier expiries with the same trend since the open and the same PCR side.
Each structure gets an MC expected value and win probability; the MC filter trades only when the expected value after costs is positive.
Buyer/seller ratio: PCR (put OI / call OI, strikes within 600 points) at entry and its change since 09:20.
Selection test: the best cells on the first half of expiry days are checked on the second half (a cheat code must survive that).
Writes quant/results/zero_dte.json. Research only; nothing here places an order. --cached: use only option data already downloaded.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from src.backtest.costs import charges                                   # noqa: E402
from src.backtest.straddle_engine import Backtester, Config, _minute     # noqa: E402
from src.data.upstox_client import IST, UpstoxClient                      # noqa: E402

LOT, STEP, WING, SPAN = 65, 50, 100, 650
TIMES = ("09:30", "11:00", "12:30", "13:30", "14:30")
DISTS = (100, 150, 200, 300, 400, 500)
BUYS = ("buy_call", "buy_put", "buy_strangle", "buy_trend", "buy_fade")
SELLS = ("sell_call_spread", "sell_put_spread", "sell_condor", "sell_trend_spread")
TUESDAY_FROM = date(2025, 9, 1)
N_MC = 1000


def slip(px: float) -> float:
    return max(0.10, 0.003 * px)


def stats(xs: list[float], mult: list[float] | None = None) -> dict | None:
    if not xs:
        return None
    w = [x for x in xs if x > 0]
    gl = -sum(x for x in xs if x <= 0)
    s = sorted(xs)
    out = {"trades": len(xs), "win_rate": round(100 * len(w) / len(xs), 1), "profit_factor": round(sum(w) / gl, 2) if gl else None,
           "avg_rs": round(sum(xs) / len(xs)), "net_rs": round(sum(xs)), "worst_rs": round(s[0]), "best_rs": round(s[-1]),
           "net_without_best5_rs": round(sum(s[:-5])) if len(s) > 5 else None, "gross_win_rs": round(sum(w)), "gross_loss_rs": round(gl),
           "avg_win_rs": round(sum(w) / len(w)) if w else None, "avg_loss_rs": round(-gl / (len(xs) - len(w))) if len(xs) > len(w) else None}
    if mult:
        out["returned_3x_pct"] = round(100 * sum(1 for m in mult if m >= 3) / len(mult), 1)
        out["returned_10x_pct"] = round(100 * sum(1 for m in mult if m >= 10) / len(mult), 1)
        out["expired_worthless_pct"] = round(100 * sum(1 for m in mult if m <= 0.05) / len(mult), 1)
    return out


def tercile_split(rows: list[dict], key: str) -> dict:
    xs = sorted(r[key] for r in rows if r.get(key) is not None)
    if len(xs) < 30:
        return {}
    a, b = xs[len(xs) // 3], xs[2 * len(xs) // 3]
    g = {"low": [r for r in rows if r.get(key) is not None and r[key] <= a], "middle": [r for r in rows if r.get(key) is not None and a < r[key] <= b],
         "high": [r for r in rows if r.get(key) is not None and r[key] > b]}
    return {"cut": [round(a, 3), round(b, 3)], **{k: stats([r["net"] for r in v]) for k, v in g.items()}}


def main() -> None:
    t0 = time.time()
    c = UpstoxClient(min_interval=0.3)
    if "--cached" in sys.argv:
        _get = c.get

        def _cached(url, cacheable=True):
            if cacheable and not (c.cache / (hashlib.sha1(url.encode()).hexdigest() + ".json.gz")).exists():
                raise RuntimeError("not cached (offline run)")
            return _get(url, cacheable)
        c.get = _cached
    bt = Backtester(c, Config(start=date(2024, 10, 1), end=datetime.now(IST).date()), log=lambda *a: None)
    bt.load()
    exps = sorted(bt.expiries)
    month_last = {}
    for e in exps:
        month_last[e[:7]] = e
    days = [date.fromisoformat(e) for e in exps if date.fromisoformat(e) in bt.n1]

    def spot(d: date, t: str) -> float | None:
        bars = bt.n1.get(d) or {}
        if t <= "09:15":
            b = bars.get("09:15")
            return b[1] if b else None
        for k in range(1, 16):
            b = bars.get(_minute(t, -k))
            if b:
                return b[0]
        return None

    def settlement(d: date) -> float | None:
        bars = bt.n1.get(d) or {}
        xs = [bars[_minute("15:00", j)][0] for j in range(30) if _minute("15:00", j) in bars]
        return sum(xs) / len(xs) if len(xs) >= 20 else None

    rows, days_info, zhist, no_credit = [], [], [], {}
    missing = 0
    for di, d in enumerate(days):
        e = d.isoformat()
        try:
            meta = {(int(float(x.get("strike_price") or 0)), x.get("instrument_type")): x for x in c.expired_contracts(e)}
        except RuntimeError:
            meta = {}
        ser: dict = {}

        def bars(k: int, kind: str):
            key = (k, kind)
            if key not in ser:
                m, out = meta.get(key), None
                if m:
                    try:
                        out = {cd.ts.strftime("%H:%M"): (cd.close, cd.oi, cd.volume)
                               for cd in c.expired_candles(m["instrument_key"], "1minute", d - timedelta(days=13), d) if cd.ts.date() == d}
                    except RuntimeError:
                        out = None
                ser[key] = out
            return ser[key]

        def px(k: int, kind: str, t: str, back: int = 6) -> float | None:
            b = bars(k, kind) or {}
            for j in range(1, back + 1):
                x = b.get(_minute(t, -j))
                if x and x[0]:
                    return float(x[0])
            return None

        def oi(k: int, kind: str, t: str) -> float | None:
            b = bars(k, kind) or {}
            for j in range(1, 16):
                x = b.get(_minute(t, -j))
                if x and x[1]:
                    return float(x[1])
            return None

        st, op = settlement(d), spot(d, "09:15")
        if not st or not op or not meta:
            missing += 1
            continue
        info = {"day": e, "monthly": month_last.get(e[:7]) == e, "weekday": d.strftime("%a"), "tuesday_era": d >= TUESDAY_FROM,
                "open": op, "settle": round(st, 2), "entries": {}}
        for t in TIMES:
            S = spot(d, t)
            if not S:
                continue
            K0 = int(round(S / STEP) * STEP)
            ce0, pe0 = px(K0, "CE", t), px(K0, "PE", t)
            if not ce0 or not pe0:
                continue
            strad = ce0 + pe0
            ks = range(K0 - 600, K0 + 601, STEP)
            co = [oi(k, "CE", t) or 0 for k in ks]
            po = [oi(k, "PE", t) or 0 for k in ks]
            co0 = [oi(k, "CE", "09:20") or 0 for k in ks]
            po0 = [oi(k, "PE", "09:20") or 0 for k in ks]
            pcr = sum(po) / sum(co) if sum(co) > 0 else None
            pcr0 = sum(po0) / sum(co0) if sum(co0) > 0 else None
            trend = (S / op - 1) * 100
            z = (st - S) / strad
            ent = {"S": S, "K0": K0, "straddle": round(strad, 2), "pcr": round(pcr, 3) if pcr else None,
                   "pcr_change": round(pcr - pcr0, 3) if pcr and pcr0 else None, "trend_pct": round(trend, 3), "z": z}
            info["entries"][t] = ent
            # -- Monte Carlo draws from EARLIER expiry days at this time (walk-forward), unconditional and conditional
            past = [h for h in zhist if h["t"] == t]
            cond = [h for h in past if (h["trend_pct"] > 0) == (trend > 0) and pcr and h["pcr"] and (h["pcr"] > 1) == (pcr > 1)]
            rng = random.Random(hash((e, t)) & 0xFFFFFFFF)

            def draws(pool):
                if len(pool) < 15:
                    return None
                sd = (sum(h["z"] ** 2 for h in pool) / len(pool)) ** 0.5
                return [S + (rng.choice(pool)["z"] + rng.gauss(0, 0.08 * sd)) * strad for _ in range(N_MC)]
            mc_all, mc_cond = draws(past), draws(cond if len(cond) >= 15 else past)
            side = 1 if trend > 0 else -1
            for D in DISTS:
                kc, kp = K0 + D, K0 - D
                c1, p1 = px(kc, "CE", t), px(kp, "PE", t)
                c2, p2 = px(kc + WING, "CE", t), px(kp - WING, "PE", t)
                legs = {}
                if c1:
                    legs["buy_call"] = [("B", "CE", kc, c1)]
                if p1:
                    legs["buy_put"] = [("B", "PE", kp, p1)]
                if c1 and p1:
                    legs["buy_strangle"] = [("B", "CE", kc, c1), ("B", "PE", kp, p1)]
                    legs["buy_trend"] = [("B", "CE", kc, c1)] if side > 0 else [("B", "PE", kp, p1)]
                    legs["buy_fade"] = [("B", "PE", kp, p1)] if side > 0 else [("B", "CE", kc, c1)]
                if c1 and c2:
                    legs["sell_call_spread"] = [("S", "CE", kc, c1), ("B", "CE", kc + WING, c2)]
                if p1 and p2:
                    legs["sell_put_spread"] = [("S", "PE", kp, p1), ("B", "PE", kp - WING, p2)]
                if c1 and c2 and p1 and p2:
                    legs["sell_condor"] = legs["sell_call_spread"] + legs["sell_put_spread"]
                    legs["sell_trend_spread"] = legs["sell_put_spread"] if side > 0 else legs["sell_call_spread"]
                for name, L in legs.items():
                    fills = [(sd_, kd, k, (p + slip(p)) if sd_ == "B" else max(0.05, p - slip(p))) for sd_, kd, k, p in L]
                    debit = sum(f if sd_ == "B" else -f for sd_, _, _, f in fills)            # negative = credit received
                    bv = sum(f for sd_, _, _, f in fills if sd_ == "B") * LOT
                    sv = sum(f for sd_, _, _, f in fills if sd_ == "S") * LOT
                    cost = charges(bv, sv, orders=len(fills))["total"]
                    if name in SELLS and debit >= 0:                     # no credit left after slippage: nobody would place it
                        no_credit[(name, t, D)] = no_credit.get((name, t, D), 0) + 1
                        continue

                    def pay(ST: float) -> float:
                        return sum((1 if sd_ == "B" else -1) * max(0.0, (ST - k) if kd == "CE" else (k - ST)) for sd_, kd, k, _ in fills)

                    def exer_stt(ST: float) -> float:
                        return sum(0.00125 * max(0.0, (ST - k) if kd == "CE" else (k - ST)) * LOT for sd_, kd, k, _ in fills if sd_ == "B")
                    net = (pay(st) - debit) * LOT - cost - exer_stt(st)
                    max_loss = (debit * LOT + cost) if debit > 0 else ((WING + debit) * LOT + cost)        # a condor can lose on one side only
                    r = {"day": e, "t": t, "dist": D, "strategy": name, "net": net, "premium": round(debit, 2), "max_loss_rs": round(max_loss),
                         "monthly": info["monthly"], "tuesday_era": info["tuesday_era"], "pcr": ent["pcr"], "pcr_change": ent["pcr_change"],
                         "trend_pct": ent["trend_pct"], "straddle_pct": strad / S * 100}
                    if debit > 0:
                        r["multiple"] = pay(st) / debit
                    for tag, mc in (("mc", mc_all), ("mcc", mc_cond)):
                        if mc:
                            outs = [(pay(x) - debit) * LOT - cost - exer_stt(x) for x in mc]
                            r[tag + "_ev"] = sum(outs) / len(outs)
                            r[tag + "_pwin"] = sum(1 for o in outs if o > 0) / len(outs)
                    rows.append(r)
        for t, ent in info["entries"].items():                          # this day becomes history only after it is finished
            zhist.append({"t": t, "z": ent["z"], "trend_pct": ent["trend_pct"], "pcr": ent["pcr"]})
        days_info.append(info)
        print(e, len(rows), "network", c.calls, round(time.time() - t0), flush=True)

    used = [x for x in days_info if x["entries"]]
    half = used[len(used) // 2]["day"] if used else None
    cells: dict = {}
    for r in rows:
        cells.setdefault((r["strategy"], r["t"], r["dist"]), []).append(r)

    def cell_row(key, rs):
        s = stats([r["net"] for r in rs], [r["multiple"] for r in rs if "multiple" in r] or None)
        return {"strategy": key[0], "time": key[1], "dist": key[2], **s, "avg_premium": round(sum(r["premium"] for r in rs) / len(rs), 2),
                "skipped_no_credit": no_credit.get(key, 0),
                "avg_max_loss_rs": round(sum(r["max_loss_rs"] for r in rs) / len(rs))}
    grid = [cell_row(k, v) for k, v in sorted(cells.items()) if len(v) >= 20]

    # -- walk-forward: pick the best cells on the first half of expiry days, check them on the second half
    wf = []
    first = {k: [r for r in v if r["day"] < half] for k, v in cells.items()}
    second = {k: [r for r in v if r["day"] >= half] for k, v in cells.items()}
    for rank_by in ("profit_factor", "win_rate"):
        cand = [(k, stats([r["net"] for r in first[k]])) for k in cells if len(first[k]) >= 25]
        cand = [x for x in cand if x[1] and (x[1]["profit_factor"] or 0) > 0]
        cand.sort(key=lambda x: (x[1][rank_by] or 0, x[1]["profit_factor"] or 0), reverse=True)
        for k, s1 in cand[:5]:
            wf.append({"picked_by": rank_by, "strategy": k[0], "time": k[1], "dist": k[2], "first_half": s1, "second_half": stats([r["net"] for r in second[k]])})

    # -- Monte Carlo: calibration and the MC filter (both walk-forward by construction)
    mc_rows = [r for r in rows if "mc_pwin" in r]
    calib = []
    for lo in (0, 0.2, 0.4, 0.6, 0.8, 0.9):
        hi = {0: 0.2, 0.2: 0.4, 0.4: 0.6, 0.6: 0.8, 0.8: 0.9, 0.9: 1.01}[lo]
        b = [r for r in mc_rows if lo <= r["mc_pwin"] < hi]
        if b:
            calib.append({"mc_win_prob": f"{int(lo * 100)}-{min(100, int(hi * 100))}%", "trades": len(b), "mc_said_pct": round(100 * sum(r["mc_pwin"] for r in b) / len(b), 1),
                          "actual_win_pct": round(100 * sum(1 for r in b if r["net"] > 0) / len(b), 1),
                          "mc_avg_ev_rs": round(sum(r["mc_ev"] for r in b) / len(b)), "actual_avg_rs": round(sum(r["net"] for r in b) / len(b))})
    filt = {}
    for fam, names in (("buys", BUYS), ("sells", SELLS)):
        fr = [r for r in mc_rows if r["strategy"] in names]
        filt[fam] = {"all_entries": stats([r["net"] for r in fr]), "mc_ev_positive": stats([r["net"] for r in fr if r["mc_ev"] > 0]),
                     "mc_ev_negative": stats([r["net"] for r in fr if r["mc_ev"] <= 0]),
                     "conditional_mc_ev_positive": stats([r["net"] for r in fr if r.get("mcc_ev", -1) > 0]),
                     "mc_ev_positive_and_win_prob_over_80": stats([r["net"] for r in fr if r["mc_ev"] > 0 and r["mc_pwin"] >= 0.8])}
    by_strat = {s: {"mc_ev_positive": stats([r["net"] for r in mc_rows if r["strategy"] == s and r["mc_ev"] > 0]),
                    "conditional_mc_ev_positive": stats([r["net"] for r in mc_rows if r["strategy"] == s and r.get("mcc_ev", -1) > 0])} for s in BUYS + SELLS}

    # how far NIFTY travels from each entry to settlement, against the straddle (the market's priced move)
    zz = {t: [abs(x["entries"][t]["z"]) for x in used if t in x["entries"]] for t in TIMES}
    priced = {t: {"days": len(v), "avg_move_over_straddle": round(sum(v) / len(v), 2) if v else None,
                  "settled_beyond_1_straddle_pct": round(100 * sum(1 for x in v if x > 1) / len(v), 1) if v else None,
                  "settled_beyond_2_straddles_pct": round(100 * sum(1 for x in v if x > 2) / len(v), 1) if v else None} for t, v in zz.items()}

    # -- conditions for headline cells: PCR, PCR change, trend, priced move, weekly vs monthly, Thursday vs Tuesday era
    heads = sorted({(w["strategy"], w["time"], w["dist"]) for w in wf} | {("sell_condor", "13:30", 200), ("buy_strangle", "13:30", 200),
                                                                         ("buy_trend", "13:30", 150), ("sell_trend_spread", "13:30", 150)})
    cond = {}
    for k in heads:
        rs = cells.get(k) or []
        if len(rs) < 30:
            continue
        cond[f"{k[0]} {k[1]} {k[2]}"] = {"pcr": tercile_split(rs, "pcr"), "pcr_change": tercile_split(rs, "pcr_change"),
                                         "abs_trend": tercile_split([{**r, "abs_trend": abs(r["trend_pct"])} for r in rs], "abs_trend"),
                                         "priced_move": tercile_split(rs, "straddle_pct"),
                                         "weekly": stats([r["net"] for r in rs if not r["monthly"]]), "monthly": stats([r["net"] for r in rs if r["monthly"]]),
                                         "thursday_era": stats([r["net"] for r in rs if not r["tuesday_era"]]), "tuesday_era": stats([r["net"] for r in rs if r["tuesday_era"]])}

    # -- one trade or several: same structure entered at 11:00, 12:30 and 14:30 on the same day vs one entry
    multi = {}
    for strat, D in (("sell_condor", 200), ("sell_trend_spread", 150), ("buy_trend", 150), ("buy_strangle", 200)):
        per = {}
        for t in ("11:00", "12:30", "14:30"):
            for r in cells.get((strat, t, D), []):
                per.setdefault(r["day"], {})[t] = r["net"]
        full = {dd: v for dd, v in per.items() if len(v) == 3}
        if len(full) < 20:
            continue
        ts_ = ("11:00", "12:30", "14:30")
        cors = {}
        for i in range(3):
            for j in range(i + 1, 3):
                a, b = [v[ts_[i]] for v in full.values()], [v[ts_[j]] for v in full.values()]
                ma, mb = sum(a) / len(a), sum(b) / len(b)
                va, vb = sum((x - ma) ** 2 for x in a), sum((x - mb) ** 2 for x in b)
                cors[f"{ts_[i]} vs {ts_[j]}"] = round(sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb), 2) if va and vb else None
        multi[f"{strat} {D}"] = {"days": len(full), **{f"one_trade_{t}": stats([v[t] for v in full.values()]) for t in ts_},
                                 "three_trades_same_day": stats([sum(v.values()) for v in full.values()]),
                                 "outcome_correlation_between_entries": cors}

    # -- the playbook in numbers (what the dashboard and the desk read)
    def fam(f):
        rs = [r for r in rows if f(r)]
        out_ = stats([r["net"] for r in rs], [r["multiple"] for r in rs if "multiple" in r] or None)
        if out_:
            out_["by_half"] = {"first": stats([r["net"] for r in rs if r["day"] < half]), "second": stats([r["net"] for r in rs if r["day"] >= half])}
            out_["by_year"] = {y: stats([r["net"] for r in rs if r["day"][:4] == y]) for y in sorted({r["day"][:4] for r in rs})}
            out_["thursday_era"] = stats([r["net"] for r in rs if not r["tuesday_era"]])
            out_["tuesday_era"] = stats([r["net"] for r in rs if r["tuesday_era"]])
            out_["monthly"] = stats([r["net"] for r in rs if r["monthly"]])
            out_["weekly"] = stats([r["net"] for r in rs if not r["monthly"]])
            out_["by_pcr"] = tercile_split(rs, "pcr")                                   # buyer/seller ratio: put OI / call OI at entry
            out_["by_pcr_change"] = tercile_split(rs, "pcr_change")
            out_["by_priced_move"] = tercile_split(rs, "straddle_pct")
            out_["by_move_so_far"] = tercile_split([{**r, "abs_trend": abs(r["trend_pct"])} for r in rs], "abs_trend")
        return out_
    late = ("12:30", "13:30", "14:30")
    playbook = {
        "far_otm_buys": fam(lambda r: r["strategy"] in BUYS and r["dist"] >= 150),
        "far_otm_buys_after_1230": fam(lambda r: r["strategy"] in BUYS and r["dist"] >= 150 and r["t"] in late),
        "near_otm_buys_100": fam(lambda r: r["strategy"] in BUYS and r["dist"] == 100),
        "credit_spreads_100_200": fam(lambda r: r["strategy"] in SELLS and 100 <= r["dist"] <= 200),
        "credit_spreads_morning": fam(lambda r: r["strategy"] in SELLS and 100 <= r["dist"] <= 200 and r["t"] in ("09:30", "11:00")),
        "put_spreads_midday": fam(lambda r: r["strategy"] == "sell_put_spread" and 100 <= r["dist"] <= 200 and r["t"] in ("12:30", "13:30")),
        "call_spreads_midday": fam(lambda r: r["strategy"] == "sell_call_spread" and 100 <= r["dist"] <= 200 and r["t"] in ("12:30", "13:30")),
        "condors_midday": fam(lambda r: r["strategy"] == "sell_condor" and 100 <= r["dist"] <= 200 and r["t"] in ("12:30", "13:30")),
        "skipped_no_credit": sum(no_credit.values())}

    # margin a short leg needs on expiry day: the 2% extra ELM alone (on top of SPAN and the 2% base ELM, before hedge benefit)
    S_last = used[-1]["entries"].get("13:30", {}).get("S") if used else None
    out = {"generated": datetime.now(IST).isoformat(timespec="seconds"),
           "status": "VERIFIED_HISTORICAL: Upstox expired NIFTY weekly option 1-minute candles (price, OI) and NIFTY 1-minute candles",
           "period": f"{used[0]['day']} to {used[-1]['day']}" if used else None, "expiry_days": len(used),
           "monthly_expiry_days": sum(1 for x in used if x["monthly"]), "tuesday_expiry_days": sum(1 for x in used if x["tuesday_era"]),
           "expiry_days_without_data": missing, "split_day": half, "lot": LOT, "wing": WING,
           "rules": {"weekly_expiry": "NIFTY only weekly index option on NSE; Tuesday since 1 Sep 2025 (Thursday before); previous trading day if a holiday",
                     "monthly_expiry": "last Tuesday of the month (the month's last weekly)", "settlement": "cash, at NIFTY's closing price (last 30 minutes); modelled as the mean of 15:00-15:29 closes",
                     "close": "contracts expiring today trade until 15:30", "lot": "65", "premium": "paid in full upfront (no leverage on buys)",
                     "extra_elm_short_expiry_day": "2% of notional per short option expiring today, about Rs " + (format(round(0.02 * S_last * LOT), ",") if S_last else "-") + " a lot at the last NIFTY level",
                     "calendar_spread": "no margin benefit on expiry day", "stt": "0.1% on option sales; 0.125% of intrinsic on a bought option expiring in the money"},
           "priced_vs_actual_move": priced, "grid": grid, "walk_forward": wf,
           "monte_carlo": {"paths": N_MC, "method": "walk-forward bootstrap of earlier expiry-day finishes at the same time, in straddle units", "calibration": calib,
                           "filter": filt, "by_strategy": by_strat},
           "conditions": cond, "one_vs_many": multi, "playbook": playbook, "network_calls": c.calls, "seconds": round(time.time() - t0)}
    (ROOT / "quant/results/zero_dte.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("period", "expiry_days", "monthly_expiry_days", "tuesday_expiry_days", "expiry_days_without_data", "priced_vs_actual_move", "walk_forward")}, indent=1))


if __name__ == "__main__":
    main()

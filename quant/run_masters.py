"""The playbooks of India's best-known options traders, tested on real NIFTY weekly option prices (Upstox expired-option 1-minute candles),
Oct 2024 to today. Whose claims hold up, and what our desk should learn from each.

Playbooks (what each style does, as publicly described; we test the style, not any person's private trades):
  seller_straddle   the option seller (the style P R Sundar is known for; SEBI's Jane Street order describes short straddles on most of its
                    expiry days): sell the at-the-money call and put at 10:00, buy back at 15:15, or earlier if the pair's value rises 25%
                    above the premium collected (a stop).
  seller_ironfly    the same, protected: also buy the call and put 200 points out of the money, so the worst loss is capped. The stop for
                    both is a loss of 25% of the premium sold.
  seller_expiry     the short straddle on expiry days only (Jane Street's days), stop 25%.
  buyer_momentum    the price-action buyer (the style paid courses teach): at 10:00 buy the at-the-money option in the direction of the
                    morning's move (0.15%+ from the open), +50% target / -35% stop, out by 15:15.
  hero_zero         the expiry-afternoon lottery ticket social media loves: on expiry day at 13:30 buy the option about 200 points out of
                    the money in the direction of the day's move, hold for a 3x "hero" or until 15:20.
Fills: the option's 1-minute close plus slippage (0.3%, at least Rs 0.10) against us on every fill; full charges; 1 lot.
Writes quant/results/masters.json. Research only.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from src.backtest.costs import charges                                   # noqa: E402
from src.backtest.straddle_engine import Backtester, Config, _minute     # noqa: E402
from src.data.upstox_client import IST, UpstoxClient                      # noqa: E402
from src.research import option_structures as OS                         # noqa: E402

slip = OS._slip


def stats(rows: list[dict]) -> dict:
    xs = [r["net"] for r in rows]
    if not xs:
        return {"trades": 0}
    w = [x for x in xs if x > 0]
    gp, gl = sum(w), -sum(x for x in xs if x <= 0)
    eq = pk = dd = 0.0
    for x in xs:
        eq += x
        pk, dd = max(pk, eq), max(dd, pk - eq)
    srt = sorted(xs)
    return {"trades": len(xs), "win_rate": round(100 * len(w) / len(xs), 1), "profit_factor": round(gp / gl, 2) if gl else None, "net_rs": round(gp - gl),
            "avg_rs": round((gp - gl) / len(xs)), "avg_win_rs": round(gp / len(w)) if w else 0, "avg_loss_rs": round(-gl / (len(xs) - len(w))) if len(xs) > len(w) else 0,
            "worst_rs": round(srt[0]), "best_rs": round(srt[-1]), "max_drawdown_rs": round(dd), "worst5_share_of_losses_pct": round(100 * -sum(srt[:5]) / gl) if gl else None,
            "months": len({r["day"][:7] for r in rows}), "months_up": sum(1 for m in {r["day"][:7] for r in rows} if sum(x["net"] for x in rows if x["day"][:7] == m) > 0)}


def main() -> None:
    t0 = time.time()
    c = UpstoxClient(min_interval=0.3)
    bt = Backtester(c, Config(start=date(2024, 10, 1), end=datetime.now(IST).date()), log=lambda *a: None)
    bt.load()
    P = OS.Pricer(bt)
    tr = sorted(bt.trading)
    days = [d for d in sorted(bt.n1) if d >= date(2024, 10, 1)]
    exp_days = {date.fromisoformat(e) for e in bt.expiries}
    out = {k: [] for k in ("seller_straddle", "seller_ironfly", "seller_expiry", "buyer_momentum", "hero_zero")}

    def path(e, k, kind, d, t0, t1):
        res = []
        mi = 1
        while True:
            t = _minute(t0, mi)
            if t > t1:
                break
            q = P.px(e, k, kind, d, t, back=3)
            if q is not None:
                res.append((t, q))
            mi += 1
        return res

    def close_short(legs: list, credit_units: float, stop_mult: float, e, d, lot, t0="10:00", t1="15:15", day=None):
        """legs: [(kind, strike, side, entry px)] ; short pair value vs credit; stop when value >= credit * stop_mult."""
        P_ = {(kind, k): path(e, k, kind, d, t0, t1) for kind, k, side, px in legs}
        if any(not v for v in P_.values()):
            return None
        times = sorted(set.intersection(*[{t for t, _ in v} for v in P_.values()]))
        val = lambda t: sum((dict(P_[(kind, k)])[t]) * (-1 if side == "S" else 1) for kind, k, side, px in legs)
        entry_val = sum(px * (-1 if side == "S" else 1) for kind, k, side, px in legs)       # negative = credit
        x_t, why = times[-1], "time"
        sold = sum(px for kind, k, side, px in legs if side == "S")
        for t in times:                                   # stop: the position has lost (stop_mult - 1) of the premium sold
            if (-val(t)) - (-entry_val) >= (stop_mult - 1) * sold:
                x_t, why = t, "stop"
                break
        gross, ch = 0.0, 0.0
        for kind, k, side, px in legs:
            q = dict(P_[(kind, k)])[x_t]
            if side == "S":
                inp, outp = px - slip(px), q + slip(q)
                gross += (inp - outp) * lot
                ch += charges(outp * lot, inp * lot, orders=2)["total"]
            else:
                inp, outp = px + slip(px), max(0.05, q - slip(q))
                gross += (outp - inp) * lot
                ch += charges(inp * lot, outp * lot, orders=2)["total"]
        return {"day": str(day or d), "why": why, "exit": x_t, "net": round(gross - ch, 2)}

    def buy(e, k, kind, d, t0, t1, tgt_mult, stp_mult, lot):
        px = P.px(e, k, kind, d, t0)
        if not px or px <= 0.5:
            return None
        pth = path(e, k, kind, d, t0, t1)
        if not pth:
            return None
        x, why = pth[-1][1], "time"
        for t, q in pth:
            if stp_mult and q <= px * stp_mult:
                x, why = q, "stop"
                break
            if tgt_mult and q >= px * tgt_mult:
                x, why = q, "target"
                break
        inp, outp = px + slip(px), max(0.05, x - slip(x))
        net = (outp - inp) * lot - charges(inp * lot, outp * lot, orders=2)["total"]
        return {"day": str(d), "why": why, "net": round(net, 2), "entry": round(px, 2), "exit": round(x, 2), "kind": kind, "strike": k}

    for d in days:
        S, op = P.spot(d, "10:00"), P.spot(d, "09:15")
        if not S or not op:
            continue
        e = P.expiry_for(d, 3)
        K = int(round(S / 50) * 50)
        if e:
            m_ = P.series(e, K, "CE")
            lot = int((m_[0] if m_ else {}).get("lot_size") or 75)
            ce, pe = P.px(e, K, "CE", d, "10:00"), P.px(e, K, "PE", d, "10:00")
            if ce and pe:
                r = close_short([("CE", K, "S", ce), ("PE", K, "S", pe)], ce + pe, 1.25, e, d, lot)
                if r:
                    out["seller_straddle"].append(r)
                wc, wp = P.px(e, K + 200, "CE", d, "10:00"), P.px(e, K - 200, "PE", d, "10:00")
                if wc and wp:
                    r = close_short([("CE", K, "S", ce), ("PE", K, "S", pe), ("CE", K + 200, "B", wc), ("PE", K - 200, "B", wp)], ce + pe - wc - wp, 1.25, e, d, lot)
                    if r:
                        out["seller_ironfly"].append(r)
                mm = (S - op) / op * 100
                if abs(mm) >= 0.15:
                    r = buy(e, K, "CE" if mm > 0 else "PE", d, "10:00", "15:15", 1.5, 0.65, lot)
                    if r:
                        out["buyer_momentum"].append(r)
        if d in exp_days:
            e0 = d.isoformat()
            if e0 in bt.expiries:
                m0 = P.series(e0, K, "CE")
                lot0 = int((m0[0] if m0 else {}).get("lot_size") or 75)
                ce0, pe0 = P.px(e0, K, "CE", d, "10:00"), P.px(e0, K, "PE", d, "10:00")
                if ce0 and pe0:
                    r = close_short([("CE", K, "S", ce0), ("PE", K, "S", pe0)], ce0 + pe0, 1.25, e0, d, lot0)
                    if r:
                        out["seller_expiry"].append(r)
                s13 = P.spot(d, "13:30")
                if s13:
                    up = s13 >= op
                    k13 = int(round(s13 / 50) * 50) + (200 if up else -200)
                    r = buy(e0, k13, "CE" if up else "PE", d, "13:30", "15:20", 3.0, None, lot0)
                    if r:
                        out["hero_zero"].append(r)
    res = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "period": f"{days[0]} to {days[-1]}",
           "status": "VERIFIED_HISTORICAL: Upstox expired NIFTY weekly option 1-minute candles; NIFTY 1-minute database",
           "results": {k: stats(v) for k, v in out.items()}, "unavailable": P.unavailable, "network_calls": c.calls, "seconds": round(time.time() - t0)}
    hz = out["hero_zero"]
    if hz:
        res["results"]["hero_zero"]["went_to_near_zero_pct"] = round(100 * sum(1 for r in hz if r["exit"] <= 0.2 * r["entry"]) / len(hz), 1)
        res["results"]["hero_zero"]["hit_3x_pct"] = round(100 * sum(1 for r in hz if r["why"] == "target") / len(hz), 1)
    (ROOT / "quant/results/masters.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()

"""Follow the big money: buy NIFTY calls or puts in the direction foreign institutions (FIIs) moved their index futures the day before,
tested on REAL NIFTY weekly option prices (Upstox expired-option 1-minute candles), Oct 2024 to today.

Signal (known after each close from NSE's participant-wise open interest, quant/data/participants_hist.json):
  fii_net   FII index futures long minus short (contracts); its day-over-day change says whether FIIs added longs or shorts.
  fii_long  FII long share of their index futures (%); the median since Oct 2024 is about 15% (FIIs are usually net short).
Trades are taken the NEXT session (the data comes out after the close). Direction: FIIs added 9,000+ net shorts -> buy a put; added 9,000+ net longs -> buy a call.

Option chosen: the nearest weekly expiry that is NOT today (the masters lesson), either at the money (ATM) or the strike whose premium is
just below Rs 100 ("~100"), on the signal's side.
Entry: 09:20, or 09:45 only if NIFTY's first 30 minutes moved the same way ("confirmed").
Exits compared (all out by 15:15):
  fixed   +50% target / -35% stop (the old style: wait for a big target)
  trail   stop -20%; once the option is up 10%, exit when it gives back 12% from its best price
  trend   stop -25%; exit when a 5-minute NIFTY close crosses back over its 9-period EMA (the short-term trend turned)
  bottom  stop -25%; exit when NIFTY comes back 0.25% from its best level since entry (out near the day's low or high)
Multi: the trail exit, re-entering after each exit when NIFTY breaks the day's low (puts) or high (calls) again; at most 5 trades a day,
no entry after 14:30.
Baselines: the same rules with the direction taken from the market itself (the first 5 minutes for a 09:20 entry, the first 30 minutes
for a 09:45 entry; no FII input), and with a coin-flip direction. No rule ever uses a price from after its entry.
Fills: the option's 1-minute close plus slippage (0.3%, at least Rs 0.10) against us; full charges; 1 lot. Research only.
Writes quant/results/flows.json.
"""
from __future__ import annotations

import json
import random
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
PART = json.loads((ROOT / "quant/data/participants_hist.json").read_text())


def fii_table() -> dict:
    """{day: {net, chg, long_pct, dii_net, client_chg}} from the participant file of that day."""
    out, prev = {}, None
    for d in sorted(PART):
        f = PART[d].get("FII") or {}
        L, S = f.get("Future Index Long", 0), f.get("Future Index Short", 0)
        c = PART[d].get("Client") or {}
        row = {"net": L - S, "long_pct": round(100 * L / (L + S), 1) if L + S else None,
               "puts": f.get("Option Index Put Long", 0) - f.get("Option Index Put Short", 0),
               "calls": f.get("Option Index Call Long", 0) - f.get("Option Index Call Short", 0),
               "client_net": c.get("Future Index Long", 0) - c.get("Future Index Short", 0)}
        if prev:
            row["chg"] = row["net"] - prev["net"]
            row["client_chg"] = row["client_net"] - prev["client_net"]
        out[d] = row
        prev = row
    return out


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
    days = sorted({r["day"] for r in rows})
    by_day = {}
    for r in rows:
        by_day[r["day"]] = by_day.get(r["day"], 0) + r["net"]
    return {"trades": len(xs), "days": len(days), "win_rate": round(100 * len(w) / len(xs), 1), "profit_factor": round(gp / gl, 2) if gl else None,
            "net_rs": round(gp - gl), "avg_rs": round((gp - gl) / len(xs)), "avg_win_rs": round(gp / len(w)) if w else 0,
            "avg_loss_rs": round(-gl / (len(xs) - len(w))) if len(xs) > len(w) else 0, "max_drawdown_rs": round(dd),
            "green_days_pct": round(100 * sum(1 for v in by_day.values() if v > 0) / len(by_day), 1),
            "avg_hold_min": round(sum(r.get("held", 0) for r in rows) / len(rows))}


def main() -> None:
    t0 = time.time()
    c = UpstoxClient(min_interval=0.3)
    bt = Backtester(c, Config(start=date(2024, 10, 1), end=datetime.now(IST).date()), log=lambda *a: None)
    bt.load()
    P = OS.Pricer(bt)
    days = [d for d in sorted(bt.n1) if d >= date(2024, 10, 1)]
    FT = fii_table()
    fdays = sorted(FT)

    def prev_fii(d: date):
        k = d.isoformat()
        ks = [x for x in fdays if x < k]
        return FT[ks[-1]] if ks else None

    def nifty(d, t):
        return P.spot(d, t)

    def minutes(t0_, t1_):
        out, m = [], 1
        while True:
            t = _minute(t0_, m)
            if t > t1_:
                return out
            out.append(t)
            m += 1

    def ema5(d, t_from):
        """5-minute NIFTY closes and their EMA9 from 09:15, as {HH:MM of the 5-min close: (close, ema)}."""
        bars = bt.n1.get(d) or {}
        out, e, a = {}, None, 2 / 10
        for t in minutes("09:15", "15:30"):
            if (int(t[:2]) * 60 + int(t[3:])) % 5:
                continue
            p = P.spot(d, t)
            if p is None:
                continue
            e = p if e is None else e + a * (p - e)
            out[t] = (p, e)
        return out

    def pick(d, side, how, t):
        e = P.expiry_for(d, 1)                                         # never the option that expires today
        S = nifty(d, t)
        if not e or not S:
            return None
        K0, kind = int(round(S / 50) * 50), "CE" if side > 0 else "PE"
        if how == "atm":
            px = P.px(e, K0, kind, d, t, back=3)
            return (e, K0, kind, px) if px else None
        best = None                                                    # the premium just below Rs 100 on the signal's side
        for j in range(0, 9):
            k = K0 + side * 50 * j
            px = P.px(e, k, kind, d, t, back=3)
            if px is None:
                continue
            if px <= 100:
                best = (e, k, kind, px)
                break
        return best

    def run(d, side, e, k, kind, t_in, rule, E5, entry_px):
        m_ = P.series(e, k, kind)
        lot = int((m_[0] if m_ else {}).get("lot_size") or 75)
        px0, best, best_ix = entry_px, entry_px, nifty(d, t_in)
        x_t, x_px, why = None, None, "time"
        for t in minutes(t_in, "15:15"):
            q = P.px(e, k, kind, d, t, back=3)
            if q is None:
                continue
            ix = nifty(d, t)
            best = max(best, q)
            if ix is not None and best_ix is not None:
                best_ix = max(best_ix, ix) if side > 0 else min(best_ix, ix)
            stop = {"fixed": 0.65, "trail": 0.80, "trend": 0.75, "bottom": 0.75}[rule]
            if q <= px0 * stop:
                x_t, x_px, why = t, q, "stop"
                break
            if rule == "fixed" and q >= px0 * 1.5:
                x_t, x_px, why = t, q, "target"
                break
            if rule == "trail" and best >= px0 * 1.10 and q <= best * 0.88:
                x_t, x_px, why = t, q, "gave back 12% from its best"
                break
            if rule == "trend" and t in E5:
                cl, em = E5[t]
                if (side > 0 and cl < em) or (side < 0 and cl > em):
                    x_t, x_px, why = t, q, "5-minute trend turned"
                    break
            if rule == "bottom" and ix is not None and best_ix and abs(ix - best_ix) / best_ix >= 0.0025 and (ix - best_ix) * side < 0:
                x_t, x_px, why = t, q, "NIFTY bounced 0.25% off its best"
                break
            x_t, x_px = t, q
        if x_px is None:
            return None
        inp, outp = px0 + slip(px0), max(0.05, x_px - slip(x_px))
        net = (outp - inp) * lot - charges(inp * lot, outp * lot, orders=2)["total"]
        h = (int(x_t[:2]) * 60 + int(x_t[3:])) - (int(t_in[:2]) * 60 + int(t_in[3:]))
        return {"day": str(d), "side": side, "strike": k, "kind": kind, "expiry": e, "in": t_in, "out": x_t, "entry": round(px0, 2),
                "exit": round(x_px, 2), "why": why, "net": round(net, 2), "held": h, "peak": round(best, 2)}

    rng = random.Random(7)
    res: dict = {}
    sig_rows = []

    def add(name, r):
        if r:
            res.setdefault(name, []).append(r)

    for d in days:
        f = prev_fii(d)
        op, s20, s45 = nifty(d, "09:15"), nifty(d, "09:20"), nifty(d, "09:45")
        if not (f and op and s20 and s45) or "chg" not in f:
            continue
        mv30 = (s45 - op) / op * 100
        E5 = ema5(d, "09:15")
        close_ = nifty(d, "15:29") or nifty(d, "15:25")
        sig_rows.append({"day": str(d), "chg": f["chg"], "long_pct": f["long_pct"], "open_to_close_pct": round((close_ - op) / op * 100, 3) if close_ else None,
                         "mv30": round(mv30, 3)})
        sides = {}
        if abs(f["chg"]) >= 9000:
            sides["fii"] = 1 if f["chg"] > 0 else -1                   # FIIs added at least 9,000 net index-futures contracts one way (about 40% of days)
        if f["long_pct"] is not None and (f["long_pct"] <= 10 or f["long_pct"] >= 25):
            sides["fii_level"] = -1 if f["long_pct"] <= 10 else 1      # FIIs very short (<=10% long) or relatively long (>=25%)
        mv5 = (s20 - op) / op * 100
        sides["morning"] = 1 if mv30 > 0 else -1                      # used only for the 09:45 entry (the move is known by then)
        sides["open5"] = 1 if mv5 > 0 else -1                         # the first 5 minutes' direction, for the 09:20 entry
        sides["coin"] = rng.choice((1, -1))
        for name, side in sides.items():
            for how in ("atm", "~100"):
                for when in ("09:20", "09:45c"):
                    t_in = when[:5]
                    if name == "morning" and t_in != "09:45" or name == "open5" and t_in != "09:20":
                        continue                                       # never use a price from after the entry
                    if when.endswith("c") and name not in ("morning", "open5") and (mv30 > 0) != (side > 0):
                        continue                                       # confirmed entry: the first 30 minutes moved the signal's way
                    pk = pick(d, side, how, t_in)
                    if not pk or not pk[3] or pk[3] < 5:
                        continue
                    for rule in ("fixed", "trail", "trend", "bottom"):
                        add(f"{name}|{how}|{when}|{rule}", run(d, side, pk[0], pk[1], pk[2], t_in, rule, E5, pk[3]))
        # several trades a day with the FII direction (best-guess rule 'trend'), re-entering on a new day's extreme
        for mname in ("fii", "morning"):
            if mname not in sides:
                continue
            side, n_, t_in = sides[mname], 0, "09:45"
            if (mv30 > 0) == (side > 0):
                ext = None
                while n_ < 5 and t_in <= "14:30":
                    pk = pick(d, side, "atm", t_in)
                    if not pk:
                        break
                    r = run(d, side, pk[0], pk[1], pk[2], t_in, "trail", E5, pk[3])
                    if not r:
                        break
                    add(f"{mname}|atm|multi5|trail", r)
                    n_ += 1
                    ext = None
                    for t in minutes(r["out"], "14:30"):            # wait for NIFTY to break the day's extreme in the signal's direction again
                        before = [v[0] for k_, v in (bt.n1.get(d) or {}).items() if k_ < _minute(t, -1)]
                        ix = nifty(d, t)                               # the close of the minute that just ended
                        if ix is not None and before and ((side < 0 and ix < min(before)) or (side > 0 and ix > max(before))):
                            ext = t
                            break
                    if not ext:
                        break
                    t_in = ext

    # does the FII change predict the next session at all? (index level, every day we have)
    def hit(rows, key):
        r_ = [x for x in rows if x["open_to_close_pct"] is not None and abs(x["chg"]) >= key]
        if not r_:
            return None
        ok = sum(1 for x in r_ if (x["chg"] > 0) == (x["open_to_close_pct"] > 0))
        return {"days": len(r_), "same_direction_pct": round(100 * ok / len(r_), 1),
                "avg_move_when_fii_added_shorts_pct": round(sum(x["open_to_close_pct"] for x in r_ if x["chg"] < 0) / max(1, sum(1 for x in r_ if x["chg"] < 0)), 3),
                "avg_move_when_fii_added_longs_pct": round(sum(x["open_to_close_pct"] for x in r_ if x["chg"] > 0) / max(1, sum(1 for x in r_ if x["chg"] > 0)), 3)}

    out = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "period": f"{days[0]} to {days[-1]}",
           "status": "VERIFIED_HISTORICAL: NSE participant-wise OI (FII index futures); Upstox expired NIFTY weekly option 1-minute candles; NIFTY 1-minute",
           "fii_predicts_next_session": {f"abs_change_ge_{k}": hit(sig_rows, k) for k in (0, 5000, 15000, 30000)},
           "results": {k: stats(v) for k, v in sorted(res.items())}, "unavailable": P.unavailable, "network_calls": c.calls, "seconds": round(time.time() - t0)}
    out["best"] = sorted(([k, v] for k, v in out["results"].items() if v.get("trades", 0) >= 40), key=lambda kv: -(kv[1]["profit_factor"] or 0))[:12]
    out["trades_sample"] = {k: v[-40:] for k, v in res.items() if k in ("fii|atm|09:45c|trail", "morning|atm|09:45c|trail", "morning|atm|multi5|trail", "open5|atm|09:20|trail")}
    (ROOT / "quant/results/flows.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("period", "fii_predicts_next_session", "best", "seconds", "network_calls", "unavailable")}, indent=1))


if __name__ == "__main__":
    main()

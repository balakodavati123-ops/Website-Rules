"""Expiry-day cheap options at 14:00: buy a cheap NIFTY option on expiry afternoon, sell it the first time it is in profit (or at a set
target), and sell whatever is left at 15:15. Does it make money on every expiry, or only on expiry days that look predictable at 14:00?

    python quant/run_expiry_gamma.py DB_DIR [--cache DIR] [--cached]

Data (all real, nothing modelled):
  - NIFTY weekly option 1-minute candles (price, volume, open interest) for every NIFTY expiry day in Upstox's expired-instruments archive
    (3 Oct 2024 to 8 Dec 2026: Thursday expiries until Aug 2025, Tuesday since 1 Sep 2025, holiday-shifted days included);
  - NIFTY 1-minute candles from DB_DIR (nifty50_1m_YYYY.bin.gz from the `charts` branch).
Token: UPSTOX_TOKEN, or the network proxy's saved Upstox credential. Downloads are cached in --cache (default ~/.cache/expiry_options);
--cached uses only what is already there.

The trade, as the CEO described it:
  - at 14:00 on expiry day (13:30 and 14:30 checked too), buy 1 lot of a cheap out-of-the-money option;
  - sell it the first minute it is in profit after all charges ("first_profit"), or at a set target (1.25x, 1.5x, 2x, 3x, 5x what was
    paid), else sell at 15:15 ("hold" = no target, just the 15:15 exit).
Fills: bought at the minute's close + slippage, sold at a minute's close - slippage (slippage 0.3% of the price, at least Rs 0.10, against
us both ways). A target is checked on minute CLOSES (what you would see and act on). A resting sell order at the target can also catch a
spike inside a minute; that "limit" fill (sold at the target itself when the minute's high minus slippage reaches it) is reported
separately, as the best a resting order could have done (queue position not modelled). Charges: brokerage Rs 20 x 2 orders, exchange, SEBI, GST, stamp, STT 0.1% on the sale (quant/src/backtest/costs.py). Lot 65 (the
current lot) for every day, so all days count in today's rupees.

Which option ("pick"): 0/50/100/150/200/300 points out of the money from the ATM strike at entry, or the out-of-the-money strike whose price
is nearest Rs 5, Rs 10 or Rs 20 ("cheap_5/10/20").

Which side ("side"): call, put, both (a call and a put, each sold on its own), trend (the side NIFTY has moved toward since 09:15), fade.

"Predictable" expiry days: filters fixed BEFORE looking at results, using only what is known at the entry minute:
  every_expiry   no filter
  rule_proxy     NIFTY 0.5%+ from yesterday's close and 0.15%+ the same way over the last hour (the stand-in for the CEO's breadth-and-flow
                 rule, README 4h); side = that way
  rule_proxy_03  the same at 0.3%+
  trend_open     NIFTY 0.5%+ from today's open; side = that way
  at_extreme     NIFTY within 0.10% of the day's high (calls) or low (puts) and the day's range 0.5%+: breaking out
  coiled         the last hour's range 0.25% of NIFTY or less: squeezed; a call and a put
  cheap_vs_past  the ATM straddle (the market's priced move to the close) below the median absolute move from this time to 15:15 on the
                 EARLIER expiry days (at least 10 of them, scaled to today's NIFTY): the move looks underpriced; a call and a put
  big_day        the day's range so far 1.0%+ of NIFTY; side = the way it has moved since the open
Honesty checks: every cell is reported; the best cells on the first half of the expiry days are checked on the second half; results without
the best 3 days; a bootstrap 90% range for the average rupees per trade. Writes quant/results/expiry_gamma.json. Research only: nothing
here places an order.
"""
from __future__ import annotations

import gzip
import json
import os
import random
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from run_open_close import IST, load_days                # noqa: E402
from src.backtest.costs import charges                   # noqa: E402

OUT = ROOT / "quant" / "results" / "expiry_gamma.json"
API = "https://api.upstox.com/v2/expired-instruments"
UNDER = "NSE_INDEX|Nifty 50"
LOT, STEP = 65, 50
ENTRY = {"13:30": 255, "14:00": 285, "14:30": 315}        # minute index from 09:15
EXIT_M = 360                                              # 15:15
DISTS = (0, 50, 100, 150, 200, 300)
CHEAP = (5.0, 10.0, 20.0)
TARGETS = ("first_profit", "1.25x", "1.5x", "2x", "3x", "5x", "hold")
SIDES = ("call", "put", "both", "trend", "fade")
FILTERS = ("every_expiry", "rule_proxy", "rule_proxy_03", "trend_open", "at_extreme", "coiled", "cheap_vs_past", "big_day")
FETCH_SPAN = 400                                          # strikes fetched: ATM-100 .. ATM+400 for calls, mirror for puts


def slip(px: float) -> float:
    return max(0.10, 0.003 * px)


# ----------------------------------------------------------------------------------------------------------------- the trade itself
def trade(close: list[float], high: list[float], m0: int, target: str, lot: int = LOT, m_exit: int = EXIT_M) -> dict | None:
    """Buy at close[m0] + slippage; sell at the first later minute that meets the target (on the close; or, for the limit fill, when the
    minute's high gets there), else at close[m_exit]. Returns paid, sold, the rupees after charges, the exit minute and the best multiple
    reached (minute closes) before the exit."""
    if close[m0] is None or close[m0] <= 0:
        return None
    paid = close[m0] + slip(close[m0])
    mult = None if target in ("first_profit", "hold") else float(target[:-1])

    def net(px: float) -> float:
        return (px - paid) * lot - charges(paid * lot, px * lot, orders=2)["total"]
    n0, n1 = net(0.0), net(paid)                       # the net is a straight line in the sale price: solve where it turns positive
    be = -n0 * paid / (n1 - n0) + 0.01 if n1 != n0 else paid

    best = 0.0
    out_c = out_l = None
    for m in range(m0 + 1, m_exit + 1):
        c, h = close[m], high[m]
        if c is None:
            continue
        bid = max(0.0, c - slip(c))
        best = max(best, bid / paid)
        goal = be if target == "first_profit" else (mult * paid if mult else None)
        hit = goal is not None and bid >= goal
        if out_l is None and goal is not None and h is not None and max(0.0, h - slip(h)) >= goal:
            out_l = (m, goal)
        if hit:
            out_c = (m, bid)
            break
    if out_c is None:
        c = next((close[m] for m in range(m_exit, m0, -1) if close[m] is not None), close[m0])
        out_c = (m_exit, max(0.0, c - slip(c)))
    if out_l is None or out_l[0] > out_c[0]:
        out_l = out_c
    return {"paid": round(paid, 2), "sold": round(out_c[1], 2), "net": round(net(out_c[1]), 2), "exit_m": out_c[0],
            "net_limit": round(net(out_l[1]), 2), "best_x": round(best, 2), "hit": out_c[0] < m_exit or target == "hold" and net(out_c[1]) > 0}


# ----------------------------------------------------------------------------------------------------------------- the filters
def context(spot: list[float], hi: list[float], lo: list[float], prev_close: float, m0: int) -> dict:
    s, o = spot[m0], spot[0]
    return {"spot": s, "open": o, "prev": prev_close, "day_pct": (s / prev_close - 1) * 100, "open_pct": (s / o - 1) * 100,
            "hour_pct": (s / spot[m0 - 60] - 1) * 100, "day_hi": max(hi[: m0 + 1]), "day_lo": min(lo[: m0 + 1]),
            "hour_range_pct": (max(hi[m0 - 60: m0 + 1]) - min(lo[m0 - 60: m0 + 1])) / s * 100}


def choose(filt: str, cx: dict, straddle: float | None = None, past_moves: list[float] | None = None) -> str | None:
    """Which side the filter takes at the entry minute ('call', 'put' or 'both'), or None for no trade."""
    up = 1 if cx["open_pct"] > 0 else -1 if cx["open_pct"] < 0 else 0
    side = {1: "call", -1: "put", 0: None}
    if filt == "every_expiry":
        return "all"
    if filt in ("rule_proxy", "rule_proxy_03"):
        need = 0.5 if filt == "rule_proxy" else 0.3
        d = 1 if cx["day_pct"] > 0 else -1
        return side[d] if abs(cx["day_pct"]) >= need and d * cx["hour_pct"] >= 0.15 else None
    if filt == "trend_open":
        return side[up] if abs(cx["open_pct"]) >= 0.5 else None
    if filt == "at_extreme":
        rng = (cx["day_hi"] - cx["day_lo"]) / cx["spot"] * 100
        if rng < 0.5:
            return None
        if cx["spot"] >= cx["day_hi"] * (1 - 0.001):
            return "call"
        if cx["spot"] <= cx["day_lo"] * (1 + 0.001):
            return "put"
        return None
    if filt == "coiled":
        return "both" if cx["hour_range_pct"] <= 0.25 else None
    if filt == "cheap_vs_past":
        if straddle is None or not past_moves or len(past_moves) < 10:
            return None
        med = sorted(past_moves)[len(past_moves) // 2] * cx["spot"]
        return "both" if straddle < med else None
    if filt == "big_day":
        return side[up] if (cx["day_hi"] - cx["day_lo"]) / cx["spot"] * 100 >= 1.0 else None
    raise ValueError(filt)


# ----------------------------------------------------------------------------------------------------------------- the data
class Archive:
    """Upstox expired NIFTY options, cached on disk."""

    def __init__(self, cache: Path, cached_only: bool = False):
        self.cache, self.cached_only, self.calls = cache, cached_only, 0
        self.token = os.environ.get("UPSTOX_TOKEN", "").strip() or "proxy"
        cache.mkdir(parents=True, exist_ok=True)

    def _get(self, url: str) -> dict:
        """Upstox allows about 2,000 calls per 30 minutes: on 'too many requests' wait (up to about 35 minutes in all), then go on."""
        waited = 0.0
        for k in range(60):
            req = urllib.request.Request(url, headers={"Accept": "application/json", "Authorization": f"Bearer {self.token}",
                                                          "User-Agent": "desk-research/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    self.calls += 1
                    return json.load(r)
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503, 504):
                    raise
                pause = min(60.0, 2 ** k) + random.random()
            except (urllib.error.URLError, TimeoutError):
                pause = min(30.0, 2 ** k)
            if waited > 2100:
                break
            if k == 6:
                print("  rate limit: waiting for Upstox's 30-minute window", flush=True)
            time.sleep(pause)
            waited += pause
        raise RuntimeError(f"gave up on {url}")

    def _cached(self, name: str, url: str):
        f = self.cache / name
        if f.exists():
            return json.load(gzip.open(f))
        if self.cached_only:
            return None
        d = self._get(url).get("data")
        f.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(f, "wt") as fh:
            json.dump(d, fh)
        return d

    def expiries(self) -> list[str]:
        q = urllib.parse.quote(UNDER)
        return self._cached("expiries.json.gz", f"{API}/expiries?instrument_key={q}") or []

    def contracts(self, expiry: str) -> list[dict]:
        q = urllib.parse.quote(UNDER)
        return self._cached(f"{expiry}/contracts.json.gz", f"{API}/option/contract?instrument_key={q}&expiry_date={expiry}") or []

    def candles(self, expiry: str, key: str, name: str) -> list | None:
        q = urllib.parse.quote(key)
        d = self._cached(f"{expiry}/{name}.json.gz", f"{API}/historical-candle/{q}/1minute/{expiry}/{expiry}")
        return (d or {}).get("candles") if d is not None else None


def minute_arrays(candles: list | None) -> tuple[list, list, list]:
    """close, high and volume per minute 09:15..15:29 (closes carried forward over minutes with no trade; None before the first trade)."""
    close, high, vol = [None] * 375, [None] * 375, [0] * 375
    for ts, o, h, l, c, v, *_ in candles or []:
        t = datetime.fromisoformat(ts)
        m = t.hour * 60 + t.minute - 555
        if 0 <= m < 375:
            close[m], high[m], vol[m] = float(c), float(h), int(v or 0)
    last = None
    for m in range(375):
        if close[m] is None:
            close[m] = last
        else:
            last = close[m]
    return close, high, vol


# ----------------------------------------------------------------------------------------------------------------- statistics
def stats(xs: list[float], cost: list[float] | None = None, seed: int = 7) -> dict | None:
    if not xs:
        return None
    w = [x for x in xs if x > 0]
    gl = -sum(x for x in xs if x <= 0)
    s = sorted(xs)
    out = {"trades": len(xs), "win_rate": round(100 * len(w) / len(xs), 1), "profit_factor": round(sum(w) / gl, 2) if gl else None,
           "avg_rs": round(sum(xs) / len(xs)), "net_rs": round(sum(xs)), "worst_rs": round(s[0]), "best_rs": round(s[-1]),
           "net_without_best3_rs": round(sum(s[:-3])) if len(s) > 3 else None,
           "avg_win_rs": round(sum(w) / len(w)) if w else None, "avg_loss_rs": round(-gl / (len(xs) - len(w))) if len(xs) > len(w) else None}
    if cost:
        out["avg_cost_rs"] = round(sum(cost) / len(cost))
    if len(xs) >= 8:
        rnd = random.Random(seed)
        means = sorted(sum(rnd.choice(xs) for _ in xs) / len(xs) for _ in range(2000))
        out["avg_rs_90pct_range"] = [round(means[100]), round(means[1899])]
    return out


# ----------------------------------------------------------------------------------------------------------------- the study
def strikes_for(close_by: dict, kind: str, atm: float, m0: int) -> dict:
    """pick name -> strike, for one side at one entry minute."""
    sgn = 1 if kind == "CE" else -1
    out = {}
    for d in DISTS:
        k = atm + sgn * d
        if (kind, k) in close_by and close_by[(kind, k)][0][m0]:
            out[str(d)] = k
    otm = [(k, close_by[(kd, k)][0][m0]) for (kd, k) in close_by if kd == kind and sgn * (k - atm) >= STEP and close_by[(kd, k)][0][m0]]
    for p in CHEAP:
        if otm:
            k, px = min(otm, key=lambda x: (abs(x[1] - p), -sgn * x[0]))
            if 0.4 * p <= px <= 2.0 * p:
                out[f"cheap_{int(p)}"] = k
    return out


def run(db_dir: str, cache: Path, cached_only: bool, lot: int = LOT) -> dict:
    t0 = time.time()
    days = load_days(db_dir)
    idx = {d: i for i, (d, _) in enumerate(days)}
    A = Archive(cache, cached_only)
    exps = [e for e in A.expiries() if e in idx and idx[e] > 0]
    missing = [e for e in A.expiries() if e not in idx]
    print(f"{len(exps)} expiry days with NIFTY minutes; {len(missing)} without: {missing}", flush=True)

    # 1. download what each day needs
    def need(e: str) -> list[tuple[str, float, str]]:
        a = days[idx[e]][1]
        atms = [round(a[m, 3] / STEP) * STEP for m in ENTRY.values()]
        cons = A.contracts(e)
        want = []
        for c in cons:
            k, kd = float(c["strike_price"]), c["instrument_type"]
            if (kd == "CE" and min(atms) - 100 <= k <= max(atms) + FETCH_SPAN) or (kd == "PE" and min(atms) - FETCH_SPAN <= k <= max(atms) + 100):
                if k % STEP == 0:
                    want.append((kd, k, c["instrument_key"]))
        return want

    jobs = {}
    for e in exps:
        jobs[e] = need(e)
    flat = [(e, kd, k, key) for e in exps for (kd, k, key) in jobs[e]]
    print(f"{len(flat)} option contracts to read", flush=True)

    def fetch(j):
        e, kd, k, key = j
        return (e, kd, k), A.candles(e, key, f"{kd}{int(k)}")
    got = {}
    with ThreadPoolExecutor(max_workers=2) as ex:
        for n, (kk, cd) in enumerate(ex.map(fetch, flat)):
            got[kk] = cd
            if n % 250 == 0:
                print(f"  {n}/{len(flat)} read, {A.calls} downloads", flush=True)

    # 2. every trade
    rows = []
    blasts = []
    past_moves = {t: [] for t in ENTRY}
    no_data = []
    for e in exps:
        a, prev = days[idx[e]][1], days[idx[e] - 1][1][-1, 3]
        spot, hi, lo = list(a[:, 3]), list(a[:, 1]), list(a[:, 2])
        by = {(kd, k): minute_arrays(got.get((e, kd, k))) for (kd, k, _) in jobs[e]}
        done: dict = {}

        def memo(kd, k, m0, tg):
            if (kd, k, m0, tg) not in done:
                done[(kd, k, m0, tg)] = trade(*by[(kd, k)][:2], m0, tg, lot)
            return done[(kd, k, m0, tg)]
        if not any(v[0][285] for v in by.values()):
            no_data.append(e)
            continue
        for t, m0 in ENTRY.items():
            cx = context(spot, hi, lo, prev, m0)
            atm = round(cx["spot"] / STEP) * STEP
            ce, pe = by.get(("CE", atm)), by.get(("PE", atm))
            straddle = (ce[0][m0] + pe[0][m0]) if ce and pe and ce[0][m0] and pe[0][m0] else None
            picks = {"CE": strikes_for(by, "CE", atm, m0), "PE": strikes_for(by, "PE", atm, m0)}
            trend = "call" if cx["open_pct"] > 0 else "put"
            for f in FILTERS:
                ch = choose(f, cx, straddle, past_moves[t])
                if ch is None:
                    continue
                sides = SIDES if ch == "all" else ("trend",) if ch in ("call", "put") else ("both",)
                for sd in sides:
                    legs = {"call": ["CE"], "put": ["PE"], "both": ["CE", "PE"],
                            "trend": ["CE" if (ch if ch in ("call", "put") else trend) == "call" else "PE"],
                            "fade": ["PE" if trend == "call" else "CE"]}[sd]
                    for pk in [str(d) for d in DISTS] + [f"cheap_{int(p)}" for p in CHEAP]:
                        if any(pk not in picks[lg] for lg in legs):
                            continue
                        for tg in TARGETS:
                            tr = [memo(lg, picks[lg][pk], m0, tg) for lg in legs]
                            if any(x is None for x in tr):
                                continue
                            rows.append({"day": e, "t": t, "filter": f, "side": sd, "pick": pk, "target": tg,
                                         "net": round(sum(x["net"] for x in tr), 2), "net_limit": round(sum(x["net_limit"] for x in tr), 2),
                                         "cost": round(sum(x["paid"] for x in tr) * lot, 2), "paid": round(sum(x["paid"] for x in tr), 2),
                                         "hit": all(x["hit"] for x in tr), "best_x": max(x["best_x"] for x in tr),
                                         "exit_m": max(x["exit_m"] for x in tr)})
            # how far each cheap option ran (the gamma blast), every expiry, both sides
            for kd in ("CE", "PE"):
                for pk, k in picks[kd].items():
                    tr = memo(kd, k, m0, "hold")
                    if tr:
                        blasts.append({"day": e, "t": t, "kind": kd, "pick": pk, "paid": tr["paid"], "best_x": tr["best_x"],
                                       "end_x": round(tr["sold"] / tr["paid"], 2), "trend_side": (kd == "CE") == (trend == "call")})
            # this day's move from the entry to 15:15 joins the record the LATER days compare with
            past_moves[t].append(abs(spot[EXIT_M] - cx["spot"]) / cx["spot"])

    # 3. tables
    used = sorted({r["day"] for r in rows})
    split = used[len(used) // 2]
    cells: dict = {}
    for r in rows:
        cells.setdefault((r["t"], r["filter"], r["side"], r["pick"], r["target"]), []).append(r)

    def cell_out(k, rs):
        s = stats([r["net"] for r in rs], [r["cost"] for r in rs])
        return {"time": k[0], "filter": k[1], "side": k[2], "pick": k[3], "target": k[4], **s,
                "hit_target_pct": round(100 * sum(r["hit"] for r in rs) / len(rs), 1),
                "avg_premium": round(sum(r["paid"] for r in rs) / len(rs), 2),
                "limit_fill": {"avg_rs": round(sum(r["net_limit"] for r in rs) / len(rs)),
                               "win_rate": round(100 * sum(r["net_limit"] > 0 for r in rs) / len(rs), 1)},
                "first_half": stats([r["net"] for r in rs if r["day"] < split]),
                "second_half": stats([r["net"] for r in rs if r["day"] >= split])}
    grid = [cell_out(k, v) for k, v in cells.items()]

    # the CEO's exact rule: 14:00, a cheap option, first profit or 15:15
    exact = [g for g in grid if g["time"] == "14:00" and g["target"] == "first_profit" and g["pick"] in ("cheap_5", "cheap_10", "cheap_20", "100", "150")]
    # walk forward: pick the best cells on the first half (min 15 trades there), see the second half
    elig = [g for g in grid if g["first_half"] and g["first_half"]["trades"] >= 15 and g["second_half"] and g["second_half"]["trades"] >= 10]
    wf = []
    for key in ("avg_rs", "profit_factor"):
        top = sorted(elig, key=lambda g: -(g["first_half"][key] or 0))[:10]
        wf.append({"ranked_by": key, "top10": [{k: g[k] for k in ("time", "filter", "side", "pick", "target")} | {"first_half": g["first_half"], "second_half": g["second_half"]} for g in top],
                   "second_half_net_rs": sum(g["second_half"]["net_rs"] for g in top),
                   "second_half_profitable": sum(g["second_half"]["net_rs"] > 0 for g in top)})
    both_halves = [g for g in elig if g["first_half"]["net_rs"] > 0 and g["second_half"]["net_rs"] > 0]

    def blast_tab(rs):
        n = len(rs)
        return {"options": n, "avg_paid": round(sum(r["paid"] for r in rs) / n, 2) if n else None,
                **{f"reached_{x}x_pct": round(100 * sum(r["best_x"] >= x for r in rs) / n, 1) if n else None for x in (1.25, 1.5, 2, 3, 5, 10)},
                "ended_below_20pct_of_paid_pct": round(100 * sum(r["end_x"] < 0.2 for r in rs) / n, 1) if n else None}
    bl = {}
    for t in ENTRY:
        for pk in [str(d) for d in DISTS] + [f"cheap_{int(p)}" for p in CHEAP]:
            rs = [b for b in blasts if b["t"] == t and b["pick"] == pk]
            if rs:
                bl[f"{t} {pk}"] = {"all": blast_tab(rs), "trend_side": blast_tab([b for b in rs if b["trend_side"]]),
                                   "against_trend": blast_tab([b for b in rs if not b["trend_side"]])}
    filt_days = {}
    for f in FILTERS:
        ds = sorted({r["day"] for r in rows if r["filter"] == f and r["t"] == "14:00"})
        filt_days[f] = {"days": len(ds), "of": len(used)}
    best_days = sorted({(r["day"], r["net"]) for r in rows if r["t"] == "14:00" and r["filter"] == "every_expiry" and r["side"] == "trend"
                        and r["pick"] == "cheap_10" and r["target"] == "hold"}, key=lambda x: -x[1])[:5]
    return {"generated": datetime.now(IST).isoformat(timespec="seconds"),
            "status": "VERIFIED_HISTORICAL: Upstox expired NIFTY weekly option 1-minute candles and NIFTY 1-minute candles",
            "period": [used[0], used[-1]] if used else None, "expiry_days": len(used), "expiry_days_without_option_data": no_data,
            "expiry_days_without_nifty_minutes": missing, "split_day": split, "lot": LOT, "exit_by": "15:15",
            "fills": "bought at the minute close + max(Rs 0.10, 0.3%), sold at a minute close - the same; targets checked on minute closes; "
                     "limit_fill = a resting sell at the target, filled at the target when the minute's high (less slippage) reaches it",
            "filters_days_at_14": filt_days, "the_ceo_rule": sorted(exact, key=lambda g: (g["filter"], g["side"], g["pick"])),
            "walk_forward": wf, "cells": len(grid), "cells_profitable_in_both_halves": len(both_halves),
            "cells_profitable_in_both_halves_list": sorted(both_halves, key=lambda g: -g["second_half"]["avg_rs"])[:25],
            "blast": bl, "biggest_days_cheap10_trend_hold": [{"day": d, "net_rs": n} for d, n in best_days],
            "grid": grid, "network_calls": A.calls, "seconds": round(time.time() - t0)}


def five_lots(F: dict) -> dict:
    """The same trades at 5 lots, in rupees per lot: brokerage is Rs 20 an order whatever the size, so 1 lot of a cheap option carries a
    heavy fixed cost."""
    keep = []
    for g in F["grid"]:
        if g["time"] == "14:00" and g["side"] in ("trend", "both") and g["pick"] in ("cheap_5", "cheap_10", "100") and g["target"] in ("first_profit", "1.5x", "2x", "hold"):
            keep.append({k: g[k] for k in ("time", "filter", "side", "pick", "target", "trades", "win_rate")}
                        | {"avg_rs_per_lot": round(g["avg_rs"] / 5), "net_rs_per_lot": round(g["net_rs"] / 5),
                           "first_half_net_per_lot": round(g["first_half"]["net_rs"] / 5) if g["first_half"] else None,
                           "second_half_net_per_lot": round(g["second_half"]["net_rs"] / 5) if g["second_half"] else None})
    return {"why": " ".join(five_lots.__doc__.split(": ", 1)[1].split()),
            "walk_forward_second_half_net_rs": {w["ranked_by"]: w["second_half_net_rs"] for w in F["walk_forward"]},
            "walk_forward_profitable_of_10": {w["ranked_by"]: w["second_half_profitable"] for w in F["walk_forward"]},
            "cells_profitable_in_both_halves": F["cells_profitable_in_both_halves"], "cells": F["cells"], "at_14": keep}


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    cache = Path(sys.argv[sys.argv.index("--cache") + 1]) if "--cache" in sys.argv else Path.home() / ".cache" / "expiry_options"
    R = run(args[0], cache, "--cached" in sys.argv)
    R["five_lots"] = five_lots(run(args[0], cache, True, lot=5 * LOT))
    OUT.write_text(json.dumps(R, separators=(",", ":")))
    print(f"wrote {OUT}: {R['expiry_days']} expiry days, {R['cells']} cells, {R['network_calls']} downloads, {R['seconds']}s")

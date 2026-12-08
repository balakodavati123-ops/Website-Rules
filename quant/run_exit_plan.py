"""When to sell a bought NIFTY option: the best exit plan for each situation, and the odds of each exit price, on real option prices.

Data: Upstox expired NIFTY weekly option 1-minute candles (open, high, low, close; cached in quant/data/cache, each contract's last
two weeks) and NIFTY 1-minute candles, every weekly expiry from Oct 2024 to Dec 2026.

Entries (the way the options are actually bought): on each of the last five sessions before an expiry (5 = four sessions before expiry day,
1 = expiry day itself), at 09:30, 11:30 and 13:30, buy one lot of a call or a put at 7 strikes: 200 and 100 points in the money, at the
money, and 100 to 400 points out of the money. Each is followed minute by minute to the settlement (expiry day, NIFTY's mean 15:00-15:29).

Exit plans compared (420 of them), each a combination of
  target       sell when the price trades 30% / 50% / 75% / 100% / 150% / 200% above the buy price (a resting limit order), or none
  stop         sell when it trades 30% / 40% / 50% / 70% below (fills at the stop or worse, minus slippage), or none
  time stop    out by 15:15 the same day / the next session / the session before expiry day, or hold to settlement
  protection   none; or once up 50%, move the stop to the buy price; or once up 50%, sell if it falls 25% from its best close
A stop and a target in the same minute count as the stop (the worse case). Buy and market sells pay slippage (0.3%, at least Rs 0.10);
full charges per lot of 65; STT of 0.125% on the value of an option that settles in the money.

Choosing a plan honestly: the best plan per situation (sessions left x strike distance) is picked on the first half of the expiries
(Oct 2024 - Oct 2025) and then shown on the second half (Oct 2025 - Dec 2026). A plan that only worked in the half it was picked from
is not a plan.

Plans tested whole (PLANS): the state-based "desk plan" the live alerts follow (stop 40% below; at 15:15 on the session before expiry
day sell if out of the money; bought on expiry day: stop 30%, take +30%, out by 15:15) and six variants of it, on both halves.
Result (Dec 2026 run): the desk plan beat holding to expiry in all 16 situations on both halves; a fixed target or a stop moved to cost
made it worse; no plan made random option buys profitable (averages near 0 to -2%): the exit limits the loss, the entry has to bring the edge.

Odds table (what the live exit alerts read): for every state an option can be in (sessions left to expiry, morning or afternoon, how far
in or out of the money), from that moment: the chance it trades 20% ... 300% higher before expiry, the chance it halves before it gains
50%, the chance it expires worthless, and what holding to expiry returned on average. Your buy price does not change what the option
does next, so the live plan reads the odds from the option's state now.

Usage: python quant/run_exit_plan.py [--fetch]    (default: cached data only; --fetch allows Upstox downloads for missing contracts)
       EXIT_DUMP=/path/x.pkl also saves the raw per-rule totals for exploration.
Writes quant/results/exit_plan.json and docs/models/exit_model.json. Research only; nothing here places an order.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from src.backtest.straddle_engine import Backtester, Config, _minute     # noqa: E402
from src.data.upstox_client import IST, UpstoxClient                      # noqa: E402

LOT, STEP = 65, 50
TIMES = ("09:30", "11:30", "13:30")
DISTS = (-200, -100, 0, 100, 200, 300, 400)          # out of the money in points (negative: in the money)
TARGETS = (None, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0)
STOPS = (None, -0.3, -0.4, -0.5, -0.7)
TSTOPS = ("day0", "day1", "pre_expiry", "settle")
GUARDS = ("none", "breakeven", "trail")
RULES = [(t, s, x, g) for t in range(len(TARGETS)) for s in range(len(STOPS)) for x in range(len(TSTOPS)) for g in range(len(GUARDS))]
RT, RS, RX, RG = (np.array([r[i] for r in RULES]) for i in range(4))
UPS = (0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0)
DOWNS = (0.2, 0.3, 0.4, 0.5, 0.7)
# The state-based plans the live alerts can follow (tested whole, as one rule each)
PLANS = {
    "desk plan": {"stop": -0.4, "be": False, "target": None, "time": "otm"},
    "desk plan + stop to cost after +50%": {"stop": -0.4, "be": True, "target": None, "time": "otm"},
    "desk plan + sell at +100%": {"stop": -0.4, "be": False, "target": 1.0, "time": "otm"},
    "desk plan, stop -30%": {"stop": -0.3, "be": False, "target": None, "time": "otm"},
    "desk plan, time stop only if losing": {"stop": -0.4, "be": False, "target": None, "time": "otm_losing"},
    "desk plan, always out before expiry day": {"stop": -0.4, "be": False, "target": None, "time": "always"},
    "stop -40% only (no time stop)": {"stop": -0.4, "be": False, "target": None, "time": "never"},
    "hold to expiry": {"stop": None, "be": False, "target": None, "time": "never", "expiry_day": False},
}
PLAN_TXT = ("Stop 40% below the buy price. No fixed target while 3 or more sessions are left. At 15:15 on the session before expiry day, "
            "sell if the option is out of the money then; keep an in-the-money one to expiry with the stop. Bought on expiry day itself: "
            "stop 30% below, sell at +30%, out by 15:15.")
SPLIT = date(2025, 10, 15)
TSTOP_TXT = {"day0": "out by 15:15 the same day", "day1": "out by 15:15 the next session", "pre_expiry": "out by 15:15 the session before expiry day",
             "settle": "held to expiry"}
GUARD_TXT = {"none": "", "breakeven": "once up 50%, stop moves to the buy price", "trail": "once up 50%, sell on a 25% drop from its best close"}


def slip(px):
    return np.maximum(0.10, 0.003 * px)


def rule_name(i: int) -> str:
    t, s, x, g = RULES[i]
    parts = [f"target +{TARGETS[t] * 100:.0f}%" if TARGETS[t] else "no target", f"stop {STOPS[s] * 100:.0f}%" if STOPS[s] else "no stop", TSTOP_TXT[TSTOPS[x]]]
    if GUARDS[g] != "none":
        parts.append(GUARD_TXT[GUARDS[g]])
    return ", ".join(parts)


def money_bucket(otm: float) -> str:
    return ("ITM 150+" if otm <= -150 else "ITM 50-150" if otm <= -50 else "ATM" if otm < 50 else "OTM 50-150" if otm < 150 else
            "OTM 150-250" if otm < 250 else "OTM 250-350" if otm < 350 else "OTM 350+")


def dist_bucket(d: int) -> str:
    return "ITM" if d < 0 else "ATM" if d == 0 else "OTM 100" if d == 100 else "OTM 200+"


def left_bucket(n: int) -> str:
    return "expiry day" if n == 1 else "2 sessions" if n == 2 else "3 sessions" if n == 3 else "4-5 sessions"


def charges_vec(buy: float, sell: np.ndarray, settled: np.ndarray) -> np.ndarray:
    """Per-lot charges: brokerage Rs 20 an order, exchange and SEBI fees, STT (0.1% of a sale, 0.125% of an in-the-money settlement), stamp, GST."""
    b, s = buy * LOT, sell * LOT
    orders = np.where(settled, 1, 2)
    brok = 20.0 * orders
    txn = 0.0003503 * (b + np.where(settled, 0, s))
    sebi = 0.000001 * (b + s)
    stt = np.where(settled, 0.00125 * s, 0.001 * s)
    return brok + txn + sebi + stt + 0.00003 * b + 0.18 * (brok + txn + sebi)


def first(mask: np.ndarray) -> int:
    i = int(np.argmax(mask)) if mask.size else 0
    return i if mask.size and mask[i] else 10 ** 9


def simulate(p0: float, hi, lo, cl, sess, mins, last_sess: int, settle_px: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exit price, exit kind (0 stop, 1 guard, 2 target, 3 time) and settled flag for all 420 rules on one path."""
    n = len(cl)
    END = n                                                             # index n means "settlement"
    tgt_i = np.array([first(hi >= p0 * (1 + t)) if t else 10 ** 9 for t in TARGETS])
    tgt_f = np.array([p0 * (1 + t) if t else 0.0 for t in TARGETS])
    stp_i = np.array([first(lo <= p0 * (1 + s)) if s else 10 ** 9 for s in STOPS])
    stp_f = np.array([(min(p0 * (1 + s), cl[i]) - max(0.10, 0.003 * cl[i])) if s and i < n else 0.0 for s, i in zip(STOPS, stp_i)])
    t15 = mins >= 15 * 60 + 15
    pre = last_sess - 1
    tx = []
    for x in TSTOPS:
        if x == "settle" or (x == "pre_expiry" and pre < 0) or (x == "day1" and last_sess < 1):
            tx.append(END)
        else:
            k = 0 if x == "day0" else 1 if x == "day1" else pre
            i = first((sess == k) & t15)
            tx.append(i if i < n else END)
    tim_i = np.array(tx)
    tim_f = np.array([cl[i] - max(0.10, 0.003 * cl[i]) if i < n else settle_px for i in tim_i])
    act = first(hi >= p0 * 1.5)
    gi, gf = [10 ** 9], [0.0]
    if act < n:
        j = act + 1 + first(lo[act + 1:] <= p0)
        gi.append(j if j < n else 10 ** 9)
        gf.append(min(p0, cl[j]) - max(0.10, 0.003 * cl[j]) if j < n else 0.0)
        pk = np.maximum.accumulate(cl[act:])
        k = first(cl[act + 1:] <= 0.75 * pk[1:])
        j2 = act + 1 + k if k < 10 ** 9 else 10 ** 9
        gi.append(j2 if j2 < n else 10 ** 9)
        gf.append(cl[j2] - max(0.10, 0.003 * cl[j2]) if j2 < n else 0.0)
    else:
        gi += [10 ** 9, 10 ** 9]
        gf += [0.0, 0.0]
    gi, gf = np.array(gi), np.array(gf)
    idx = np.stack([stp_i[RS], gi[RG], tgt_i[RT], tim_i[RX]])
    fil = np.stack([stp_f[RS], gf[RG], tgt_f[RT], tim_f[RX]])
    kind = np.argmin(idx, axis=0)
    px = np.maximum(0.0, fil[kind, np.arange(len(RULES))])
    settled = (kind == 3) & (tim_i[RX] == END)
    return px, kind, settled


def plan_exit(p0: float, hi, lo, cl, ss, mm, last_sess: int, settle_px: float, otm_pre: bool, pl: dict) -> tuple[float, bool]:
    """Exit price and settled flag for one state-based plan on one path (see PLANS). otm_pre: the strike was out of the money at
    15:14 on the session before expiry day (known at that minute, so no look-ahead)."""
    n = len(cl)
    sl = lambda i: max(0.10, 0.003 * cl[i])                          # noqa: E731
    if last_sess == 0 and pl.get("expiry_day", True):                # bought on expiry day: stop -30%, take +30%, out by 15:15
        i_s, i_t, i_x = first(lo <= p0 * 0.7), first(hi >= p0 * 1.3), first(mm >= 15 * 60 + 15)
        j = min(i_s, i_t, i_x)
        if j >= n:
            return settle_px, True
        if j == i_s:
            return max(0.0, min(p0 * 0.7, cl[j]) - sl(j)), False
        if j == i_t:
            return p0 * 1.3, False
        return max(0.0, cl[j] - sl(j)), False
    cand = []                                                        # (index, fill price)
    if pl["stop"]:
        i = first(lo <= p0 * (1 + pl["stop"]))
        if i < n:
            cand.append((i, max(0.0, min(p0 * (1 + pl["stop"]), cl[i]) - sl(i))))
    if pl["target"]:
        i = first(hi >= p0 * (1 + pl["target"]))
        if i < n:
            cand.append((i + 0.5, p0 * (1 + pl["target"])))          # a stop in the same minute counts first
    if pl["be"]:
        a = first(hi >= p0 * 1.5)
        if a < n:
            i = a + 1 + first(lo[a + 1:] <= p0)
            if i < n:
                cand.append((i + 0.25, max(0.0, min(p0, cl[i]) - sl(i))))
    if pl["time"] != "never" and (pl["time"] == "always" or otm_pre):
        i = first((ss == last_sess - 1) & (mm >= 15 * 60 + 15))
        if i < n and (pl["time"] != "otm_losing" or cl[i] < p0):
            cand.append((i + 0.75, max(0.0, cl[i] - sl(i))))
    if not cand:
        return settle_px, True
    return min(cand)[1], False


class Acc:
    """Running totals for every rule in one bucket."""
    def __init__(self):
        R = len(RULES)
        self.n = 0
        self.sm, self.srs, self.win, self.gw, self.gl = (np.zeros(R) for _ in range(5))
        self.worst = np.full(R, 1e18)
        self.kinds = np.zeros((4, R))

    def add(self, m, rs, kind):
        self.n += 1
        self.sm += m
        self.srs += rs
        self.win += rs > 0
        self.gw += np.maximum(rs, 0)
        self.gl += np.minimum(rs, 0)
        self.worst = np.minimum(self.worst, rs)
        self.kinds[kind, np.arange(len(RULES))] += 1

    def merge(self, o: "Acc"):
        self.n += o.n
        for a in ("sm", "srs", "win", "gw", "gl", "kinds"):
            setattr(self, a, getattr(self, a) + getattr(o, a))
        self.worst = np.minimum(self.worst, o.worst)

    def row(self, i: int) -> dict:
        if not self.n:
            return {}
        return {"trades": self.n, "avg_return_pct": round(self.sm[i] / self.n * 100, 1), "avg_rs": round(self.srs[i] / self.n), "win_rate": round(self.win[i] / self.n * 100, 1),
                "profit_factor": round(self.gw[i] / -self.gl[i], 2) if self.gl[i] < 0 else None, "worst_rs": round(self.worst[i]),
                "exits": {k: round(self.kinds[j, i] / self.n * 100) for j, k in enumerate(("stop", "protection", "target", "time"))}}


def main() -> None:
    t0 = time.time()
    c = UpstoxClient(min_interval=0.3)
    if "--fetch" not in sys.argv:
        _get = c.get

        def _cached(url, cacheable=True):
            if cacheable and not (c.cache / (hashlib.sha1(url.encode()).hexdigest() + ".json.gz")).exists():
                raise RuntimeError("not cached (offline run)")
            return _get(url, cacheable)
        c.get = _cached
    bt = Backtester(c, Config(start=date(2024, 10, 1), end=datetime.now(IST).date()), log=lambda *a: None)
    bt.load()
    trading = sorted(d for d in bt.n1)

    def spot(d: date, t: str) -> float | None:
        bars = bt.n1.get(d) or {}
        for k in range(1, 16):
            b = bars.get(_minute(t, -k))
            if b:
                return b[0]
        return None

    def settlement(d: date) -> float | None:
        bars = bt.n1.get(d) or {}
        xs = [bars[_minute("15:00", j)][0] for j in range(30) if _minute("15:00", j) in bars]
        return sum(xs) / len(xs) if len(xs) >= 20 else None

    acc: dict = defaultdict(Acc)                     # (left bucket, dist bucket, kind, half) -> Acc
    sacc: dict = defaultdict(Acc)                    # (sessions left, time bucket, money bucket, half) -> Acc
    odds: dict = defaultdict(lambda: {"n": 0, "up": np.zeros(len(UPS)), "down": np.zeros(len(DOWNS)), "ub": np.zeros((len(UPS), len(DOWNS))),
                                      "half_first": 0, "zero": 0, "above": 0, "final": [], "maxup": []})
    pacc: dict = defaultdict(list)                   # (left bucket, dist bucket, half, plan) -> [(return, rupees)]
    used, missing, n_exp = 0, 0, 0
    for e in sorted(bt.expiries):
        ed = date.fromisoformat(e)
        days = [d for d in trading if d <= ed][-5:]
        st = settlement(ed)
        if len(days) < 5 or days[-1] != ed or not st:
            continue
        try:
            meta = {(int(float(x.get("strike_price") or 0)), x.get("instrument_type")): x for x in c.expired_contracts(e)}
        except RuntimeError:
            continue
        n_exp += 1
        half = "first" if ed < SPLIT else "second"
        series: dict = {}

        def path(k: int, kind: str):
            if (k, kind) not in series:
                m, out = meta.get((k, kind)), None
                if m:
                    try:
                        cs = [cd for cd in c.expired_candles(m["instrument_key"], "1minute", ed - timedelta(days=13), ed)
                              if cd.ts.date() in days and "09:15" <= cd.ts.strftime("%H:%M") <= "15:29"]
                        if cs:
                            cs.sort(key=lambda cd: cd.ts)
                            out = {"day": np.array([days.index(cd.ts.date()) for cd in cs]), "mins": np.array([cd.ts.hour * 60 + cd.ts.minute for cd in cs]),
                                   "hi": np.array([cd.high for cd in cs], float), "lo": np.array([cd.low for cd in cs], float), "cl": np.array([cd.close for cd in cs], float)}
                    except RuntimeError:
                        out = None
                series[(k, kind)] = out
            return series[(k, kind)]

        S_pre = spot(days[3], "15:15")
        for di, d in enumerate(days):
            n_left = 5 - di
            for t in TIMES:
                S = spot(d, t)
                if not S:
                    continue
                atm = round(S / STEP) * STEP
                tm = int(t[:2]) * 60 + int(t[3:])
                for kind in ("CE", "PE"):
                    for dist in DISTS:
                        k = atm + dist if kind == "CE" else atm - dist
                        p = path(k, kind)
                        if not p:
                            missing += 1
                            continue
                        before = np.nonzero((p["day"] == di) & (p["mins"] < tm) & (p["mins"] >= tm - 6))[0]
                        after = np.nonzero((p["day"] > di) | ((p["day"] == di) & (p["mins"] >= tm)))[0]
                        if not before.size or not after.size:
                            missing += 1
                            continue
                        px = float(p["cl"][before[-1]])
                        if px < 1.0:
                            continue
                        p0 = px + max(0.10, 0.003 * px)
                        a = after[0]
                        hi, lo, cl, ss, mm = p["hi"][a:], p["lo"][a:], p["cl"][a:], p["day"][a:] - di, p["mins"][a:]
                        intr = max(0.0, st - k) if kind == "CE" else max(0.0, k - st)
                        ex, ek, settled = simulate(p0, hi, lo, cl, ss, mm, 4 - di, intr)
                        m = ex / p0 - 1
                        rs = (ex - p0) * LOT - charges_vec(p0, ex, settled)
                        acc[(left_bucket(n_left), dist_bucket(dist), kind, half)].add(m, rs, ek)
                        otm_pre = bool(S_pre) and ((k > S_pre) if kind == "CE" else (k < S_pre))
                        for nm, pl in PLANS.items():
                            pe, pset = plan_exit(p0, hi, lo, cl, ss, mm, 4 - di, intr, otm_pre, pl)
                            prs = (pe - p0) * LOT - float(charges_vec(p0, np.array([pe]), np.array([pset]))[0])
                            pacc[(left_bucket(n_left), dist_bucket(dist), half, nm)].append((pe / p0 - 1, prs))
                        otm = (k - S) if kind == "CE" else (S - k)
                        sk = (n_left, "morning" if t < "12:00" else "afternoon", money_bucket(otm))
                        sacc[sk + (half,)].add(m, rs, ek)
                        o = odds[sk]
                        o["n"] += 1
                        mx = float(hi.max()) / px
                        o["up"] += np.array([mx >= 1 + u for u in UPS])
                        o["down"] += np.array([float(lo.min()) <= px * (1 - dd) for dd in DOWNS])
                        iu = [first(hi >= px * (1 + u)) for u in UPS]
                        idn = [first(lo <= px * (1 - dd)) for dd in DOWNS]
                        o["ub"] += np.array([[a_ < b_ for b_ in idn] for a_ in iu])   # up first; same minute counts as down
                        i50, h50 = first(hi >= px * 1.5), first(lo <= px * 0.5)
                        o["half_first"] += h50 < i50
                        o["zero"] += intr <= 0.05 * px
                        o["above"] += intr > px
                        o["final"].append(intr / px)
                        o["maxup"].append(mx)
                        used += 1
        print(f"{e}: {used} entries so far ({time.time() - t0:.0f}s)", flush=True)

    def pool(keys, src):
        a = Acc()
        for kk in keys:
            if kk in src:
                a.merge(src[kk])
        return a

    if os.environ.get("EXIT_DUMP"):
        import pickle
        pickle.dump({"acc": {k: (v.n, v.sm, v.srs, v.win, v.gw, v.gl) for k, v in acc.items()},
                     "sacc": {k: (v.n, v.sm, v.srs, v.win, v.gw, v.gl) for k, v in sacc.items()}, "rules": RULES}, open(os.environ["EXIT_DUMP"], "wb"))
    LB = ["expiry day", "2 sessions", "3 sessions", "4-5 sessions"]
    DB = ["ITM", "ATM", "OTM 100", "OTM 200+"]
    keys = list(acc)
    HOLD = RULES.index((0, 0, 3, 0))
    DEF = RULES.index((TARGETS.index(0.5), STOPS.index(-0.4), TSTOPS.index("pre_expiry"), 0))
    best, table = {}, []
    for lb in LB:
        for db in DB:
            f1 = pool([k for k in keys if k[0] == lb and k[1] == db and k[3] == "first"], acc)
            f2 = pool([k for k in keys if k[0] == lb and k[1] == db and k[3] == "second"], acc)
            if f1.n < 100 or f2.n < 100:
                continue
            avg1 = f1.sm / f1.n
            pick = int(np.argmax(avg1))
            avg2 = f2.sm / f2.n
            rank2 = int((avg2 > avg2[pick]).sum()) + 1
            row = {"sessions_left": lb, "strike": db, "best_on_first_half": rule_name(pick), "rule": list(RULES[pick]),
                   "first_half": f1.row(pick), "second_half": f2.row(pick), "second_half_rank": rank2, "of": len(RULES),
                   "hold_to_expiry": {"first_half": f1.row(HOLD), "second_half": f2.row(HOLD)},
                   "desk_default": {"first_half": f1.row(DEF), "second_half": f2.row(DEF)},
                   "best_on_second_half": rule_name(int(np.argmax(avg2))), "best_second_half_avg_pct": round(float(avg2.max()) * 100, 1)}
            table.append(row)
            best[f"{lb}|{db}"] = {"rule": list(RULES[pick]), "text": rule_name(pick), "held_up": bool(avg2[pick] > avg2[HOLD] and rank2 <= 60),
                                  "test_avg_pct": round(float(avg2[pick]) * 100, 1), "test_win_rate": f2.row(pick)["win_rate"],
                                  "hold_test_avg_pct": round(float(avg2[HOLD]) * 100, 1)}
    allA = pool(keys, acc)
    allavg = allA.sm / allA.n
    top = [{"rule": rule_name(int(i)), **allA.row(int(i))} for i in np.argsort(-allavg)[:12]]
    fam = {}
    for nm, pred in (("hold to expiry", lambda r: r == (0, 0, 3, 0)), ("stop only", lambda r: r[0] == 0 and r[1] and r[3] == 0 and r[2] == 3),
                     ("target only", lambda r: r[0] and r[1] == 0 and r[3] == 0 and r[2] == 3),
                     ("time stop: out before expiry day", lambda r: r[0] == 0 and r[1] == 0 and r[3] == 0 and r[2] == 2),
                     ("time stop: out the next session", lambda r: r[0] == 0 and r[1] == 0 and r[3] == 0 and r[2] == 1)):
        idx = [i for i, r in enumerate(RULES) if pred(r)]
        j = max(idx, key=lambda i: allavg[i])
        fam[nm] = {"best": rule_name(j), **allA.row(j)}
    # the odds table
    otab = {}
    for (nl, tb, mb), o in odds.items():
        if o["n"] < 60:
            continue
        fin = np.array(o["final"])
        otab[f"{nl}|{tb}|{mb}"] = {"sessions_left": nl, "time": tb, "money": mb, "n": o["n"],
                                   "touch_up_pct": {f"{int(u * 100)}": round(float(o["up"][i] / o["n"] * 100), 1) for i, u in enumerate(UPS)},
                                   "halves_before_up50_pct": round(o["half_first"] / o["n"] * 100, 1), "expires_worthless_pct": round(o["zero"] / o["n"] * 100, 1),
                                   "settles_above_now_pct": round(o["above"] / o["n"] * 100, 1), "hold_avg_pct": round((float(fin.mean()) - 1) * 100, 1),
                                   "hold_median_pct": round((float(np.median(fin)) - 1) * 100, 1), "median_best_pct": round((float(np.median(o["maxup"])) - 1) * 100, 1),
                                   "touch_down_pct": {f"{int(dd * 100)}": round(float(o["down"][i] / o["n"] * 100), 1) for i, dd in enumerate(DOWNS)},
                                   "up_before_down_pct": {f"{int(u * 100)}": {f"{int(dd * 100)}": round(float(o["ub"][i, j] / o["n"] * 100), 1) for j, dd in enumerate(DOWNS)}
                                                          for i, u in enumerate(UPS)}}
    # best target per state: sell at +k if it trades there, otherwise out at the time stop (expiry day: settlement); no price stop
    for key, row in otab.items():
        nl, tb, mb = key.split("|")
        a1, a2 = sacc.get((int(nl), tb, mb, "first")), sacc.get((int(nl), tb, mb, "second"))
        if not a1 or not a2 or a1.n < 30 or a2.n < 30:
            continue
        x = TSTOPS.index("settle" if int(nl) == 1 else "pre_expiry")
        cand = [RULES.index((ti, 0, x, 0)) for ti in range(len(TARGETS))]
        A = Acc()
        A.merge(a1)
        A.merge(a2)
        bi = max(cand, key=lambda i: A.sm[i])
        b1 = max(cand, key=lambda i: a1.sm[i])
        row["best_target"] = {"target_pct": int(TARGETS[RULES[bi][0]] * 100) if TARGETS[RULES[bi][0]] else None, "avg_pct": round(A.sm[bi] / A.n * 100, 1),
                              "time_stop": TSTOPS[x], "same_on_both_halves": RULES[b1][0] == RULES[max(cand, key=lambda i: a2.sm[i])][0],
                              "by_target": {str(int(TARGETS[RULES[i][0]] * 100) if TARGETS[RULES[i][0]] else "none"): round(A.sm[i] / A.n * 100, 1) for i in cand}}
    # the state-based plans, tested whole on both halves
    def pstats(rows):
        if not rows:
            return {}
        a = np.array(rows)
        g, lss = a[:, 1][a[:, 1] > 0].sum(), -a[:, 1][a[:, 1] < 0].sum()
        return {"trades": len(a), "avg_return_pct": round(float(a[:, 0].mean()) * 100, 1), "avg_rs": round(float(a[:, 1].mean())),
                "win_rate": round(float((a[:, 1] > 0).mean()) * 100, 1), "profit_factor": round(float(g / lss), 2) if lss else None,
                "worst_rs": round(float(a[:, 1].min()))}
    plans = {"text": PLAN_TXT, "overall": {}, "by_situation": []}
    for nm in PLANS:
        plans["overall"][nm] = {h: pstats([x for k, v in pacc.items() if k[3] == nm and k[2] == h for x in v]) for h in ("first", "second")}
    for lb in LB:
        for db in DB:
            row = {"sessions_left": lb, "strike": db}
            for nm in PLANS:
                row[nm] = {h: pstats(pacc.get((lb, db, h, nm), [])) for h in ("first", "second")}
            plans["by_situation"].append(row)
    res = {"generated": datetime.now(IST).strftime("%Y-%m-%dT%H:%M"), "expiries": n_exp, "entries": used, "missing_contracts": missing,
           "period": f"{min(bt.expiries)} to {max(bt.expiries)}", "split": SPLIT.isoformat(), "lot": LOT, "rules_tested": len(RULES),
           "status": "VERIFIED_HISTORICAL: Upstox expired NIFTY weekly option 1-minute candles (cached), NIFTY 1-minute candles",
           "by_situation": table, "top_overall": top, "families": fam, "plans": plans, "odds": otab, "seconds": round(time.time() - t0)}
    (ROOT / "quant/results/exit_plan.json").write_text(json.dumps(res, indent=1))
    model = {k: res[k] for k in ("generated", "expiries", "entries", "period", "split", "lot", "rules_tested", "families")}
    model["targets"], model["stops"], model["time_stops"], model["guards"] = TARGETS, STOPS, TSTOPS, GUARDS
    model["best"], model["odds"], model["plans"], model["ups"], model["downs"] = best, otab, plans, UPS, DOWNS
    model["by_situation"] = [{k: r[k] for k in ("sessions_left", "strike", "best_on_first_half", "first_half", "second_half", "second_half_rank", "hold_to_expiry", "desk_default")} for r in table]
    (ROOT / "docs/models/exit_model.json").write_text(json.dumps(model, indent=1))
    print(f"{n_exp} expiries, {used} entries, {missing} missing, {time.time() - t0:.0f}s")
    for r in table:
        print(f"{r['sessions_left']:12s} {r['strike']:8s} | {r['best_on_first_half'][:95]:95s} | test avg {r['second_half'].get('avg_return_pct')}% win {r['second_half'].get('win_rate')}% "
              f"rank {r['second_half_rank']} | hold {r['hold_to_expiry']['second_half'].get('avg_return_pct')}% | default {r['desk_default']['second_half'].get('avg_return_pct')}%")
    print(json.dumps(fam, indent=0)[:2000])
    for nm, v in plans["overall"].items():
        print(f"{nm:42s} first {v['first'].get('avg_return_pct')}% Rs {v['first'].get('avg_rs')} | second {v['second'].get('avg_return_pct')}% Rs {v['second'].get('avg_rs')}"
              f" win {v['second'].get('win_rate')}% pf {v['second'].get('profit_factor')}")
    for row in plans["by_situation"]:
        print(f"{row['sessions_left']:12s} {row['strike']:8s} " + " | ".join(f"{nm[:14]} {row[nm]['first'].get('avg_return_pct')}/{row[nm]['second'].get('avg_return_pct')}" for nm in PLANS))


if __name__ == "__main__":
    main()

"""The 2-hour call (backend/trend_call.py), tested on real NIFTY option prices, January 2021 to December 2026, with the live code itself.

Data (public, Hugging Face; raw files are not stored in this repository):
  a) options 2021-2022        artist-23/nifty-options-data, weekly ATM +-10 strikes, one-minute price, volume, open interest
  b) options Dec 2022-Jul 2026 thetrademarkk/india-index-options-1m (CC BY-NC 4.0, educational use), one file per expiry
  c) options Jul-Dec 2026     deep776/FYERS_NSE_NIFTY50_INDEX (index and options) and manishbaliii/nifty-options-data
  d) NIFTY                    the desk's own one-minute history; Oct 2020-Dec 2021 from BharathPESU/nifty50-1min-data
  e) the 50 stocks            as quant/run_rule_replay.py (from 2023: your breadth-and-flow rule can be replayed only then)

How it was found, in this order:
  1. price score alone on NIFTY 2015-2025 (no options): the day's move tends to go on for 2-3 hours from about 11:00, in every year; entries
     before 11:00 are a coin flip
  2. option money added and the exit picked from 432 variants, on Jan 2021-Jun 2025 only
  3. the rule was written down, then Jul 2025-Dec 2026 opened once: that is "sealed" below, the honest number
  4. after that, the splits: your rule agreeing, days to expiry. They are the reason for the BUY filter, and were seen on all the years

Costs: half a spread of 0.12% + Rs 0.10 each way (measured on 21 live chain snapshots), Rs 20 an order, STT 0.15% on the sale, exchange,
SEBI, stamp, GST. In one minute after the reading; the exit looks at each minute's close, as the engine does.

    python quant/run_trend_call.py <nifty db dir> <d csv> <a dir> <b dir> <c fyers dir> <c manish parquet> <stock npz dir> [cache pickle]"""
from __future__ import annotations

import glob
import json
import os
import pickle
import re
import sys
from datetime import date, timedelta
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "quant"), str(ROOT / "backend")]
import quantum as QM                     # noqa: E402
import run_rule_replay as RR             # noqa: E402
import trend_call as T                   # noqa: E402
from run_open_close import load_days     # noqa: E402

SEALED, LOT = "2025-07-01", 65
OUT, PAGE = ROOT / "quant" / "results" / "trend_call.json", ROOT / "docs" / "models" / "trend_call.json"
DAY: dict = {}
OPT: dict = {}
STK: dict = {}


# ------------------------------------------------------------------------------------------------------------------------ the data
def _minute(ts):
    """Epoch seconds that already carry IST clock time -> (day, minute from 09:15)."""
    return pd.to_datetime(ts // 86400, unit="D").dt.strftime("%Y-%m-%d"), (ts % 86400) // 60 - 555


def _pack(m, close, vol, oi, base, traded):
    """One contract's day as (price, volume, open interest, yesterday's last OI, minutes since its last trade), 375 minutes each."""
    c, v, o, fr = np.full(375, np.nan, "f4"), np.zeros(375, "f4"), np.full(375, np.nan, "f4"), np.zeros(375, bool)
    c[m], v[m], oi = close, vol, np.asarray(oi, float)
    ok = oi > 0
    o[m[ok]] = oi[ok]
    fr[m[traded]] = True
    i = np.arange(375)
    return (pd.Series(c).ffill().to_numpy("f4"), v, pd.Series(o).ffill().to_numpy("f4"), np.float32(base), (i - np.maximum.accumulate(np.where(fr, i, -999))).astype("i2"))


def _nifty(db: str, csv: str) -> dict:
    a = pd.read_csv(csv)
    a = a[(a.date >= "2020-10-01") & (a.date < "2022-01-03")]
    t = pd.to_datetime(a.date)
    a = a.assign(d=t.dt.strftime("%Y-%m-%d"), m=t.dt.hour * 60 + t.dt.minute - 555)
    a = a[(a.m >= 0) & (a.m < 375) & (a.close > 0)]
    out = {d: g.drop_duplicates("m").set_index("m")[["open", "high", "low", "close"]].reindex(range(375)).ffill().bfill().to_numpy()
           for d, g in a.groupby("d") if len(g) >= 360}
    out.update(dict(load_days(db)))
    return out


def _old_half(a) -> dict:
    """2021-2022: the weekly contract only; expiry is Thursday, or the session before it when Thursday is a holiday."""
    folder, lo, hi, sessions = a
    import pyarrow.parquet as pq
    rows = []
    for f in glob.glob(folder + "/*.parquet"):
        t = pq.read_table(f, columns=["timestamp", "close", "volume", "oi", "strike_price"],
                          filters=[("timestamp", ">=", int(pd.Timestamp(lo).timestamp())), ("timestamp", "<", int(pd.Timestamp(hi).timestamp()))]).to_pandas()
        t["t"] = f[-10:-8]
        rows.append(t)
    d = pd.concat(rows)
    d["day"], d["m"] = _minute(d.timestamp + 19800)
    d = d[(d.m >= 0) & (d.m < 375) & (d.close > 0)].drop_duplicates(["day", "m", "strike_price", "t"])

    def expiry_of(day):
        x = date.fromisoformat(day)
        for week in (0, 7):
            y = x + timedelta((3 - x.weekday()) % 7 + week)
            while str(y) not in sessions and y >= x:
                y -= timedelta(1)
            if y >= x:
                return str(y)
    out, last, was = {}, {}, None
    for day, g in d.groupby("day"):
        if day not in sessions:
            continue
        e = expiry_of(day)
        if e != was:
            last, was = {}, e
        q = {(int(k), t): _pack(h.m.to_numpy(), h.close, h.volume, h.oi, last.get((int(k), t), np.nan), np.ones(len(h), bool)) for (k, t), h in g.groupby(["strike_price", "t"])}
        last.update({k: z[2][-1] for k, z in q.items() if z[2][-1] > 0})
        out[day] = [(e, q)]
    return out


def _by_expiry(f: str) -> tuple:
    """Dec 2022-Jul 2026: one parquet file per expiry."""
    e = Path(f).stem
    if os.path.getsize(f) < 1000:
        return e, {}
    d = pd.read_parquet(f, columns=["timestamp", "close", "volume", "open_interest", "trading_day", "strike", "option_type"])
    d["m"], d["day"] = d.timestamp.dt.hour * 60 + d.timestamp.dt.minute - 555, d.trading_day.astype(str)
    d = d[(d.m >= 0) & (d.m < 375)]
    out, last = {}, {}
    for day in sorted(d.day.unique())[-16:]:
        sp, q = DAY.get(day), {}
        for (k, t), h in d[d.day == day].groupby(["strike", "option_type"]):
            key, m, oi = (int(k), str(t)), h.m.to_numpy(), np.where(h.m.to_numpy() > 0, h.open_interest.to_numpy(float), 0)
            z = _pack(m, h.close, h.volume, oi, last.get(key, np.nan), np.ones(len(h), bool))
            if z[2][-1] > 0:
                last[key] = z[2][-1]
            if sp is not None and day <= e and sp[:, 3].min() - 700 <= k <= sp[:, 3].max() + 700:
                q[key] = z
        out[day] = q
    return e, out


def _late(fy: str, manish: str) -> tuple[dict, dict]:
    """Jul-Dec 2026: NIFTY and the options near each expiry."""
    import pyarrow.parquet as pq

    def rd(f):
        d = pq.read_table(f, columns=["time", "open", "high", "low", "close", "volume", "oi"]).to_pandas()
        d["day"], d["m"] = _minute(d.time)
        return d[(d.m >= 0) & (d.m < 375)]
    E, ND = {}, {}
    for x in sorted({Path(f).name[:8] for f in glob.glob(fy + "/*")}):
        e = f"{x[:4]}-{x[4:6]}-{x[6:]}"
        for f in glob.glob(f"{fy}/{x}__NIFTY26*E_1_*"):
            g = re.search(r"(\d{5})(CE|PE)_1_", f)
            _contract(E.setdefault(e, {}), (int(g[1]), g[2]), rd(f), e)
        for day, h in rd(glob.glob(f"{fy}/{x}__NIFTY50-INDEX_1_*")[0]).groupby("day"):
            if len(h) >= 360:
                ND[day] = h.drop_duplicates("m").set_index("m")[["open", "high", "low", "close"]].reindex(range(375)).ffill().bfill().to_numpy()
    M = pq.read_table(manish, columns=["timestamp", "close", "volume", "oi", "expiry", "strike", "option_type"], filters=[("expiry", ">=", "2026-07-07")]).to_pandas()
    M["day"], M["m"] = M.timestamp.str[:10], M.timestamp.str[11:13].astype(int) * 60 + M.timestamp.str[14:16].astype(int) - 555
    M = M[(M.day >= "2026-07-01") & (M.m >= 0) & (M.m < 375)]
    have = set(E)
    for (e, k, t), g in M.groupby(["expiry", "strike", "option_type"]):
        if str(e) not in have:
            _contract(E.setdefault(str(e), {}), (int(k), t), g, str(e))
    O = {}
    for day in sorted(ND):
        near = [(e, q[day]) for e, q in sorted(E.items()) if e >= day and day in q and (date.fromisoformat(e) - date.fromisoformat(day)).days <= 9]
        if near:
            O[day] = near
    return ND, O


def _contract(out: dict, key: tuple, d: pd.DataFrame, e: str) -> None:
    last, lo = np.nan, str(date.fromisoformat(e) - timedelta(9))
    for day, h in d.groupby("day"):
        if day <= lo:
            continue
        h = h.drop_duplicates("m")
        z = _pack(h.m.to_numpy(), h.close, h.volume, h.oi, last, h.volume.to_numpy() > 0)
        out.setdefault(day, {})[key] = z
        if z[2][-1] > 0:
            last = z[2][-1]


def load(argv: list[str]) -> None:
    db, csv, a, b, fy, manish = argv[:6]
    DAY.update(_nifty(db, csv))
    ND, late = _late(fy, manish)
    with Pool(4) as p:
        halves = [("2020-12-29", "2021-07-01"), ("2021-07-01", "2022-01-01"), ("2022-01-01", "2022-07-01"), ("2022-07-01", "2022-12-20")]
        for r in p.map(_old_half, [(a, lo, hi, set(DAY)) for lo, hi in halves]):
            OPT.update({d: v for d, v in r.items() if d < "2022-12-20"})
        res = dict(p.map(_by_expiry, sorted(glob.glob(b + "/*.parquet")), chunksize=4))
    for d in DAY:
        near = [e for e in sorted(res) if e >= d and res[e].get(d)]
        if d >= "2022-12-20" and near:
            OPT[d] = [(e, res[e][d]) for e in near[:3]]
    OPT.update({d: v for d, v in late.items() if d > "2026-07-02"})
    DAY.update({d: v for d, v in ND.items() if d not in DAY})


# ------------------------------------------------------------------------------------------------------------------- the readings
def chain_at(q: dict, m: int, cum: dict) -> dict:
    """The option chain as the live code sees it at the close of minute m."""
    return {k: {"px": float(z[0][m]) if z[4][m] < 5 and z[0][m] > 0 else 0.0, "vol": float(cum[k][m]), "oi": None if np.isnan(z[2][m]) else float(z[2][m]),
                "base": None if np.isnan(z[3]) else float(z[3])} for k, z in q.items()}


def day_pass(day: str) -> tuple:
    """Every reading of one day without the 20-day skew part (that needs the other days): (day, expiry, [(m, P, chain bits)], skews)."""
    days = sorted(DAY)
    i, live = days.index(day), [x for x in OPT[day] if x[0] > day]
    if i < 21 or not live or len(live[0][1]) < 14:
        return day, None, [], []
    e, q = live[0]
    a, cum = DAY[day], {k: np.cumsum(z[1]) for k, z in q.items()}
    prev, vol = DAY[days[i - 1]][-1, 3], T.day_vol([DAY[x][-1, 3] for x in days[i - 21:i]])
    sk0, rows, skews = T.skew_of(chain_at(q, 16, cum), a[16, 3]), [], []
    for m in range(30, 291, T.STEP):
        L, spot = chain_at(q, m, cum), float(a[m, 3])
        back = {f"{k}{t}": float(z[2][m - 30]) for (k, t), z in q.items() if not np.isnan(z[2][m - 30])}
        P = T.price_score([tuple(r) for r in a[:m + 1]], prev, vol)["score"]
        sk = T.skew_of(L, spot)
        rows.append((m, spot, P, T.option_score(L, spot, back, sk0, [])["score"], sk))
        if sk is not None:
            skews.append(sk)
    return day, e, rows, skews


def play(day: str, e: str, m: int, spot: float, side: int, hold: int = T.HOLD) -> dict | None:
    """One lot of the at-the-money option bought at minute m+1, run on the live exit rule."""
    k = int(round(spot / 50) * 50)
    z = dict(OPT[day])[e].get((k, "CE" if side > 0 else "PE"))
    i = m + 1
    if z is None or z[4][i] > 3 or not z[0][i] > 0:
        return None
    hs = lambda p: 0.0012 * p + 0.10                                    # noqa: E731
    pay, best = float(z[0][i]) + hs(float(z[0][i])), 0.0
    for j in range(i + 1, min(i + hold, 370) + 1):
        bid = float(z[0][j]) - hs(float(z[0][j]))
        ret = bid / pay - 1
        best = max(best, ret)
        why = T.exit_why(ret, best, j - i) or ("TIME" if j == min(i + hold, 370) else None)
        if why:
            return {"rs": (bid - pay) * LOT - QM.charges(float(z[0][i]) * LOT, float(z[0][j]) * LOT), "held": j - i, "why": why, "cost": pay * LOT}
    return None


def rule_at(day: str) -> np.ndarray | None:
    b = RR.breadth_series(STK, day) if STK else None
    if b is None:
        return None
    q = next(q for e, q in OPT[day] if e > day)
    Z = {k: (z[0], np.cumsum(z[1]), z[2], None if np.isnan(z[3]) else float(z[3])) for k, z in q.items()}
    sp = DAY[day][:, 3]
    return RR.signals(*b, RR.flow_series(Z, sp), sp)


def trade_day(a) -> dict | None:
    """The first call of the day, its trade, the opposite option at the same moment, and what your rule said."""
    day, e, rows = a
    for m, spot, P, Q in rows:
        s = T.side_of(P, Q) if T.FIRST <= m <= T.LAST else 0
        if not s:
            continue
        t, o, sig = play(day, e, m, spot, s), play(day, e, m, spot, -s), rule_at(day)
        if not t:
            return None
        c = DAY[day][:, 3]
        first_buy, end, again = sig is not None and int(sig[m]) == s and (date.fromisoformat(e) - date.fromisoformat(day)).days >= T.MIN_DAYS, m + 1 + t["held"], []
        for m2, spot2, P2, Q2 in rows:                                  # the later trades of the day: the next look after the last one is closed
            s2 = T.side_of(P2, Q2) if end < m2 <= T.LAST else 0
            t2 = play(day, e, m2, spot2, s2) if s2 else None
            if t2:
                end = m2 + 1 + t2["held"]
                again.append({"rs": t2["rs"], "side": s2, "after_buy": first_buy, "after_win": t["rs"] > 0})
        return {"again": again, "day": day, "m": m, "side": s, "pts": s * float(c[min(m + 121, 370)] - c[m + 1]), "rule": None if sig is None else int(sig[m]) * s,
                "dte": (date.fromisoformat(e) - date.fromisoformat(day)).days, "score": (P + Q) / 2, "opposite": o["rs"] if o else None, **t}
    return None


def carry(days: list[str]) -> dict:
    """The at-the-money option bought at 15:15 and sold at 09:20 next morning, on and against the day's direction, 2023 on."""
    got = {True: [], False: []}
    for a, b in zip(days, days[1:]):
        if a < "2023-01-01" or a not in OPT or b not in OPT:
            continue
        e, q = next(((e, q) for e, q in OPT[a] if e > a), (None, None))
        nxt = dict(OPT[b]).get(e)
        if not nxt:
            continue
        s = DAY[a][360, 3]
        k, up = int(round(s / 50) * 50), s > DAY[a][0, 0]
        for t in ("CE", "PE"):
            u, w = q.get((k, t)), nxt.get((k, t))
            if u is not None and w is not None and u[4][360] <= 3 and w[4][5] <= 4:
                p, y = float(u[0][360]), float(w[0][5])
                got[(t == "CE") == up].append((y - p - 0.0012 * (p + y) - 0.2) * LOT - QM.charges(p * LOT, y * LOT))
    return {"with_the_day": stat(got[True]), "against_the_day": stat(got[False])}


def stat(v, extra: dict | None = None) -> dict:
    v = np.asarray(list(v), float)
    if not len(v):
        return {"n": 0}
    lose = -v[v < 0].sum()
    eq = np.cumsum(v)
    return {"n": len(v), "avg_rs": round(v.mean(), 1), "win_pct": round(100 * (v > 0).mean(), 1), "total_rs": round(v.sum()), "profit_factor": round(v[v > 0].sum() / lose, 2) if lose else None,
            "t": round(v.mean() / v.std() * len(v) ** 0.5, 2) if len(v) > 2 else None, "worst_rs": round(v.min()), "drawdown_rs": round((np.maximum.accumulate(eq) - eq).max()), **(extra or {})}


def main(argv: list[str]) -> dict:
    cache = argv[7] if len(argv) > 7 else None
    if cache and os.path.exists(cache):
        a, b = pickle.loads(Path(cache).read_bytes())
        DAY.update(a)
        OPT.update(b)
    else:
        load(argv)
        if cache:
            Path(cache).write_bytes(pickle.dumps((DAY, OPT), 4))
    STK.update(RR.load_stocks(argv[6]))
    days = [d for d in sorted(OPT) if d in DAY]
    with Pool(4) as p:
        base = p.map(day_pass, days, chunksize=16)
        meds, todo = [], []
        for day, e, rows, sk in base:                                   # the 20-day skew part, in day order
            h = [v for _, v in meds]
            out = []
            for m, spot, P, Q0, s in rows:
                lvl = T.option_score({}, spot, None, None, [])["score"] if s is None or len(h) < 8 else \
                    T._clip((s - np.median(h[-20:])) / max(0.01, float(np.std(h[-20:], ddof=1)))) / 3.5
                out.append((m, spot, P, Q0 + lvl))
            if e:
                todo.append((day, e, out))
            if sk:
                meds.append((day, float(np.median(sk))))
        R = pd.DataFrame([r for r in p.map(trade_day, todo, chunksize=16) if r])
    hit = lambda z: {"hit_pct": round(100 * float((z.pts > 0).mean()), 1), "pts": round(float(z.pts.mean()), 1)}      # noqa: E731
    S = lambda z: stat(z.rs, hit(z)) if len(z) else {"n": 0}                                                          # noqa: E731
    new, buy = R.day >= SEALED, (R.rule == 1) & (R.dte >= T.MIN_DAYS)
    again = pd.DataFrame([{**x, "day": d} for d, v in zip(R.day, R.pop("again")) for x in v])
    ab = again[again.after_buy]
    out = {"again": {**stat(ab.rs), "after_a_win": stat(ab[ab.after_win].rs), "before_sealed": stat(ab[ab.day < SEALED].rs), "sealed": stat(ab[ab.day >= SEALED].rs), "after_a_paper_call": stat(again[~again.after_buy].rs)},
           "rule": f"first reading of the day between 11:46 and 13:56 with |score| >= {T.FIRE}, both parts >= {T.EACH} the same way", "from": R.day.min(), "to": R.day.max(), "days": len(todo),
           "all": S(R), "sealed": S(R[new]), "before_sealed": S(R[~new]), "by_year": {y: S(g) for y, g in R.groupby(R.day.str[:4])}, "against": stat(R.opposite.dropna()),
           "against_sealed": stat(R[new].opposite.dropna()),
           "buy": {**S(R[buy]), "from": R[buy].day.min(), "to": R[buy].day.max(), "unseen": S(R[buy & new]), "before": S(R[buy & ~new]), "by_year": {y: S(g) for y, g in R[buy].groupby(R.day.str[:4])},
                   "a_year": round(buy.sum() / 4), "median_cost": round(float(R[buy].cost.median())), "median_held": float(R[buy].held.median()), "exits": R[buy].why.value_counts().to_dict()},
           "rule_silent": S(R[(R.rule == 0) & (R.dte >= T.MIN_DAYS)]), "rule_silent_sealed": S(R[(R.rule == 0) & (R.dte >= T.MIN_DAYS) & new]),
           "short_dated": S(R[R.dte < T.MIN_DAYS]), "short_dated_sealed": S(R[(R.dte < T.MIN_DAYS) & new]), "overnight": carry(days)}
    OUT.write_text(json.dumps({**out, "trades": R.round(2).to_dict("records")}, indent=1, default=str))
    PAGE.write_text(json.dumps({**out, "skew_days": [[d, round(v, 5)] for d, v in meds[-T.KEEP_DAYS:]]}, indent=1, default=str))
    return out


if __name__ == "__main__":
    for k, v in main(sys.argv[1:]).items():
        print(k, v)

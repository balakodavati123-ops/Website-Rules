"""Gamma exposure (GEX) as a direction and target, tested on real NIFTY option prices, January 2021 to December 2026.

The method (a trading video the CEO sent on 27 Dec 2026), three checks, all or nothing:
  1. bias     add up call gamma and put gamma over the whole chain; one side must be about twice the other (puts: down, calls: up)
  2. target   on that side, the strike with the most gamma that price has not touched today
  3. entry    a one-minute close beyond a key level, the opening low (puts) or the opening high (calls); out at the target

Gamma at a strike = the option's gamma x open interest x NIFTY squared x 1% (rupees of index to trade per 1% move). Gamma comes from the
out-of-the-money option's own price at that strike (undiscounted Black on the chain's own forward), so calls and puts at one strike share it.
Nearest weekly expiry, which on expiry day is the same-day option the video uses.

Written down before the first result:
  main version   opening range 15 minutes, ratio 2, stop = a close beyond the other end of the opening range, out by 15:12, at-the-money option
  controls       the same break with no gamma check; the break with gamma balanced; the break with gamma against it
  target test    is the target touched more often than the strike the same distance away on the other side?
  halves         before July 2025, and since
The video names no stop; the other stops and ranges are in "variants", for scale, not to pick a winner from.

The 2-to-1 test hardly ever passes on NIFTY, so gamma is also ranked against NIFTY's own last 120 days, and tried as a filter and as an exit on the
desk's own 2-hour call, with India VIX as the rival explanation. These were added after the first look at the main version.

    python quant/run_gex.py <the eight arguments of quant/run_trend_call.py> <India VIX: {day: [open, high, low, close]}>"""
from __future__ import annotations

import json
import pickle
import sys
from datetime import date
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "quant"), str(ROOT / "backend")]
import quantum as QM                      # noqa: E402
import run_trend_call as R                # noqa: E402

DAYS: dict = {}
OPTS: dict = {}
GRID, LAST_IN, OUT_BY, LOT, SEALED = np.arange(5, 331, 5), 285, 357, R.LOT, R.SEALED
OUT = ROOT / "quant" / "results" / "gex.json"
hs = lambda p: 0.0012 * p + 0.10                                        # noqa: E731  half a spread


def total_vol(px, F, K, call):
    """The total volatility to expiry (sigma x root T) that gives this price: undiscounted Black, by bisection. NaN where there is none."""
    lo, hi = np.full(px.shape, 1e-5), np.full(px.shape, 1.0)
    s = np.where(call, 1.0, -1.0)
    for _ in range(36):
        w = (lo + hi) / 2
        d1 = np.log(F / K) / w + w / 2
        up = s * (F * ndtr(s * d1) - K * ndtr(s * (d1 - w))) < px
        lo, hi = np.where(up, w, lo), np.where(up, hi, w)
    w = (lo + hi) / 2
    return np.where((px > 0.05) & (w > 2e-5) & (w < 0.99), w, np.nan)


def gex_day(day: str):
    """(strikes, call gamma, put gamma, call gamma by volume, put gamma by volume), each reading x strike, in crore rupees per 1% move."""
    e, q = OPTS[day][0]
    ks = np.array(sorted({k for k, t in q if (k, "CE") in q and (k, "PE") in q}), float)
    if len(ks) < 9:
        return None
    S = DAYS[day][GRID, 3]
    def grid(t, i):                                                     # noqa: E306
        return np.array([q[(int(k), t)][i][GRID] for k in ks], float).T
    age = {t: grid(t, 4) for t in ("CE", "PE")}
    px = {t: np.where(age[t] <= 5, grid(t, 0), np.nan) for t in ("CE", "PE")}
    oi, vol = {}, {}
    for t in ("CE", "PE"):
        base = np.array([q[(int(k), t)][3] for k in ks], float)
        oi[t] = np.nan_to_num(np.where(np.isnan(grid(t, 2)), base, grid(t, 2)))
        vol[t] = np.array([np.cumsum(q[(int(k), t)][1])[GRID] for k in ks], float).T
    near = np.abs(ks[None] - S[:, None])
    par = np.where(near <= 150, ks[None] + px["CE"] - px["PE"], np.nan)   # put-call parity: the chain's own forward
    with np.errstate(all="ignore"):
        F = np.array([np.nanmedian(r) if np.isfinite(r).any() else np.nan for r in par])
    F = np.where(np.isfinite(F) & (np.abs(F - S) < 0.02 * S), F, S)[:, None]
    call = ks[None] >= F
    w = total_vol(np.where(call, px["CE"], px["PE"]), F, ks[None], call)
    for r in w:                                                         # a strike without a fresh price takes its neighbours' volatility
        ok = np.isfinite(r)
        if ok.sum() >= 5:
            r[~ok] = np.interp(ks[~ok], ks[ok], r[ok])
    d1 = np.log(F / ks[None]) / w + w / 2
    unit = np.exp(-d1 * d1 / 2) / np.sqrt(2 * np.pi) / (F * w) * S[:, None] ** 2 * 0.01 / 1e7
    return ks, unit * oi["CE"], unit * oi["PE"], unit * vol["CE"], unit * vol["PE"]


def reading(g, m: int, hi: float, lo: float, by: str = "oi"):
    """At minute m: (call total, put total, untouched strike above with the most call gamma, untouched strike below with the most put gamma)."""
    i = int(np.searchsorted(GRID, m, "right")) - 1
    if i < 0:
        return None
    ks, c, p = g[0], g[1 if by == "oi" else 3][i], g[2 if by == "oi" else 4][i]
    if not np.isfinite(c).all() or not np.isfinite(p).all() or c.sum() <= 0 or p.sum() <= 0:
        return None
    up, dn = ks > hi, ks < lo
    return float(c.sum()), float(p.sum()), float(ks[up][np.argmax(c[up])]) if up.any() else None, float(ks[dn][np.argmax(p[dn])]) if dn.any() else None


def play(day, m, side, target, stop_at, kind):
    """One lot of the at-the-money option bought a minute after m. kind: range (stop at the other end), half (option -30%), none."""
    e, q = OPTS[day][0]
    a, i = DAYS[day], m + 1
    z = q.get((int(round(a[m, 3] / 50) * 50), "CE" if side > 0 else "PE"))
    if z is None or z[4][i] > 3 or not z[0][i] > 0:
        return None
    pay = float(z[0][i]) + hs(float(z[0][i]))
    for j in range(i + 1, OUT_BY + 1):
        bid = float(z[0][j]) - hs(float(z[0][j]))
        hit = target is not None and (a[j, 1] >= target if side > 0 else a[j, 2] <= target)
        out = "TARGET" if hit else "STOP" if (kind == "range" and side * (a[j, 3] - stop_at) < 0) or (kind == "half" and bid / pay <= 0.70) else "TIME" if j == OUT_BY else None
        if out:
            return {"rs": (bid - pay) * LOT - QM.charges(float(z[0][i]) * LOT, float(z[0][j]) * LOT), "why": out, "held": j - i, "pts": side * float(a[j, 3] - a[i, 3])}
    return None


def one_day(day: str):
    g = gex_day(day)
    if g is None:
        return None
    a = DAYS[day]
    dte = (date.fromisoformat(OPTS[day][0][0]) - date.fromisoformat(day)).days
    hi_, lo_, c = np.maximum.accumulate(a[:, 1]), np.minimum.accumulate(a[:, 2]), a[:, 3]
    bias, breaks, trades = [], [], []
    for m in (15, 45, 105, 165):                                        # 09:30, 10:00, 11:00, 12:00
        for by in ("oi", "vol"):
            r = reading(g, m, hi_[m], lo_[m], by)
            if r is None:
                continue
            x = {"day": day, "dte": dte, "m": m, "by": by, "lr": float(np.log(r[0] / r[1])), "net": r[0] - r[1], "gross": r[0] + r[1], "day_so_far": float(c[m] - a[0, 0]),
                 "to_close": float(c[OUT_BY] - c[m]), "to_2h": float(c[min(m + 120, OUT_BY)] - c[m]), "range_after": float(a[m + 1:OUT_BY + 1, 1].max() - a[m + 1:OUT_BY + 1, 2].min())}
            fh, fl = a[m + 1:OUT_BY + 1, 1].max(), a[m + 1:OUT_BY + 1, 2].min()
            for side, t in ((1, r[2]), (-1, r[3])):
                if t is not None:
                    d = abs(t - c[m])
                    x[f"dist{side}"] = float(d)
                    x[f"hit{side}"], x[f"mirror{side}"] = bool(fh >= c[m] + d if side > 0 else fl <= c[m] - d), bool(fl <= c[m] - d if side > 0 else fh >= c[m] + d)
            bias.append(x)
    for rng in (5, 15, 30):
        H, L_ = float(a[:rng, 1].max()), float(a[:rng, 2].min())
        seen, done = set(), set()
        for m in range(rng, LAST_IN + 1):
            side = -1 if c[m] < L_ <= c[m - 1] else 1 if c[m] > H >= c[m - 1] else 0
            if not side:
                continue
            for by in ("oi", "vol"):
                r = reading(g, m, hi_[m], lo_[m], by)
                if r is None:
                    continue
                lr, t = float(np.log(r[0] / r[1])) * side, r[2] if side > 0 else r[3]
                if (side, by) not in seen:                              # the first break of each side, whatever gamma says
                    seen.add((side, by))
                    b = play(day, m, side, t, L_ if side > 0 else H, "range")
                    if b:
                        breaks.append({"day": day, "dte": dte, "rng": rng, "by": by, "m": m, "side": side, "lr": lr, "dist": None if t is None else abs(t - c[m]), **b})
                for ratio in (1.5, 2.0):                                # the method: the first break at which all three checks pass
                    if (by, ratio) in done or t is None or lr < np.log(ratio):
                        continue
                    done.add((by, ratio))
                    for kind in ("range", "half", "none"):
                        b = play(day, m, side, t, L_ if side > 0 else H, kind)
                        if b:
                            trades.append({"day": day, "dte": dte, "rng": rng, "by": by, "ratio": ratio, "stop": kind, "m": m, "side": side, "dist": abs(t - c[m]), **b})
    return bias, breaks, trades


def stat(v) -> dict:
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    return {"n": len(v)} if len(v) < 3 else {"n": len(v), "avg": round(v.mean(), 1), "win_pct": round(100 * (v > 0).mean(), 1), "t": round(v.mean() / v.std() * len(v) ** 0.5, 2)}


def halves(df, col="rs") -> dict:
    return {**stat(df[col]), "before_jul_2025": stat(df[df.day < SEALED][col]), "since": stat(df[df.day >= SEALED][col])}


def ranker(series: pd.Series, need=60, back=120):
    """(day, value) -> its place, 0 to 1, among the last 120 days before that day."""
    days, x = np.array(series.index), series.to_numpy(float)
    def f(day, v):                                                      # noqa: E306
        i = int(np.searchsorted(days, day))
        return float((x[max(0, i - back):i] < v).mean()) if i >= need else np.nan
    return f


def touched(g, side) -> dict:
    """The target strike against the same distance the other way, for the side given per row (0 = skip)."""
    h = np.where(side > 0, g.hit1, np.where(side < 0, g["hit-1"], np.nan)).astype(float)
    m = np.where(side > 0, g.mirror1, np.where(side < 0, g["mirror-1"], np.nan)).astype(float)
    ok = ~np.isnan(h)
    d = h[ok] - m[ok]
    return {"n": int(ok.sum()), "target_pct": round(100 * h[ok].mean(), 1), "same_distance_other_way_pct": round(100 * m[ok].mean(), 1), "t": round(d.mean() / d.std() * len(d) ** 0.5, 2)}


def slope(y, X) -> list:
    """Least squares with a constant: the first column's slope and its t (robust errors)."""
    A = np.c_[np.ones(len(y)), X].astype(float)
    b = np.linalg.lstsq(A, y, rcond=None)[0]
    P = np.linalg.pinv(A.T @ A)
    return [round(float(b[1]), 1), round(float(b[1] / (P @ (A.T * (y - A @ b) ** 2) @ A @ P)[1, 1] ** 0.5), 2)]


def our_call(B: pd.DataFrame, vix: dict) -> dict:
    """Does gamma say anything about the desk's own 2-hour call? Its 828 calls, live exits, by what gamma said at that minute."""
    tr = pd.DataFrame(json.loads(R.OUT.read_text())["trades"])
    b = B[B.by == "oi"].groupby("day")[["lr", "gross"]].mean()
    rl, rg = ranker(b.lr), ranker(b.gross)
    vd = pd.Series({d: float(v[-1]) for d, v in sorted(vix.items())})
    rv, rows = ranker(vd), []
    for r in tr.itertuples():
        g, a, m = gex_day(r.day), DAYS[r.day], int(r.m)
        x = reading(g, m, a[:m + 1, 1].max(), a[:m + 1, 2].min()) if g else None
        if x is None:
            continue
        i, near = int(np.searchsorted(vd.index, r.day)), OPTS[r.day][0][0]
        old = vd.index[i - 1] if i else "2000-01-01"
        w = rl(r.day, np.log(x[0] / x[1]))
        t, e_rs = x[2] if r.side > 0 else x[3], r.rs
        if t is not None:                                               # the same trade, sold when NIFTY touches the gamma strike if that comes first
            f = a[m + 2:m + 1 + int(r.held), 1 if r.side > 0 else 2]
            h = np.where(f >= t if r.side > 0 else f <= t)[0]
            if len(h):
                z = next(q for e, q in OPTS[r.day] if e > r.day)[(int(round(a[m, 3] / 50) * 50), "CE" if r.side > 0 else "PE")][0]
                p, y = float(z[m + 1]), float(z[m + 2 + h[0]])
                e_rs = (y - hs(y) - p - hs(p)) * LOT - QM.charges(p * LOT, y * LOT)
        rows.append({"day": r.day, "rs": r.rs, "at_gamma": e_rs, "with": w if r.side > 0 else 1 - w, "gross": rg(r.day, x[0] + x[1]), "buy": r.rule == 1 and r.dte >= 3,
                     "days_left": (date.fromisoformat(near) - date.fromisoformat(r.day)).days, "vix": rv(vd.index[i - 1], vd.iloc[i - 1]) if (date.fromisoformat(r.day) - date.fromisoformat(old)).days <= 6 else np.nan})
    X, out = pd.DataFrame(rows), {}
    for nm, Y in (("all", X), ("buy", X[X.buy])):
        cut = lambda c: {k: halves(Y[q]) for k, q in (("low", Y[c] <= 1 / 3), ("middle", (Y[c] > 1 / 3) & (Y[c] < 2 / 3)), ("high", Y[c] >= 2 / 3))}      # noqa: E731, B023
        Z = Y.dropna(subset=["gross", "vix"])
        dl = np.c_[Z.days_left == 0, Z.days_left == 1, Z.days_left >= 5]
        out[nm] = {"gamma_agrees": cut("with"), "total_gamma": cut("gross"), "india_vix_yesterday": cut("vix"), "exit_at_gamma_strike": halves(Y, "at_gamma"), "live_exit": halves(Y),
                   "total_gamma_slope_and_t": slope(Z.rs.to_numpy(), Z.gross.to_numpy()[:, None]), "same_with_vix_and_expiry_held": slope(Z.rs.to_numpy(), np.c_[Z.gross, Z.vix, dl])}
    out["buy"]["high_vix_by_year"] = {y: stat(g.rs) for y, g in X[X.buy & (X.vix >= 2 / 3)].groupby(X.day.str[:4])}
    return out


def follow_through(B: pd.DataFrame, vix: dict) -> dict:
    """Does NIFTY keep going the day's way more when total gamma is low? In units of the day's normal move (yesterday's India VIX), every day."""
    vd, out = pd.Series({d: float(v[-1]) for d, v in sorted(vix.items())}), {}
    rv = ranker(vd)
    for m, clock in ((105, "11:01"), (165, "12:01")):
        g = B[(B.by == "oi") & (B.m == m)].copy()
        f, i = ranker(g.set_index("day").gross), np.searchsorted(vd.index, g.day) - 1
        g["rg"], g["rv"] = [f(d, x) for d, x in zip(g.day, g.gross)], [rv(vd.index[j], vd.iloc[j]) if j >= 0 else np.nan for j in i]
        g["y"] = np.sign(g.day_so_far) * g.to_close / (np.array([DAYS[d][0, 0] for d in g.day]) * vd.to_numpy()[np.maximum(i, 0)] / 100 / 252 ** 0.5)
        g = g.dropna(subset=["rg", "rv", "y"])
        cuts = {"low": g.rg <= 1 / 3, "middle": (g.rg > 1 / 3) & (g.rg < 2 / 3), "high": g.rg >= 2 / 3}
        out[clock] = {**{k: {"n": int(q.sum()), "went_on_pct": round(100 * float((g[q].y > 0).mean()), 1), "avg_in_normal_moves": round(float(g[q].y.mean()), 3)} for k, q in cuts.items()},
                      "gamma_t_with_vix_and_expiry_held": slope(g.y.to_numpy(), np.c_[g.rg, g.rv, g.dte == 0, g.dte == 1, g.dte >= 5])[1]}
    return out


def main(argv: list[str]) -> dict:
    global DAYS, OPTS
    DAYS, OPTS = pickle.loads(Path(argv[7]).read_bytes())
    with Pool(4) as p:
        got = [x for x in p.map(one_day, [d for d in sorted(OPTS) if d in DAYS and OPTS[d]], chunksize=8) if x]
    B, K, T = (pd.DataFrame([r for x in got for r in x[i]]) for i in range(3))
    clock = {15: "09:31", 45: "10:01", 105: "11:01", 165: "12:01"}
    for by in ("oi", "vol"):                                            # "heavy" for NIFTY: against its own last 120 days at that minute
        for m in clock:
            q = (B.by == by) & (B.m == m)
            f = ranker(B[q].set_index("day").lr)
            B.loc[q, "r"] = [f(d, x) for d, x in zip(B[q].day, B[q].lr)]
    B["side"] = np.where(B.r >= 0.8, 1, np.where(B.r <= 0.2, -1, 0))
    B["pts"] = B.side * B.to_close
    for by in ("oi", "vol"):
        q, f = K.by == by, ranker(B[B.by == by].groupby("day").lr.mean())
        K.loc[q, "r"] = [f(d, x) if s > 0 else 1 - f(d, x) for d, x, s in zip(K[q].day, K[q].lr * K[q].side, K[q].side)]
    two, oi = np.log(2), B[B.by == "oi"]
    pick = lambda by, ratio, rng, stop: T[(T.by == by) & (T.ratio == ratio) & (T.rng == rng) & (T.stop == stop)]                                        # noqa: E731
    k = K[(K.by == "oi") & (K.rng == 15) & K.r.notna()]
    out = {"method": "video of 27 Dec 2026: gamma bias 2 to 1, biggest untouched strike as target, break of the opening range as entry", "days": int(B.day.nunique()), "from": B.day.min(), "to": B.day.max(),
           "how_often_2_to_1": {clock[m]: {"calls_pct": round(100 * float((g.lr >= two).mean()), 2), "puts_pct": round(100 * float((g.lr <= -two).mean()), 2),
                                           "ratio_5_50_95": [round(float(x), 2) for x in np.exp(g.lr.quantile([0.05, 0.5, 0.95]))]} for m, g in oi.groupby("m")},
           "main": halves(pick("oi", 2.0, 15, "range")), "same_break_without_gamma": halves(k),
           "variants": {f"{by} {ratio}:1, opening {rng} min, stop {s}": halves(pick(by, ratio, rng, s)) for by in ("oi", "vol") for ratio in (2.0, 1.5) for rng in (5, 15, 30) for s in ("range", "half", "none")},
           "bias_points_to_1512": {f"{by} {clock[m]}": {**halves(g[g.side != 0], "pts"), "rank_corr_rest_of_day": round(float(g.lr.corr(g.to_close, "spearman")), 3), "rank_corr_day_so_far": round(float(g.lr.corr(g.day_so_far, "spearman")), 3)}
                                   for (by, m), g in B[B.r.notna()].groupby(["by", "m"])},
           "target": {clock[m]: {"heavy_side": touched(g, g.side.to_numpy()), "call_side_every_day": touched(g, np.ones(len(g))), "put_side_every_day": touched(g, -np.ones(len(g)))} for m, g in oi.groupby("m")},
           "breaks_15_min": {"gamma_strongly_with": halves(k[k.r >= 0.8]), "middle": halves(k[(k.r > 0.2) & (k.r < 0.8)]), "gamma_strongly_against": halves(k[k.r <= 0.2])},
           "follow_through_by_total_gamma": follow_through(B, json.loads(Path(argv[8]).read_text())), "our_2_hour_call": our_call(B, json.loads(Path(argv[8]).read_text()))}
    OUT.write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:]), indent=1))

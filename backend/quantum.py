"""The quantum desk: every possible rest-of-day for NIFTY at once, and the entry and exit plan that does best across them.

How it works, in one pass a minute:
- Superposition. Each of the ~1,200 NIFTY sessions since 2022 (docs/models/qbank.npz) is one possible future for the rest of today: its
  remaining one-minute moves, replayed from today's price and scaled by today's India VIX against that day's.
- Amplitudes. Each past day gets a weight from how closely it matches today so far: India VIX, its change, the gap, the move and range
  since the open, and how fast prices are moving. The 400 closest carry the result.
- Measurement. Every option plan (which option, when to enter, the profit target, the stop, how long to hold) is played out on every path
  at real bid and ask spreads with full charges, and scored by its weighted average result, its chance of profit and its worst 5%.
- The answer is the plan with the best average result. When even the best one loses on average, it says so.

It runs on ordinary computers; quant/quantum_check.py runs the same probability as a quantum circuit (amplitude estimation, simulated) and
gets the same answer. Nothing here places an order."""
from __future__ import annotations

import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "docs" / "models" / "qbank.npz"
DAY_MIN, YEAR_MIN = 375, 375 * 252
EXIT_M = 360                                   # 15:15: out by then on an option that expires today (its trading stops at 15:30)
LATE_M = 385                                   # 15:40: out by then on any other NIFTY option (they trade to 15:45 since 7 Dec 2026)
BANK_END = 374                                 # 15:29, the bank's last minute: after it the paths hold still and only time decay works
TARGETS = (0.2, 0.3, 0.5, 0.75, 1.0, None)
STOPS = (0.15, 0.25, 0.35, 0.5, None)
HOLDS = (15, 30, 60, 120, None)                # minutes, None = to the session's exit (15:15 or 15:40)
DIPS = (0, 20, 40)                             # enter now, or on a pullback of 20 / 40 NIFTY points within the next hour
KEEP = 400
FEATS = ("vix", "vix_chg", "gap", "move", "range", "rv")
W_FEAT = np.array([1.0, 0.7, 1.0, 1.2, 0.8, 1.0])


# ----------------------------------------------------------------------------------------------------------------- the bank
def load_bank(path: Path | str | None = None) -> dict:
    z = np.load(path or BANK)
    return {"days": z["days"].astype(str), "gap": z["gap"].astype(float), "vix_prev": z["vix_prev"].astype(float),
            "vix_open": z["vix_open"].astype(float), "r": z["r"].astype(np.float32) / 1e5}


def _so_far(r: np.ndarray, m: int) -> tuple:
    """move, range and speed after minute m (0 = 09:15) from one-minute log returns (r[0] is the first minute against the open)."""
    path = np.cumsum(r[..., : m + 1], axis=-1)
    move = path[..., -1]
    rng = np.maximum(path.max(axis=-1), 0) - np.minimum(path.min(axis=-1), 0)
    rv = r[..., 1: m + 1].std(axis=-1) * math.sqrt(DAY_MIN) if m >= 2 else np.zeros_like(move)
    return move, rng, rv


def bank_features(B: dict, m: int) -> np.ndarray:
    move, rng, rv = _so_far(B["r"], m)
    return np.column_stack([B["vix_prev"], B["vix_open"] / B["vix_prev"] - 1, B["gap"], move, rng, rv])


def live_features(vix_prev: float, vix_now: float, prev_close: float, day_open: float, closes: list[float]) -> tuple[np.ndarray, int]:
    """Today's features from yesterday's close, today's open and today's one-minute closes so far (oldest first)."""
    c = np.asarray(closes, dtype=float)
    r = np.empty(len(c))
    r[0] = math.log(c[0] / day_open)
    r[1:] = np.diff(np.log(c))
    m = len(c) - 1
    move, rng, rv = _so_far(r, m)
    return np.array([vix_prev, vix_now / vix_prev - 1, math.log(day_open / prev_close), move, rng, rv]), m


def weights(B: dict, f0: np.ndarray, m: int, before: str | None = None, keep: int = KEEP) -> tuple[np.ndarray, np.ndarray]:
    """(index of the past days used, their weights summing to 1): a Gaussian kernel on standardised features, bandwidth = the 100th
    closest day's distance, the `keep` closest days kept. `before`: only days before this one (for honest backtests)."""
    F = bank_features(B, m)
    ok = np.ones(len(F), bool) if before is None else B["days"] < before
    idx = np.flatnonzero(ok)
    F = F[idx]
    sd = F.std(axis=0)
    sd[sd == 0] = 1
    d = np.sqrt((((F - f0) / sd) ** 2 * W_FEAT).sum(axis=1))
    order = np.argsort(d)[:keep]
    h = max(d[order[min(99, len(order) - 1)]], 1e-6)
    w = np.exp(-0.5 * (d[order] / h) ** 2)
    return idx[order], w / w.sum()


def exit_at(day: str, expiry: str | None) -> int:
    """The minute every plan is out by: 15:15 on an option expiring today, 15:40 on any other (NSE trades them to 15:45 since 7 Dec 2026)."""
    return EXIT_M if (expiry or day) <= day else LATE_M


def paths(B: dict, idx: np.ndarray, m: int, spot: float, vix_now: float, upto: int = BANK_END) -> np.ndarray:
    """NIFTY after each remaining minute (m+1 .. upto) on every chosen past day, scaled by today's VIX against that day's. The bank ends at
    15:29 (the index stops at 15:30); minutes after it repeat the 15:29 level, so a later exit earns no move, only time decay."""
    s = np.clip(vix_now / B["vix_prev"][idx], 0.5, 2.0)[:, None]
    P = spot * np.exp(np.cumsum(B["r"][idx, m + 1:] * s, axis=1))
    if upto > BANK_END:
        last = P[:, -1:] if P.shape[1] else np.full((len(idx), 1), float(spot))
        P = np.concatenate([P, np.repeat(last, upto - max(BANK_END, m), axis=1)], axis=1)
    return P


def wq(x: np.ndarray, w: np.ndarray, qs) -> list[float]:
    """Weighted quantiles of x (1-D)."""
    o = np.argsort(x)
    cw = np.cumsum(w[o])
    return [float(x[o][min(np.searchsorted(cw, q), len(x) - 1)]) for q in qs]


def cone(P: np.ndarray, w: np.ndarray, m: int, step: int = 5) -> list[list]:
    """[minute of the day, 5%, 25%, 50%, 75%, 95%] every `step` minutes to 15:29."""
    out = []
    for j in range(step - 1, P.shape[1], step):
        out.append([m + 1 + j, *[round(v, 1) for v in wq(P[:, j], w, (0.05, 0.25, 0.5, 0.75, 0.95))]])
    return out


# ----------------------------------------------------------------------------------------------------------------- option values
def _ncdf(x):
    return 0.5 * (1 + _erf(x / math.sqrt(2)))


def _erf(x):
    s = np.sign(x)
    a = np.abs(x)
    t = 1 / (1 + 0.3275911 * a)
    return s * (1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-a * a))


def bs(S, K: float, mins, iv: float, kind: str):
    """Black-Scholes on NIFTY, no carry: S array, mins to expiry (scalar or array, trading minutes), iv as a fraction."""
    S = np.asarray(S, dtype=float)
    T = np.maximum(np.asarray(mins, dtype=float), 0) / YEAR_MIN
    intr = np.maximum(S - K, 0) if kind == "CE" else np.maximum(K - S, 0)
    if iv <= 0:
        return intr
    v = iv * np.sqrt(np.maximum(T, 1e-12))
    d1 = (np.log(S / K) + v * v / 2) / v
    d2 = d1 - v
    px = S * _ncdf(d1) - K * _ncdf(d2) if kind == "CE" else K * _ncdf(-d2) - S * _ncdf(-d1)
    return np.where(T > 0, np.maximum(px, intr), intr)


def charges(buy_value: float, sell_value):
    """Rs 20 a side brokerage, exchange and SEBI fees, STT on the sale, stamp duty, GST (as backend/order_books.py)."""
    brok = 40.0
    txn = 0.0003503 * (buy_value + sell_value)
    sebi = 0.000001 * (buy_value + sell_value)
    return brok + txn + sebi + 0.0015 * sell_value + 0.00003 * buy_value + 0.18 * (brok + txn + sebi)


# ----------------------------------------------------------------------------------------------------------------- the plans
def _first(hit: np.ndarray, start: np.ndarray, end: int) -> np.ndarray:
    """First column index >= start (per row) where hit is True, else end."""
    cols = np.arange(hit.shape[1])[None, :]
    h = hit & (cols >= start[:, None]) & (cols <= end)
    f = np.argmax(h, axis=1)
    return np.where(h.any(axis=1), f, end)


def outcomes(V: np.ndarray, entry_px, entry_at: np.ndarray, end: int, lot: int, legs: int, half_spread: float, charged: bool = True) -> dict:
    """Every target x stop x hold plan for one position, played on every path. V: model value of the whole position per path and minute
    (mid). entry_px: what it costs per unit (per path), entry_at: the column it is bought at (per path; -1 = never: no trade). Exits sell at
    mid less the half spread. Returns {plans: [(target, stop, hold)], pnl, held, hit: arrays plans x paths, traded, end}."""
    n = V.shape[0]
    traded = entry_at >= 0
    e_at = np.where(traded, entry_at, 0)
    epx = np.broadcast_to(np.asarray(entry_px, dtype=float), (n,))
    exit_v = V * (1 - half_spread)
    ret = exit_v / np.maximum(epx[:, None], 1e-9) - 1
    hits_t = {t: _first(ret >= t, e_at + 1, end) for t in TARGETS if t is not None}
    hits_s = {s: _first(ret <= -s, e_at + 1, end) for s in STOPS if s is not None}
    rows = np.arange(n)
    keys, pnl, held, hit = [], [], [], []
    for t in TARGETS:
        for s in STOPS:
            for hd in HOLDS:
                x = np.full(n, end)
                if t is not None:
                    x = np.minimum(x, hits_t[t])
                if s is not None:
                    x = np.minimum(x, hits_s[s])
                if hd is not None:
                    x = np.minimum(x, np.minimum(e_at + hd, end))
                sell = exit_v[rows, x]
                buy_val, sell_val = epx * lot, sell * lot
                keys.append((t, s, hd))
                pnl.append(np.where(traded, (sell - epx) * lot - (legs * charges(buy_val / legs, sell_val / legs) if charged else 0.0), 0.0))
                held.append(x - e_at)
                hit.append(traded & (t is not None) & (x == hits_t.get(t, -1)) & (x < end) if t is not None else np.zeros(n, bool))
    return {"plans": keys, "pnl": np.array(pnl), "held": np.array(held), "hit": np.array(hit), "traded": traded}


def stats(O: dict, j: int, w: np.ndarray) -> dict:
    """Plan j's weighted results."""
    t, s, hd = O["plans"][j]
    pnl, tr = O["pnl"][j], O["traded"]
    pt = float(w[tr].sum()) or 1.0
    return {"target": t, "stop": s, "hold": hd, "ev": float(w @ pnl), "p_profit": float((w * (pnl > 0)).sum() / pt), "p_target": float((w * O["hit"][j]).sum() / pt),
            "p_trade": float(w[tr].sum()), "worst5": wq(pnl[tr], w[tr] / pt, (0.05,))[0] if tr.any() else 0.0, "avg_hold": float((w * O["held"][j] * tr).sum() / pt)}


def evaluate(V: np.ndarray, w: np.ndarray, entry_px, entry_at: np.ndarray, end: int, lot: int, legs: int, half_spread: float, charged: bool = True) -> list[dict]:
    """Every plan with its weighted results, best first."""
    O = outcomes(V, entry_px, entry_at, end, lot, legs, half_spread, charged)
    return sorted((stats(O, j, w) for j in range(len(O["plans"]))), key=lambda r: -r["ev"])


def halves(w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The past days split in two, alternating down the list of closest days, each half's weights summing to 1."""
    a = np.zeros(len(w), bool)
    a[::2] = True
    wa, wb = np.where(a, w, 0.0), np.where(a, 0.0, w)
    return wa / wa.sum(), wb / wb.sum()


def implied(price: float, S: float, K: float, mins: float, kind: str) -> float:
    """The volatility that makes this module's Black-Scholes (trading-minute clock) give `price`: the chain's own IV uses another clock, and
    using it as is would make every option look mispriced the moment it is bought."""
    intr = max(0.0, S - K if kind == "CE" else K - S)
    if mins <= 0 or price <= intr + 1e-6:
        return 0.0
    lo, hi = 1e-4, 5.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if float(bs(S, K, mins, mid, kind)) > price:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def play(V: np.ndarray, entry_px, entry_at: np.ndarray, end: int, lot: int, legs: int, half_spread: float, target, stop, hold) -> np.ndarray:
    """Rupee result per path of one plan (same rules as evaluate)."""
    n = V.shape[0]
    traded = entry_at >= 0
    e_at = np.where(traded, entry_at, 0)
    epx = np.broadcast_to(np.asarray(entry_px, dtype=float), (n,))
    exit_v = V * (1 - half_spread)
    ret = exit_v / np.maximum(epx[:, None], 1e-9) - 1
    x = np.full(n, end)
    if target is not None:
        x = np.minimum(x, _first(ret >= target, e_at + 1, end))
    if stop is not None:
        x = np.minimum(x, _first(ret <= -stop, e_at + 1, end))
    if hold is not None:
        x = np.minimum(x, np.minimum(e_at + hold, end))
    sell = exit_v[np.arange(n), x]
    return np.where(traded, (sell - epx) * lot - legs * charges(epx * lot / legs, sell * lot / legs), 0.0)


def candidates(chain_rows: list[dict], spot: float, mins_to_expiry: float, steps=(0, 1, 2)) -> list[dict]:
    """Calls and puts at the money and 1-2 strikes either side, plus the at-the-money straddle, from the live chain (bid and ask), each
    leg's volatility implied from its own mid price."""
    rows = {float(r["k"]): r for r in chain_rows}
    if not rows:
        return []
    ks = sorted(rows)
    atm = min(ks, key=lambda k: abs(k - spot))
    gap = min(abs(a - b) for a, b in zip(ks, ks[1:])) if len(ks) > 1 else 50.0
    out = []

    def leg(k, kind):
        o = (rows.get(k) or {}).get(kind.lower()) or {}
        bid, ask = float(o.get("bid") or 0), float(o.get("ask") or 0)
        if bid <= 0 or ask <= 0 or ask < bid:
            return None
        iv = implied((bid + ask) / 2, spot, k, mins_to_expiry, kind)
        if iv <= 0:
            return None
        return {"strike": k, "kind": kind, "bid": bid, "ask": ask, "iv": iv, "key": o.get("key")}
    for st in steps:
        for kind, sgn in (("CE", 1), ("PE", -1)):
            k = atm + sgn * st * gap
            g = leg(k, kind)
            if g:
                out.append({"name": f"{k:.0f} {kind}", "side": 1 if kind == "CE" else -1, "legs": [g]})
    c, p = leg(atm, "CE"), leg(atm, "PE")
    if c and p:
        out.append({"name": f"{atm:.0f} straddle", "side": 0, "legs": [c, p]})
    return out


def mins_to(day: str, expiry: str, m: int) -> float:
    """Trading minutes from the end of minute m (0 = 09:15) of `day` to 15:30 on `expiry` (weekdays; exchange holidays not skipped)."""
    x, e = date.fromisoformat(day), date.fromisoformat(expiry)
    days = sum(1 for k in range(1, (e - x).days + 1) if (x + timedelta(days=k)).weekday() < 5)
    return float((DAY_MIN - (m + 1)) + DAY_MIN * days)


def plan(B: dict, f0: np.ndarray, m: int, spot: float, vix_now: float, cands: list[dict], mins_to_expiry: float, lot: int,
         before: str | None = None, dips=DIPS, held: list[dict] | None = None, circuit=None, exit_m: int = EXIT_M, w_idx=None) -> dict:
    """The whole measurement: weights, paths, the cone, and every candidate's best plan. mins_to_expiry: trading minutes from now.
    exit_m: the minute every plan is out by (exit_at). circuit(pnl, w): an optional second measurement of the best plan's chance of profit
    (backend/qcircuit.py). w_idx: (past days, weights) chosen by the caller (the pre-open plan), else weighted on today so far."""
    idx, w = w_idx if w_idx is not None else weights(B, f0, m, before)
    P = paths(B, idx, m, spot, vix_now, upto=max(BANK_END, exit_m))
    real = P[:, : max(1, BANK_END - m)]                       # the part the bank has really seen (to 15:29)
    end = min(exit_m - (m + 1), P.shape[1] - 1)
    if end < 1:
        return {"ok": False, "why": "too late in the day"}
    T = mins_to_expiry - np.arange(1, P.shape[1] + 1)
    wa, wb = halves(w)
    res, keep, pick_a, pick_b = [], {}, (-1e18, 0.0), (-1e18, 0.0)
    for c in cands:
        V = sum(bs(P, g["strike"], T, g["iv"], g["kind"]) for g in c["legs"])
        ask = sum(g["ask"] for g in c["legs"])
        mid = sum((g["bid"] + g["ask"]) / 2 for g in c["legs"])
        hs = min(0.2, max(0.002, (ask - sum(g["bid"] for g in c["legs"])) / max(mid, 1e-9) / 2))
        best, ca, cb = None, (-1e18, 0.0), (-1e18, 0.0)
        for dip in (dips if c["side"] else (0,)):
            if dip == 0:
                e_at, epx = np.zeros(len(P), int), np.full(len(P), ask)
            else:
                hit = (P <= spot - dip) if c["side"] > 0 else (P >= spot + dip)
                win = min(60, end)
                f = np.argmax(hit[:, :win], axis=1)
                ok = hit[:, :win].any(axis=1)
                e_at = np.where(ok, f, -1)
                epx = V[np.arange(len(P)), np.where(ok, f, 0)] * (1 + hs)
            O = outcomes(V, epx, e_at, end, lot, len(c["legs"]), hs)
            ev_w, ev_a, ev_b = O["pnl"] @ w, O["pnl"] @ wa, O["pnl"] @ wb
            j, ja, jb = int(np.argmax(ev_w)), int(np.argmax(ev_a)), int(np.argmax(ev_b))
            ca, cb = max(ca, (float(ev_a[ja]), float(ev_b[ja]))), max(cb, (float(ev_b[jb]), float(ev_a[jb])))   # picked on one half, scored on the other
            if best is None or ev_w[j] > best["ev"]:
                best = {**stats(O, j, w), "dip": dip}
                keep[c["name"]] = (V, epx, e_at, len(c["legs"]), hs)
        pick_a, pick_b = max(pick_a, ca), max(pick_b, cb)
        res.append({"name": c["name"], "side": c["side"], "legs": [{k: g[k] for k in ("strike", "kind", "ask", "bid", "key", "iv")} for g in c["legs"]],
                    "cost": round(ask, 2), "hs": round(hs, 4), **_round({**best, "ev_check": (ca[1] + cb[1]) / 2})})
    res.sort(key=lambda r: -r["ev"])
    check = round((pick_a[1] + pick_b[1]) / 2, 1) if res else None
    qc = None
    if circuit and res:
        b = res[0]
        V, epx, e_at, legs, hs = keep[b["name"]]
        pnl = play(V, epx, e_at, end, lot, legs, hs, b["target"], b["stop"], b["hold"])
        t = e_at >= 0
        if t.any():
            try:
                qc = circuit(pnl[t], w[t])
            except Exception:
                qc = None
    own = []
    for h in held or []:                          # your open options: hold with a plan, or sell now
        mh = float(h.get("mins") or mins_to_expiry)
        iv_h = implied((h["bid"] + h["ask"]) / 2, spot, h["strike"], mh, h["kind"])
        if iv_h <= 0:
            continue
        V = bs(P, h["strike"], mh - np.arange(1, P.shape[1] + 1), iv_h, h["kind"])
        now_bid = h["bid"]
        hs = min(0.2, max(0.002, (h["ask"] - h["bid"]) / max((h["ask"] + h["bid"]) / 2, 1e-9) / 2))
        end_h = min(int(h.get("exit_m") or exit_m) - (m + 1), P.shape[1] - 1)
        if end_h < 1:
            continue
        ev = evaluate(V, w, np.full(len(P), now_bid), np.zeros(len(P), int), end_h, lot, 1, hs, charged=False)[0]   # against selling now: the sale costs the same either way
        lv = h.get("levels") or {}
        if lv.get("up") or lv.get("down"):                       # the coach's two prices: which comes first by 15:15?
            bid_p = V[:, : end_h + 1] * (1 - hs)
            iu = _first(bid_p >= lv["up"], np.zeros(len(P), int), end_h + 1) if lv.get("up") else np.full(len(P), end_h + 1)
            idn = _first(bid_p <= lv["down"], np.zeros(len(P), int), end_h + 1) if lv.get("down") else np.full(len(P), end_h + 1)
            odds = {"up_px": lv.get("up"), "down_px": lv.get("down"), "up": round(float(w[(iu <= end_h) & (iu < idn)].sum()), 3),
                    "down": round(float(w[(idn <= end_h) & (idn <= iu)].sum()), 3)}
        else:
            odds = None
        own.append({"name": h["name"], "now": now_bid, "paid": h.get("paid"), "odds": odds, "exit_m": int(h.get("exit_m") or exit_m), **_round(ev),
                    "sell_at": round(now_bid * (1 + ev["target"]), 1) if ev["target"] else None,
                    "cut_at": round(now_bid * (1 - ev["stop"]), 1) if ev["stop"] else None})
    ess = float(1 / (w ** 2).sum())
    return {"ok": True, "m": m, "spot": spot, "days_used": len(idx), "effective_days": round(ess), "cone": cone(real, w, m), "exit_m": exit_m,
            "close": [round(v, 1) for v in wq(real[:, -1], w, (0.1, 0.5, 0.9))],
            "nearest": [str(B["days"][i]) for i in idx[:5]], "plans": res, "held": own, "circuit": qc, "check": check}


def _round(r: dict) -> dict:
    return {k: (round(v, 3) if k in ("p_profit", "p_target", "p_trade") else round(v, 1) if k in ("ev", "worst5", "avg_hold", "ev_check") else v) for k, v in r.items()}


def _hm(m: int) -> str:
    x = int(555 + m)
    return f"{x // 60:02d}:{x % 60:02d}"


def words(p: dict, now_m: int, exit_m: int = EXIT_M) -> str:
    """One line: what to do and how to get out."""
    ent = "now" if not p.get("dip") else f"on a {p['dip']}-point {'dip' if p['side'] > 0 else 'rise' if p['side'] < 0 else 'move'} within the hour"
    ex = [f"+{p['target'] * 100:.0f}%" if p.get("target") else None, f"-{p['stop'] * 100:.0f}%" if p.get("stop") else None,
          f"by {_hm(min(now_m + p['hold'], exit_m))}" if p.get("hold") else f"by {_hm(exit_m)}"]
    return f"BUY {p['name']} {ent} · exit {' / '.join(x for x in ex if x)}"


def _level(legs: list[dict], px: float, hs: float, mins: float, spot: float) -> float | None:
    """The NIFTY level at which one option's bid would be `px` (Black-Scholes on its own volatility, `mins` to expiry): '≈ NIFTY 25,640'."""
    if len(legs) != 1 or not legs[0].get("iv"):
        return None
    g = legs[0]
    f = lambda S: float(bs(S, g["strike"], mins, g["iv"], g["kind"])) * (1 - hs) - px
    lo, hi = spot * 0.9, spot * 1.1
    if f(lo) * f(hi) > 0:
        return None
    for _ in range(50):
        mid = (lo + hi) / 2
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return round((lo + hi) / 2)


def ticket(p: dict, spot: float, m: int, mte: float, exit_m: int) -> dict:
    """The whole plan for one trade, in prices: how to enter (now at the ask, or the NIFTY level of the pullback and the price to pay then),
    the target and the stop as option prices (the bid you sell at) with the NIFTY level each is about at, and the exit time."""
    hs, legs, side = float(p.get("hs") or 0.005), p["legs"], p["side"]
    if p.get("dip"):
        trig = spot - p["dip"] if side > 0 else spot + p["dip"]
        pay = sum(float(bs(trig, g["strike"], mte - 15, g.get("iv") or 0, g["kind"])) for g in legs) * (1 + hs) if all(g.get("iv") for g in legs) else p["cost"]
        entry = {"how": "dip", "nifty": round(trig), "within": _hm(min(m + 60, exit_m)), "pay": round(pay, 2)}
    else:
        entry = {"how": "now", "nifty": round(spot), "pay": round(p["cost"], 2)}
    e, mx = entry["pay"], mte - min(float(p.get("avg_hold") or 30), 120) / 2
    tg = round(e * (1 + p["target"]), 2) if p.get("target") else None
    sp = round(e * (1 - p["stop"]), 2) if p.get("stop") else None
    return {"entry": entry, "target": {"px": tg, "nifty": _level(legs, tg, hs, mx, spot) if tg else None},
            "stop": {"px": sp, "nifty": _level(legs, sp, hs, mx, spot) if sp else None},
            "exit_by": _hm(min(m + p["hold"], exit_m)) if p.get("hold") and not p.get("dip") else _hm(exit_m),
            "hold_min": p.get("hold"), "lot_cost": None}


# ----------------------------------------------------------------------------------------------------------------- the live desk
def closes_by_minute(bars: list[list]) -> list[float]:
    """Today's one-minute closes from 09:15 to the last finished minute, a missing minute filled with the one before.
    bars: [HH:MM, open, high, low, close, volume], oldest first."""
    by = {}
    for b in bars:
        m = int(b[0][:2]) * 60 + int(b[0][3:5]) - 555
        if 0 <= m < DAY_MIN and b[4]:
            by[m] = float(b[4])
    if not by:
        return []
    out, last = [], by[min(by)]
    for m in range(max(by) + 1):
        last = by.get(m, last)
        out.append(last)
    return out


def snapshot(B: dict, day: str, bars: list[list], spot: float, vix_now: float, vix_prev: float, prev_close: float, day_open: float,
             chain: dict, held: list[dict] | None = None, circuit=None, top: int = 6) -> dict:
    """quantum.json: the live read. chain: docs/data/fno_chain.json (rows with bid and ask, expiry, lot). held: your open options
    [{name, strike, kind, bid, ask, expiry, paid}]."""
    closes = closes_by_minute(bars)
    if len(closes) < 5 or not (spot and vix_now and vix_prev and prev_close and day_open):
        return {"ok": False, "day": day, "why": "waiting for the first 5 minutes of NIFTY, India VIX and yesterday's close"}
    f0, m = live_features(vix_prev, vix_now, prev_close, day_open, closes)
    exp = chain.get("expiry")
    ex_m = exit_at(day, exp)
    last_new = min(ex_m - 5, BANK_END - 4)              # no new plan after 15:10 on expiry day, 15:25 otherwise (NIFTY stops at 15:30)
    if m + 1 >= last_new:
        return {"ok": False, "day": day, "m": m, "why": f"after {_hm(last_new)}: no new plan; open plans run to {_hm(ex_m)}"}
    if not exp or not chain.get("rows"):
        return {"ok": False, "day": day, "m": m, "why": "no option chain yet"}
    mte = mins_to(day, exp, m)
    hl = [{**h, "mins": mins_to(day, h["expiry"], m), "exit_m": exit_at(day, h["expiry"])} for h in held or [] if h.get("expiry") and h.get("bid") and h.get("ask")]
    R = plan(B, f0, m, spot, vix_now, candidates(chain["rows"], spot, mte), mte, int(chain.get("lot") or 65), held=hl, circuit=circuit, exit_m=ex_m)
    if not R.get("ok") or not R["plans"]:
        return {"ok": False, "day": day, "m": m, "why": R.get("why") or "no option with both a bid and an ask"}
    best = R["plans"][0]
    st = next((p for p in R["plans"] if p["side"] == 0), None)
    R["plans"] = R["plans"][:top] + ([st] if st and st not in R["plans"][:top] else [])
    lot = int(chain.get("lot") or 65)
    for p in R["plans"]:
        p["words"] = words(p, m, ex_m)
        p["ticket"] = ticket(p, spot, m, mte, ex_m)
        p["ticket"]["lot_cost"] = round(p["ticket"]["entry"]["pay"] * lot)
    for h in R["held"]:
        if h["ev"] > 0:
            h["words"] = f"HOLD {h['name']}" + "".join(x for x in (f" · sell at {h['sell_at']}" if h.get("sell_at") else "", f" · cut at {h['cut_at']}" if h.get("cut_at") else "",
                                                                       f" · out by {_hm(min(m + h['hold'], h['exit_m']))}" if h.get("hold") else f" · out by {_hm(h['exit_m'])}"))
        else:
            h["words"] = f"SELL {h['name']} now: holding loses on average"
    hm = _hm(m + 1)
    return {**R, "day": day, "at": hm, "expiry": exp, "lot": lot, "vix": round(vix_now, 2), "exit_by": _hm(ex_m),
            "verdict": "BUY" if best["ev"] > 0 and (R["check"] or 0) > 0 else "WAIT",
            "best": best["words"] if best["ev"] > 0 and (R["check"] or 0) > 0 else "No plan makes money on average right now: wait." if best["ev"] <= 0 else
            "The best plan only looks good on the days it was picked from: wait.",
            "move_80": [round(R["close"][0] - spot), round(R["close"][2] - spot)]}


def lock_why(rec: dict | None, min_n: int = 30) -> str | None:
    """Why the desk's BUY calls are off, or None when they may go out: they go out only if its BUY days made money on REAL option prices
    (docs/models/quantum_real_record.json, quant/run_quantum_real.py) over at least min_n trades."""
    b = (rec or {}).get("buy_signal") or {}
    if b.get("n", 0) >= min_n and (b.get("avg_rs") or 0) > 0:
        return None
    if not b.get("n"):
        return "not tested on real option prices yet"
    return (f"on real option prices {str(rec.get('period', ['?'])[0])[:4]}-{str(rec.get('period', ['', '?'])[1])[:4]} its BUY lost: "
            f"{b['n']} trades, average {'+' if b['avg_rs'] >= 0 else '-'}₹{abs(b['avg_rs']):,.0f} a lot, {b['win_pct']:.0f}% won")


# ----------------------------------------------------------------------------------------------------------------- the paper desk
def paper_step(book: dict, day: str, m: int, snap: dict | None, spot: float | None, quote, lot: int) -> dict:
    """The quantum desk on paper: at most one trade a day, taken the first time the desk says BUY between 09:30 and 14:00, and run on its own
    plan (enter now or on the pullback, then the target, the stop, the time limit, out by 15:15) at live bid and ask with full charges.
    quote(keys) -> {key: (bid, ask)}. book: {"day", "ticket", "record": [closed tickets]}. Never orders anything."""
    if book.get("day") != day:
        book.update({"day": day, "ticket": None})
        book.setdefault("record", [])
    t = book.get("ticket")
    if t is None and snap and snap.get("ok") and snap.get("verdict") == "BUY" and 15 <= m <= 285:
        p = snap["plans"][0]
        t = book["ticket"] = {"day": day, "name": p["name"], "side": p["side"], "keys": [g["key"] for g in p["legs"]], "legs": len(p["legs"]), "plan": [p["target"], p["stop"], p["hold"]],
                              "exit_m": int(snap.get("exit_m") or EXIT_M),
                              "dip": p.get("dip") or 0, "words": p.get("words"), "seen_at": _hm(m), "spot_seen": spot, "ev": p["ev"], "check": snap.get("check"), "p_profit": p["p_profit"],
                              "status": "WAITING" if p.get("dip") else "OPEN", "wait_to": m + 60}
        if t["dip"]:
            t["trigger"] = round(spot - t["dip"], 2) if t["side"] > 0 else round(spot + t["dip"], 2)
    if not t or t["status"] in ("CLOSED", "MISSED"):
        return book
    q = quote(t["keys"]) or {}
    px = [q.get(k) for k in t["keys"]]
    if any(not x or not x[0] or not x[1] for x in px):
        return book
    bid, ask = sum(x[0] for x in px), sum(x[1] for x in px)
    if t["status"] == "WAITING":
        if spot and ((t["side"] > 0 and spot <= t["trigger"]) or (t["side"] < 0 and spot >= t["trigger"])):
            t["status"] = "OPEN"
        elif m > t["wait_to"] or m >= t.get("exit_m", EXIT_M):
            t.update({"status": "MISSED", "pnl_rs": 0.0, "why": "the pullback did not come within the hour"})
            book["record"].append(t)
            return book
        else:
            return book
    if "entry" not in t:
        t.update({"entry": round(ask, 2), "opened_at": _hm(m), "open_m": m})
        return book
    ret = bid / t["entry"] - 1
    tg, sp, hd = t["plan"]
    why = "target" if tg is not None and ret >= tg else "stop" if sp is not None and ret <= -sp else "time" if hd is not None and m >= t["open_m"] + hd else \
        _hm(t.get("exit_m", EXIT_M)) if m >= t.get("exit_m", EXIT_M) else None
    t.update({"now": round(bid, 2), "pnl_now": round((bid - t["entry"]) * lot, 1)})
    if why:
        pnl = (bid - t["entry"]) * lot - t["legs"] * charges(t["entry"] * lot / t["legs"], bid * lot / t["legs"])
        t.update({"status": "CLOSED", "exit": round(bid, 2), "closed_at": _hm(m), "why": why, "pnl_rs": round(pnl, 1)})
        book["record"].append(t)
    return book


def paper_summary(book: dict) -> dict:
    r = [t for t in book.get("record") or [] if t["status"] == "CLOSED"]
    x = [t["pnl_rs"] for t in r]
    return {"trades": len(r), "won": sum(v > 0 for v in x), "total_rs": round(sum(x), 1), "avg_rs": round(sum(x) / len(x), 1) if x else None,
            "missed": sum(t["status"] == "MISSED" for t in book.get("record") or []), "since": (book.get("record") or [{}])[0].get("day")}

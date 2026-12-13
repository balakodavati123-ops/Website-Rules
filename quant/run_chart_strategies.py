"""The chart strategies on the Charts page, tested on every NIFTY minute since January 2022: does the signal's side make money?

    python quant/run_chart_strategies.py DB_DIR          (DB_DIR holds nifty50_1m_YYYY.bin.gz from the `charts` branch)

Each strategy is computed exactly as docs/charts.js draws it (tests/test_chart_strategies.py checks the two agree), on 1-, 3- and
5-minute NIFTY candles, the indicators running on across days as they do on the chart:
  ema_9_21    EMA 9 crosses EMA 21: up = buy a call, down = buy a put
  rsi_30_70   RSI 14 climbs back above 30 (a call) or falls back below 70 (a put): the bounce
  rsi_60_40   RSI 14 crosses above 60 (a call) or below 40 (a put): the push
  supertrend  Supertrend 10, 3 flips
  macd        MACD 12, 26 crosses its 9 signal line
  bollinger   a close outside the Bollinger band 20, 2 (above = a call): the breakout
  orb_15      the first close outside the 09:15-09:30 range, once a day
  mix         EMA 9 above EMA 21, RSI above 55 and NIFTY above its average price since 09:15, all three turning true (the mirror for puts)
With the heaviest stocks (Oct 2024 to Dec 2026, the minutes cached by quant/run_expiry_heavyweights.py): each strategy again, keeping
only the signals where the ten heaviest NIFTY stocks show buyers in control (for a call) or sellers in control (for a put) at that
minute, by the rule of README 4k; and that rule alone as a strategy (the first minute it turns on). Compared on the same days.
Signals are taken from 09:30 to 14:45 only. Each signal is scored by NIFTY points moved its way after 15, 30 and 60 minutes, and to
the strategy's own opposite signal (or 15:25): the way the chart is read, buy at the arrow, out at the next one.

An at-the-money option moves about half a point per NIFTY point. To cover the spread (about Rs 1), charges (about Rs 60 a lot of 65)
and time decay (about Rs 0.08 a minute on a weekly option mid-week, more on expiry day), the move must be at least
  (1 + 60/65 + 0.08 x minutes held) / 0.5   NIFTY points: about 6 points for 15 minutes, 8.6 for 30 and 13.4 for 60.
A rough rule, not a fill-by-fill test: no option history before Oct 2024. Results are split 2022-2024 / 2025-2026; "works" needs a
profit after that cost in both halves. Writes quant/results/chart_strategies.json and docs/models/strategy_record.json (for the page).
Research only: nothing here places an order.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from run_open_close import load_days      # noqa: E402

OUT = ROOT / "quant" / "results" / "chart_strategies.json"
PAGE = ROOT / "docs" / "models" / "strategy_record.json"
FROM_M, TO_M, EXIT_M = 15, 330, 370        # signals 09:30-14:45; out by 15:25
HOLDS = (15, 30, 60)
SPLIT = "2025-01-01"
LOT = 65


def cost_pts(minutes: float) -> float:
    return (1.0 + 60.0 / LOT + 0.08 * minutes) / 0.5


# ----------------------------------------------------------------------------------------------------------------- the indicators
def ema(x: np.ndarray, n: int) -> np.ndarray:
    a, out = 2.0 / (n + 1), np.empty(len(x))
    out[0] = x[0]
    for i in range(1, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


def rsi(c: np.ndarray, n: int = 14) -> np.ndarray:
    """Wilder's RSI; 50 until n changes are seen."""
    out = np.full(len(c), 50.0)
    g = l = 0.0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        up, dn = max(d, 0.0), max(-d, 0.0)
        if i <= n:
            g += up / n
            l += dn / n
        else:
            g = (g * (n - 1) + up) / n
            l = (l * (n - 1) + dn) / n
        if i >= n:
            out[i] = 100.0 if l == 0 else 100 - 100 / (1 + g / l)
    return out


def supertrend(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int = 10, k: float = 3.0) -> np.ndarray:
    """+1 / -1 trend (Wilder ATR)."""
    tr = np.maximum(h - l, np.maximum(abs(h - np.r_[c[0], c[:-1]]), abs(l - np.r_[c[0], c[:-1]])))
    atr, trend = np.empty(len(c)), np.ones(len(c))
    atr[0] = tr[0]
    ub = lb = None
    for i in range(len(c)):
        if i:
            atr[i] = (atr[i - 1] * (n - 1) + tr[i]) / n
        mid = (h[i] + l[i]) / 2
        bu, bl = mid + k * atr[i], mid - k * atr[i]
        if i == 0:
            ub, lb = bu, bl
            continue
        ub = bu if (bu < ub or c[i - 1] > ub) else ub
        lb = bl if (bl > lb or c[i - 1] < lb) else lb
        trend[i] = 1 if c[i] > ub else -1 if c[i] < lb else trend[i - 1]
    return trend


def macd(c: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    m = ema(c, 12) - ema(c, 26)
    return m, ema(m, 9)


def bollinger(c: np.ndarray, n: int = 20, k: float = 2.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mid, sd = np.full(len(c), np.nan), np.full(len(c), np.nan)
    for i in range(n - 1, len(c)):
        w = c[i - n + 1: i + 1]
        mid[i], sd[i] = w.mean(), w.std()
    return mid, mid + k * sd, mid - k * sd


def crosses(a: np.ndarray, b) -> np.ndarray:
    """+1 where a crosses above b this bar, -1 where it crosses below, 0 otherwise."""
    b = np.broadcast_to(b, a.shape)
    s = np.zeros(len(a), dtype=int)
    up = (a[1:] > b[1:]) & (a[:-1] <= b[:-1])
    dn = (a[1:] < b[1:]) & (a[:-1] >= b[:-1])
    s[1:][up], s[1:][dn] = 1, -1
    return s


def session_avg(c: np.ndarray, minute: np.ndarray) -> np.ndarray:
    """The average close since 09:15 (NIFTY itself has no volume, so the chart uses this in place of VWAP)."""
    out, tot, n = np.empty(len(c)), 0.0, 0
    for i in range(len(c)):
        if minute[i] == 0 or i == 0:
            tot, n = 0.0, 0
        tot += c[i]
        n += 1
        out[i] = tot / n
    return out


def signals(name: str, o, h, l, c, minute, bar: int) -> np.ndarray:
    if name == "ema_9_21":
        return crosses(ema(c, 9), ema(c, 21))
    if name == "rsi_30_70":
        r = rsi(c)
        s = np.zeros(len(c), dtype=int)
        s[crosses(r, 30.0) > 0], s[crosses(r, 70.0) < 0] = 1, -1
        return s
    if name == "rsi_60_40":
        r = rsi(c)
        s = np.zeros(len(c), dtype=int)
        s[crosses(r, 60.0) > 0], s[crosses(r, 40.0) < 0] = 1, -1
        return s
    if name == "supertrend":
        t = supertrend(h, l, c)
        s = np.zeros(len(c), dtype=int)
        s[1:] = np.where(t[1:] != t[:-1], t[1:], 0)
        return s
    if name == "macd":
        m, sg = macd(c)
        return crosses(m, sg)
    if name == "bollinger":
        _, up, lo = bollinger(c)
        s = np.zeros(len(c), dtype=int)
        s[crosses(c, np.nan_to_num(up, nan=1e12)) > 0], s[crosses(c, np.nan_to_num(lo, nan=-1e12)) < 0] = 1, -1
        return s
    if name == "orb_15":
        s = np.zeros(len(c), dtype=int)
        hi = lo = None
        done = False
        for i in range(len(c)):
            if minute[i] == 0:
                hi, lo, done = h[i], l[i], False
            elif minute[i] < 15:
                hi, lo = max(hi, h[i]), min(lo, l[i])
            elif not done and hi is not None:
                if c[i] > hi:
                    s[i], done = 1, True
                elif c[i] < lo:
                    s[i], done = -1, True
        return s
    if name == "mix":
        e9, e21, r, av = ema(c, 9), ema(c, 21), rsi(c), session_avg(c, minute)
        bull = (e9 > e21) & (r > 55) & (c > av)
        bear = (e9 < e21) & (r < 45) & (c < av)
        s = np.zeros(len(c), dtype=int)
        s[1:][bull[1:] & ~bull[:-1]], s[1:][bear[1:] & ~bear[:-1]] = 1, -1
        return s
    raise ValueError(name)


STRATS = ("ema_9_21", "rsi_30_70", "rsi_60_40", "supertrend", "macd", "bollinger", "orb_15", "mix")
NAMES = {"ema_9_21": "EMA 9 / 21 cross", "rsi_30_70": "RSI 14 bounce (30 / 70)", "rsi_60_40": "RSI 14 push (60 / 40)", "supertrend": "Supertrend 10, 3",
         "macd": "MACD 12, 26, 9", "bollinger": "Bollinger 20, 2 breakout", "orb_15": "Opening range breakout (15 min)", "mix": "Mix: EMA + RSI + average price"}


# ----------------------------------------------------------------------------------------------------------------- the test
def bars_of(days, bar: int):
    """Concatenated bars of `bar` minutes: o, h, l, c, minute-of-day of the bar's start, day index, and the per-minute close for scoring."""
    O, H, L, C, M, D = [], [], [], [], [], []
    for di, (_, a) in enumerate(days):
        for s in range(0, 375, bar):
            w = a[s: s + bar]
            O.append(w[0, 0]); H.append(w[:, 1].max()); L.append(w[:, 2].min()); C.append(w[-1, 3]); M.append(s); D.append(di)
    return [np.array(x, dtype=float) for x in (O, H, L, C)] + [np.array(M), np.array(D)]


def heavy_tables(days, cache: Path) -> dict[str, np.ndarray]:
    """{day: array (375,) of the heavyweights' side by the README 4k rule: +1 buyers in control, -1 sellers, 0 neither}, from cached minutes."""
    import gzip
    from run_expiry_heavyweights import HEAVY, LEVELS, stock_day
    S = {}
    for sym, _, _ in HEAVY:
        S[sym] = {}
        for f in sorted((cache / "eq" / sym).glob("*.json.gz")):
            S[sym].update(stock_day((json.loads(gzip.open(f).read()) or {}).get("candles") or []))
    share, _ = LEVELS["BUYERS"]
    idx = {d: i for i, (d, _) in enumerate(days)}
    out = {}
    all_days = sorted(set.intersection(*[set(v) for v in S.values()]))
    for k, d in enumerate(all_days):
        if d not in idx or k == 0:
            continue
        W = up = dn = av = bv = pr = None
        rows = []
        for sym, _, w in HEAVY:
            a, pa = S[sym].get(d), S[sym].get(all_days[k - 1])
            if not a or not pa or a[0] is None or pa[-1] is None:
                continue
            x = np.array([r if r else (np.nan,) * 5 for r in a], dtype=float)
            o_, h_, l_, c_, v_ = x.T
            v_ = np.nan_to_num(v_)
            tp = (h_ + l_ + c_) / 3
            cv, cpv = np.cumsum(v_), np.cumsum(np.nan_to_num(tp) * v_)
            vwap = np.where(cv > 0, cpv / np.where(cv > 0, cv, 1), c_)
            rng = h_ - l_
            ok = rng > 0
            loc = np.where(ok, ((c_ - l_) - (h_ - c_)) / np.where(ok, rng, 1), 0.0) * np.where(ok, v_, 0.0)
            wv = np.where(ok, v_, 0.0)
            cl_, cw_ = np.cumsum(loc), np.cumsum(wv)
            num = cl_ - np.r_[np.zeros(60), cl_[:-60]]
            den = cw_ - np.r_[np.zeros(60), cw_[:-60]]
            press = np.where(den > 0, num / np.where(den > 0, den, 1), 0.0)
            rows.append((w, c_ > pa[-1][3], c_ < pa[-1][3], c_ > vwap, c_ < vwap, press))
        if len(rows) < 8:
            continue
        W = sum(r[0] for r in rows)
        up = sum(r[0] * r[1] for r in rows) / W
        dn = sum(r[0] * r[2] for r in rows) / W
        av = sum(r[0] * r[3] for r in rows) / W
        bv = sum(r[0] * r[4] for r in rows) / W
        pr = sum(r[0] * r[5] for r in rows) / W
        n = days[idx[d]][1][:, 3]
        n15 = np.r_[np.zeros(15), (n[15:] / n[:-15] - 1) * 100]
        side = np.where((up >= share) & (av >= share) & (pr > 0) & (n15 >= -0.05), 1, np.where((dn >= share) & (bv >= share) & (pr < 0) & (n15 <= 0.05), -1, 0))
        out[d] = side
    return out


def score(days, bar: int, name: str, keep=None) -> list[dict]:
    o, h, l, c, minute, di = bars_of(days, bar)
    sig = signals(name, o, h, l, c, minute, bar) if name != "heavy" else heavy_signals(days, bar, minute, di, keep)
    rows = []
    idx = np.nonzero(sig)[0]
    for j, i in enumerate(idx):
        m_end = int(minute[i]) + bar - 1                  # the signal bar closes at this minute
        if not (FROM_M <= m_end <= TO_M):
            continue
        d = int(di[i])
        if keep is not None and name != "heavy" and keep[days[d][0]][m_end] != sig[i]:
            continue
        a = days[d][1][:, 3]
        side = int(sig[i])
        px = a[m_end]
        out = {"day": days[d][0], "m": m_end, "side": side}
        for hm in HOLDS:
            out[f"p{hm}"] = round(float(side * (a[min(m_end + hm, EXIT_M)] - px)), 2)
        nxt = next((k for k in idx[j + 1:] if sig[k] == -side), None)
        m_x = EXIT_M if nxt is None or int(di[nxt]) != d else min(EXIT_M, int(minute[nxt]) + bar - 1)
        out["p_opp"], out["held"] = round(float(side * (a[m_x] - px)), 2), m_x - m_end
        rows.append(out)
    return rows


def heavy_signals(days, bar: int, minute, di, H: dict) -> np.ndarray:
    """The heavyweights' rule as a strategy: +1 / -1 on the bar where it turns on (read at the bar's last minute)."""
    s = np.zeros(len(minute), dtype=int)
    prev = 0
    for i in range(len(minute)):
        if minute[i] == 0:
            prev = 0
        cur = int(H[days[int(di[i])][0]][int(minute[i]) + bar - 1])
        if cur and cur != prev:
            s[i] = cur
        prev = cur
    return s


def summarise(rows: list[dict], split: str = SPLIT) -> dict:
    def part(rs):
        n = len(rs)
        if not n:
            return {"signals": 0}
        out = {"signals": n, "per_day": round(n / max(1, len({r["day"] for r in rs})), 2), "days_with_one": len({r["day"] for r in rs})}
        for k, cost in [(f"p{hm}", cost_pts(hm)) for hm in HOLDS] + [("p_opp", None)]:
            x = np.array([r[k] for r in rs])
            cst = np.array([cost_pts(r["held"]) for r in rs]) if cost is None else cost
            out[k] = {"right_pct": round(100 * float((x > 0).mean()), 1), "avg_pts": round(float(x.mean()), 2),
                      "after_cost_pts": round(float((x - cst).mean()), 2), "rough_rs_a_lot": round(float((x - cst).mean()) * 0.5 * LOT)}
        out["avg_held_min"] = round(float(np.mean([r["held"] for r in rs])), 1)
        return out
    a, b = [r for r in rows if r["day"] < split], [r for r in rows if r["day"] >= split]
    res = {"all": part(rows), "2022_2024": part(a), "2025_2026": part(b)}
    best = None
    for k in ["p15", "p30", "p60", "p_opp"]:
        if res["2022_2024"].get(k) and res["2025_2026"].get(k):
            both = min(res["2022_2024"][k]["after_cost_pts"], res["2025_2026"][k]["after_cost_pts"])
            if best is None or both > best[1]:
                best = (k, both)
    res["best_exit"], res["works"] = (best[0], best[1] > 0) if best else (None, False)
    return res


def run(db_dir: str, cache: Path | None = None) -> dict:
    days = load_days(db_dir)
    out = {"period": [days[0][0], days[-1][0]], "days": len(days), "split": SPLIT, "cost_pts": {str(m): round(cost_pts(m), 1) for m in HOLDS},
           "strategies": {}}
    for bar in (1, 3, 5):
        for nm in STRATS:
            rows = score(days, bar, nm)
            out["strategies"][f"{nm}@{bar}m"] = {"name": NAMES[nm], "bar": bar, **summarise(rows)}
            print(f"{nm}@{bar}m: {len(rows)} signals", flush=True)
    cache = cache or Path.home() / ".cache" / "expiry_options"
    if (cache / "eq").exists():
        H = heavy_tables(days, cache)
        hd = [x for x in days if x[0] in H]
        sp = sorted(H)[len(H) // 2]                                        # halves of the shorter period
        out["with_heavyweights"] = {"period": [hd[0][0], hd[-1][0]], "days": len(hd), "split": sp, "strategies": {}}
        for bar in (1, 3, 5):
            for nm in STRATS + ("heavy",):
                rows = score(hd, bar, nm, H)
                nm_ = NAMES.get(nm, "The ten heaviest stocks: buyers or sellers in control")
                out["with_heavyweights"]["strategies"][f"{nm}@{bar}m"] = {"name": nm_ + ("" if nm == "heavy" else " + the heaviest stocks agree"), "bar": bar,
                                                                           **summarise(rows, sp), "same_days_without_filter": summarise(score(hd, bar, nm), sp) if nm != "heavy" else None}
                print(f"with heavyweights {nm}@{bar}m: {len(rows)} signals", flush=True)
    return out


def page_record(R: dict) -> dict:
    """The short record the Charts page shows beside each strategy."""
    rec = {}
    items = list(R["strategies"].items()) + [(k + "+heavy", v) for k, v in (R.get("with_heavyweights") or {}).get("strategies", {}).items()]
    for k, v in items:
        a, b, al = v["2022_2024"], v["2025_2026"], v["all"]
        if not al.get("signals"):
            continue
        rec[k] = {"name": v["name"], "bar": v["bar"], "signals": al["signals"], "signals_per_day": al["per_day"], "works": v["works"],
                  "period": (R.get("with_heavyweights") or {}).get("period") if k.endswith("+heavy") else R["period"],
                  "p30_right_pct": al["p30"]["right_pct"], "p30_avg_pts": al["p30"]["avg_pts"], "p30_rough_rs": al["p30"]["rough_rs_a_lot"],
                  "opp_right_pct": al["p_opp"]["right_pct"], "opp_avg_pts": al["p_opp"]["avg_pts"], "opp_rough_rs": al["p_opp"]["rough_rs_a_lot"],
                  "opp_held_min": al["avg_held_min"], "halves_p30_after_cost": [a["p30"]["after_cost_pts"], b["p30"]["after_cost_pts"]]}
    return {"period": R["period"], "days": R["days"], "cost_pts": R["cost_pts"], "record": rec,
            "note": "NIFTY 1-minute candles 2022-2026 (quant/run_chart_strategies.py). Rough option P&L: half a rupee per NIFTY point, less spread, charges and decay."}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    R = run(sys.argv[1])
    OUT.write_text(json.dumps(R, indent=1))
    PAGE.write_text(json.dumps(page_record(R), separators=(",", ":")))
    print(f"wrote {OUT} and {PAGE}")

"""The fast call: when NIFTY breaks out of its recent range with force, buy the at-the-money option that way. Tested on real option prices.

Trigger (on each finished minute, 09:30 to 14:30): NIFTY closes below the lowest low of the last LOOK minutes and is down at least MOM% in
the last 3 minutes (a DOWN call: buy the put), or the mirror image (an UP call: buy the call). After a call, nothing for 20 minutes; at most
3 calls a day.
Trade: the at-the-money option bought at that minute's close plus slippage (0.3%, at least Rs 0.10); sold at +T%, at -S%, after H minutes,
or at 15:15, whichever is first; full charges; one lot (65).
Data: NIFTY 1-minute candles, and Upstox's expired NIFTY weekly option 1-minute candles (cached by run_leg_manager.py: the four sessions up
to each weekly expiry, Sep 2024 to Dec 2026, strikes near that week's prices).
Honest choice: the rule is picked on the expiries before 15 Oct 2025 and scored on the ones after.

    python quant/run_fast_call.py <nifty 1-minute db dir> [--cache DIR]
Writes quant/results/fast_call.json and docs/models/fast_call.json (what the live fast call uses). Research only."""
from __future__ import annotations

import json
import sys
import time
from itertools import product
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from run_expiry_gamma import Archive                       # noqa: E402
from run_leg_manager import by_day, charges, slip, week_candles, LOT, STEP, SPLIT  # noqa: E402
from run_open_close import load_days                        # noqa: E402
from run_expiry_heavyweights import HEAVY, stock_day        # noqa: E402

OUT = ROOT / "quant" / "results" / "fast_call.json"
LIVE = ROOT / "docs" / "models" / "fast_call.json"
LOOKS, MOMS = (10, 15, 30, 60), (0.05, 0.08, 0.12, 0.18, 0.25)
TS, SS, HS = (0.15, 0.25, 0.4), (0.1, 0.15, 0.25), (10, 20, 40)
FIRST, LAST, OUT_M, GAP, MAX_DAY = 15, 315, 360, 20, 3
FLOWS = {"price only": lambda f: True,
         "broad: 70% of the heavyweights' weight moving that way": lambda f: f is not None and f["agree"] >= 0.7,
         "broad + volume 1.5x their pace": lambda f: f is not None and f["agree"] >= 0.7 and f["vol"] >= 1.5,
         "overwhelm: broad + volume + closes at the lows (highs)": lambda f: f is not None and f["agree"] >= 0.7 and f["vol"] >= 1.5 and f["press"] >= 0.2}


def load_heavy(cache: Path) -> dict:
    import gzip
    S = {s: {} for s, _, _ in HEAVY}
    for s, _, _ in HEAVY:
        for f in sorted((cache / "eq" / s).glob("*.json.gz")):
            S[s].update(stock_day((json.load(gzip.open(f)) or {}).get("candles") or []))
    return S


def flow(S: dict, d: str, m: int, sd: int) -> dict | None:
    """The ten heaviest stocks over the last 3 minutes: share of weight moving the call's way, volume against their pace so far today,
    and the volume-weighted close location (+1 every minute closed at its high for an up call / its low for a down call)."""
    W = agree = vr = pn = pd = 0.0
    n = 0
    for s, _, w in HEAVY:
        a = S[s].get(d)
        if not a or m < 6 or a[m] is None or a[m - 3] is None:
            continue
        n += 1
        W += w
        if (a[m][3] - a[m - 3][3]) * sd > 0:
            agree += w
        vols = [x[4] for x in a[: m - 2] if x]
        base = float(np.mean(vols)) if vols else 0.0
        v3 = sum(x[4] for x in a[m - 2: m + 1] if x) / 3
        vr += w * (v3 / base if base else 1.0)
        for x in a[m - 2: m + 1]:
            if x and x[1] > x[2]:
                pn += w * x[4] * ((x[3] - x[2]) - (x[1] - x[3])) / (x[1] - x[2])
                pd += w * x[4]
    if n < 8:
        return None
    return {"agree": agree / W, "vol": vr / W, "press": sd * pn / pd if pd else 0.0}


def triggers(a: np.ndarray, look: int, mom: float) -> list[tuple[int, int]]:
    """[(minute, +1 up / -1 down)] for one day. a: 375 x 4 (open, high, low, close)."""
    out, last = [], -999
    c, hi, lo = a[:, 3], a[:, 1], a[:, 2]
    for m in range(max(FIRST, look + 3), LAST + 1):
        if m - last < GAP or len(out) >= MAX_DAY:
            continue
        mv = (c[m] / c[m - 3] - 1) * 100
        if c[m] < np.nanmin(lo[m - look:m]) and mv <= -mom:
            out.append((m, -1)); last = m
        elif c[m] > np.nanmax(hi[m - look:m]) and mv >= mom:
            out.append((m, 1)); last = m
    return out


def trade(opt: np.ndarray, m: int, T: float, S: float, H: int) -> float | None:
    e = opt[m]
    if not np.isfinite(e) or e < 5:
        return None
    e = e + slip(e)
    end = min(m + H, OUT_M)
    x = opt[end]
    for j in range(m + 1, end + 1):
        p = opt[j]
        if p >= e * (1 + T) or p <= e * (1 - S):
            x = p
            break
    x = max(0.0, x - slip(x))
    return (x - e) * LOT - charges(e, x)


def run(db_dir: str, cache: Path) -> dict:
    t0 = time.time()
    days = dict(load_days(db_dir))
    sess = sorted(days)
    A = Archive(cache, cached_only=True)
    exps = [e for e in (A.expiries() or []) if e in days]
    S = load_heavy(cache)
    print(f"heavyweights: {', '.join(f'{k} {len(v)}d' for k, v in S.items())}", flush=True)
    rows = []                                                 # one per (trigger, look, mom): results for every exit rule
    rules = list(product(TS, SS, HS))
    cover = [0, 0]
    for e in exps:
        cons = {(c["instrument_type"], int(float(c["strike_price"]))): c["instrument_key"] for c in (A.contracts(e) or [])}
        i = sess.index(e)
        for d in sess[max(0, i - 3): i + 1]:
            a = days[d]
            cache_d: dict = {}

            def opt(kind, k):
                if (kind, k) not in cache_d:
                    key = cons.get((kind, k))
                    cache_d[(kind, k)] = by_day(week_candles(A, e, key, f"{kind}{k}")).get(d) if key else None
                return cache_d[(kind, k)]
            for look, mom in product(LOOKS, MOMS):
                for m, sd in triggers(a, look, mom):
                    kind = "CE" if sd > 0 else "PE"
                    k = int(round(a[m, 3] / STEP) * STEP)
                    o = opt(kind, k)
                    cover[1] += 1
                    if o is None:
                        continue
                    rs = [trade(o, m, T, S, H) for T, S, H in rules]
                    if rs[0] is None:
                        continue
                    cover[0] += 1
                    fwd = a[min(m + 10, 374), 3] - a[m, 3]
                    f = flow(S, d, m, sd)
                    rows.append({"expiry": e, "day": d, "exp_day": d == e, "m": m, "side": sd, "look": look, "mom": mom, "rs": rs,
                                 "fwd10": float(fwd * sd), "flow": [nm for nm, ok in FLOWS.items() if ok(f)], "f": f})
    print(f"{len(rows)} trades with option prices ({cover[0]} of {cover[1]} calls covered), {time.time() - t0:.0f}s", flush=True)
    return summarise(rows, rules)


def _s(x) -> dict:
    x = np.asarray(x, float)
    if not len(x):
        return {"n": 0}
    return {"n": int(len(x)), "avg_rs": round(float(x.mean()), 1), "total_rs": round(float(x.sum())), "win_pct": round(float((x > 0).mean() * 100), 1),
            "worst_rs": round(float(x.min())), "best_rs": round(float(x.max()))}


def summarise(rows: list[dict], rules: list) -> dict:
    out = {"trades": len(rows), "period": [min(r["day"] for r in rows), max(r["day"] for r in rows)], "split": SPLIT, "by": {}}
    for when, fl in product(("not expiry day", "expiry day"), FLOWS):
        R = [r for r in rows if r["exp_day"] == (when == "expiry day") and fl in r["flow"]]
        best = None
        for look, mom in product(LOOKS, MOMS):
            Rl = [r for r in R if r["look"] == look and r["mom"] == mom]
            if not Rl:
                continue
            M = np.array([r["rs"] for r in Rl])
            first = np.array([r["expiry"] < SPLIT for r in Rl])
            if first.sum() < 15 or (~first).sum() < 10:
                continue
            j = int(np.argmax(M[first].mean(axis=0)))
            sc = float(M[first, j].mean())
            if best is None or sc > best["first_half"]["avg_rs"]:
                T, S, H = rules[j]
                best = {"look": look, "mom": mom, "target": T, "stop": S, "hold_min": H,
                        "first_half": _s(M[first, j]), "second_half": _s(M[~first, j]),
                        "nifty_10min_pts_second_half": round(float(np.mean([r["fwd10"] for r, f in zip(Rl, first) if not f])), 1),
                        "calls_per_day": round(len(Rl) / max(1, len({r["day"] for r in R})), 2)}
        out["by"][f"{when} | {fl}"] = best
    return out


OVERWHELM = "overwhelm: broad + volume + closes at the lows (highs)"


def write_live(R: dict) -> dict:
    """docs/models/fast_call.json: the 'overwhelm' version, picked on the first half, with its record on the second."""
    b, x = R["by"].get(f"not expiry day | {OVERWHELM}"), R["by"].get(f"expiry day | {OVERWHELM}")
    keys = ("look", "mom", "target", "stop", "hold_min")
    out = {"live": {k: b[k] for k in keys} if b else None, "expiry_day": {k: x[k] for k in keys} if x else None,
           "flow": {"agree": 0.7, "vol": 1.5, "press": 0.2},
           "record": {"not expiry day": b and b["second_half"], "expiry day": x and x["second_half"]}, "period": R["period"], "split": SPLIT,
           "price_only": {w: R["by"].get(f"{w} | price only") and R["by"][f"{w} | price only"]["second_half"] for w in ("not expiry day", "expiry day")}}
    LIVE.write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cache = Path(sys.argv[sys.argv.index("--cache") + 1]) if "--cache" in sys.argv else Path.home() / ".cache" / "expiry_options"
    R = run(args[0], cache)
    OUT.write_text(json.dumps(R, indent=1))
    print(json.dumps(R, indent=1))
    print(json.dumps(write_live(R)["record"]))

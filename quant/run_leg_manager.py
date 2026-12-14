"""Managing the two legs of a bought straddle or strangle: sell the winning leg near its top, then sell the other leg at its cost or where
the whole pair is back to zero. Tested on real NIFTY option prices.

Data: Upstox expired NIFTY weekly option 1-minute candles (each contract's last week before expiry) and NIFTY 1-minute candles,
every weekly expiry from Oct 2024 to Dec 2026. Cached on disk (default ~/.cache/expiry_options, shared with run_expiry_gamma.py).

Trades: on each of the last three sessions before an expiry and on expiry day itself, at 10:00, buy one lot of
  - the straddle: the at-the-money call and put, and
  - the strangle: the call 100 points above and the put 100 points below the at-the-money strike,
at the 09:59 close plus slippage (0.3%, at least Rs 0.10), and follow both legs minute by minute to 15:15. Full charges on every leg.

Exit rules compared:
  hold          both legs to 15:15
  fixed         the whole pair: +50% / -35% / 15:15 (the paper straddle desk's rule)
  legs W/T/L/S  the leg manager. A leg that is up W% is the winner; it is sold when it falls T% from its best close since then (a trail).
                The other leg is then sold by L:
                  cost       when it gets back to its buy price, or falls to the price where the whole pair is at zero, or 15:15
                  half       when it gets back to its buy price, or falls to where the pair still keeps half the winner's profit, or 15:15
                  zero       only when it falls to where the pair is at zero, else 15:15
                  both       at once, with the winner
                  hold       15:15
                S: before any winner, sell both if the pair is down S% (none or 30%).
Choosing honestly: the best leg-manager rule is picked on the first half of the expiries (to 15 Oct 2025) and shown on the second half.

    python quant/run_leg_manager.py <nifty 1-minute db dir> [--fetch] [--cache DIR]
Writes quant/results/leg_manager.json and docs/models/leg_rule.json (what the live position coach follows). Research only."""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from itertools import product
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from run_expiry_gamma import API, Archive  # noqa: E402
from run_open_close import load_days        # noqa: E402

OUT = ROOT / "quant" / "results" / "leg_manager.json"
RULE = ROOT / "docs" / "models" / "leg_rule.json"
LOT, STEP, M0, EXIT_M = 65, 50, 45, 360          # entry after the 09:59 minute (10:00), out by 15:15
SPLIT = "2025-10-15"
WINS = (0.3, 0.5, 0.75, 1.0)
TRAILS = (0.1, 0.2, 0.3)
LOSERS = ("cost", "half", "zero", "both", "hold")
STOPS = (None, 0.3)
LEG_RULES = list(product(WINS, TRAILS, LOSERS, STOPS))


def slip(px):
    return np.maximum(0.10, 0.003 * px)


def charges(buy: float, sell: float) -> float:
    """One leg, one lot: Rs 20 a side, exchange and SEBI fees, STT on the sale, stamp duty, GST."""
    b, s = buy * LOT, sell * LOT
    brok = 40.0
    txn = 0.0003503 * (b + s)
    sebi = 0.000001 * (b + s)
    return brok + txn + sebi + 0.001 * s + 0.00003 * b + 0.18 * (brok + txn + sebi)


def week_candles(A: Archive, expiry: str, key: str, name: str) -> list | None:
    """The contract's 1-minute candles for the week up to its expiry (one call)."""
    import urllib.parse
    frm = (date.fromisoformat(expiry) - timedelta(days=8)).isoformat()
    d = A._cached(f"{expiry}/w_{name}.json.gz", f"{API}/historical-candle/{urllib.parse.quote(key)}/1minute/{expiry}/{frm}")
    return (d or {}).get("candles") if d is not None else None


def by_day(candles: list | None) -> dict[str, np.ndarray]:
    """{day: closes per minute 09:15..15:29}, carried forward over minutes with no trade (NaN before the day's first trade)."""
    out: dict[str, np.ndarray] = {}
    for ts, o, h, l, c, *_ in candles or []:
        d, m = ts[:10], int(ts[11:13]) * 60 + int(ts[14:16]) - 555
        if 0 <= m < 375:
            out.setdefault(d, np.full(375, np.nan))[m] = float(c)
    for a in out.values():
        for m in range(1, 375):
            if np.isnan(a[m]):
                a[m] = a[m - 1]
    return out


# ----------------------------------------------------------------------------------------------------------------- the exit rules
def run_pair(ce: np.ndarray, pe: np.ndarray, rule) -> tuple[float, dict]:
    """Rupees for one lot of the pair (after charges) and what happened. ce, pe: closes from the entry minute to 15:15, ce[0] / pe[0] the
    prices bought at (slippage included)."""
    e = np.array([ce[0], pe[0]])
    legs = np.stack([ce, pe])
    n = legs.shape[1]
    x = [None, None]                                       # (minute, fill) for each leg
    if rule == "hold":
        x = [(n - 1, legs[i, -1] - slip(legs[i, -1])) for i in (0, 1)]
    elif rule == "fixed":
        v = legs.sum(axis=0)
        hit = np.flatnonzero((v[1:] >= e.sum() * 1.5) | (v[1:] <= e.sum() * 0.65))
        j = hit[0] + 1 if hit.size else n - 1
        x = [(j, legs[i, j] - slip(legs[i, j])) for i in (0, 1)]
    else:
        W, T, L, S = rule
        win = None
        peak = None
        for j in range(1, n):
            if win is None:
                if S is not None and legs[:, j].sum() <= e.sum() * (1 - S):
                    x = [(j, legs[i, j] - slip(legs[i, j])) for i in (0, 1)]
                    break
                up = legs[:, j] / e - 1
                if up.max() >= W:
                    win = int(np.argmax(up))
                    peak = legs[win, j]
                continue
            if x[win] is None:
                peak = max(peak, legs[win, j])
                if legs[win, j] <= peak * (1 - T):
                    x[win] = (j, legs[win, j] - slip(legs[win, j]))
                    lose = 1 - win
                    if L == "both":
                        x[lose] = (j, legs[lose, j] - slip(legs[lose, j]))
                        break
                    locked = x[win][1] - e[win]
                    floor = e[lose] - locked * (0.5 if L == "half" else 1.0)
                continue
            lose = 1 - win
            p = legs[lose, j]
            if (L in ("cost", "half") and p >= e[lose]) or (L in ("cost", "half", "zero") and p <= floor):
                x[lose] = (j, p - slip(p))
                break
        for i in (0, 1):
            if x[i] is None:
                x[i] = (n - 1, legs[i, -1] - slip(legs[i, -1]))
    rs = sum((max(0.0, x[i][1]) - e[i]) * LOT - charges(e[i], max(0.0, x[i][1])) for i in (0, 1))
    return float(rs), {"exits": [int(x[0][0]), int(x[1][0])]}


def name_of(rule) -> str:
    if isinstance(rule, str):
        return rule
    W, T, L, S = rule
    return f"legs: winner at +{W * 100:.0f}%, sold {T * 100:.0f}% off its best; other leg: {L}" + (f"; pair stop -{S * 100:.0f}%" if S else "")


# ----------------------------------------------------------------------------------------------------------------- the study
def run(db_dir: str, cache: Path, fetch: bool) -> dict:
    t0 = time.time()
    days = load_days(db_dir)
    nifty = {d: a for d, a in days}
    sess = [d for d, _ in days]
    A = Archive(cache, cached_only=not fetch)
    exps = [e for e in (A.expiries() or []) if e in nifty]
    jobs, plan = [], {}
    for e in exps:
        i = sess.index(e)
        week = sess[max(0, i - 3): i + 1]                   # three sessions before expiry and expiry day
        atms = sorted({round(nifty[d][M0 - 1, 3] / STEP) * STEP for d in week})
        plan[e] = week
        cons = {(c["instrument_type"], float(c["strike_price"])): c["instrument_key"] for c in (A.contracts(e) or [])}
        for kd, lo, hi in (("CE", atms[0], atms[-1] + 100), ("PE", atms[0] - 100, atms[-1])):
            for k in np.arange(lo, hi + 1, STEP):
                if (kd, float(k)) in cons:
                    jobs.append((e, kd, float(k), cons[(kd, float(k))]))
    print(f"{len(exps)} expiries, {len(jobs)} contracts", flush=True)
    got = {}

    def get(j):
        e, kd, k, key = j
        return (e, kd, k), week_candles(A, e, key, f"{kd}{int(k)}")
    with ThreadPoolExecutor(max_workers=2) as ex:
        for n, (kk, cd) in enumerate(ex.map(get, jobs)):
            got[kk] = by_day(cd)
            if n % 200 == 0:
                print(f"  {n}/{len(jobs)} read, {A.calls} downloads, {time.time() - t0:.0f}s", flush=True)
    rules = ["hold", "fixed"] + LEG_RULES
    rows = []
    for e in exps:
        for d in plan[e]:
            spot = float(nifty[d][M0 - 1, 3])
            atm = round(spot / STEP) * STEP
            left = len([x for x in plan[e] if x > d])
            for kind, kc, kp in (("straddle", atm, atm), ("strangle", atm + 100, atm - 100)):
                c, p = (got.get((e, "CE", float(kc))) or {}).get(d), (got.get((e, "PE", float(kp))) or {}).get(d)
                if c is None or p is None or np.isnan(c[M0 - 1]) or np.isnan(p[M0 - 1]) or c[M0 - 1] < 2 or p[M0 - 1] < 2:
                    continue
                ce, pe = c[M0: EXIT_M + 1].copy(), p[M0: EXIT_M + 1].copy()
                ce[0], pe[0] = c[M0 - 1] + slip(c[M0 - 1]), p[M0 - 1] + slip(p[M0 - 1])
                rows.append({"expiry": e, "day": d, "left": left, "kind": kind, "cost": round(float(ce[0] + pe[0]), 2),
                             "rs": [run_pair(ce, pe, r)[0] for r in rules]})
    print(f"{len(rows)} trades, {time.time() - t0:.0f}s", flush=True)
    return summarise(rows, rules)


def _s(x) -> dict:
    x = np.asarray(x, float)
    if not len(x):
        return {"n": 0}
    return {"n": int(len(x)), "avg_rs": round(float(x.mean()), 1), "total_rs": round(float(x.sum())), "win_pct": round(float((x > 0).mean() * 100), 1),
            "worst_rs": round(float(x.min()))}


def summarise(rows: list[dict], rules: list) -> dict:
    out = {"trades": len(rows), "period": [min(r["day"] for r in rows), max(r["day"] for r in rows)], "split": SPLIT, "by": {}}
    pick = {}
    for kind in ("straddle", "strangle"):
        for when in ("before expiry day", "expiry day"):
            R = [r for r in rows if r["kind"] == kind and ((r["left"] > 0) == (when == "before expiry day"))]
            if not R:
                continue
            M = np.array([r["rs"] for r in R])
            first = np.array([r["expiry"] < SPLIT for r in R])
            j_leg = 2 + int(np.argmax(M[first, 2:].mean(axis=0)))
            cell = {"days": len(R)}
            for nm, j in (("hold to 15:15", 0), ("fixed +50% / -35%", 1), ("leg manager (picked on the first half)", j_leg)):
                cell[nm] = {"first_half": _s(M[first, j]), "second_half": _s(M[~first, j]), "all": _s(M[:, j])}
            cell["leg_rule"] = name_of(rules[j_leg])
            cell["leg_rule_params"] = list(rules[j_leg])
            top = np.argsort(-M[first, 2:].mean(axis=0))[:5] + 2
            cell["top5_first_half"] = [{"rule": name_of(rules[j]), "first_half_avg": round(float(M[first, j].mean()), 1),
                                        "second_half_avg": round(float(M[~first, j].mean()), 1)} for j in top]
            out["by"][f"{kind}, {when}"] = cell
            pick[f"{kind}, {when}"] = rules[j_leg]
    out["picked"] = {k: list(v) for k, v in pick.items()}
    out["coach"] = {}
    for when in ("before expiry day", "expiry day"):                # one rule for any bought pair (straddle or strangle), per timing
        R = [r for r in rows if (r["left"] > 0) == (when == "before expiry day")]
        if not R:
            continue
        M = np.array([r["rs"] for r in R])
        first = np.array([r["expiry"] < SPLIT for r in R])
        j = 2 + int(np.argmax(M[first, 2:].mean(axis=0)))
        out["coach"][when] = {"params": list(rules[j]), "rule": name_of(rules[j]), "pairs": len(R),
                              **{nm: {"first_half": _s(M[first, i]), "second_half": _s(M[~first, i])}
                                 for nm, i in (("coach", j), ("hold", 0), ("fixed", 1))}}
    return out


def write_rule(R: dict) -> dict:
    """docs/models/leg_rule.json: what the live position coach follows, with its record on the half of the days it was not picked on."""
    def p(when):
        W, T, L, S = R["coach"][when]["params"]
        return {"win": W, "trail": T, "loser": L, "stop": S}

    def line(when):
        c = R["coach"][when]
        a, h, f = (c[k]["second_half"] for k in ("coach", "hold", "fixed"))
        return (f"{when}: {c['rule']}. On fresh days ({a['n']} pairs) Rs {a['avg_rs']:+.0f} a pair, {a['win_pct']:.0f}% won; "
                f"holding both to 15:15 Rs {h['avg_rs']:+.0f}; +50%/-35% Rs {f['avg_rs']:+.0f}.")
    rec = {w: {k: R["coach"][w][k]["second_half"] for k in ("coach", "hold", "fixed")} for w in R["coach"]}
    out = {"live": p("before expiry day"), "record": rec, "period": R["period"], "split": SPLIT,
           "text": " ".join(line(w) for w in R["coach"]) + " Picked on the days before " + SPLIT + ", scored on the days after."}
    if "expiry day" in R["coach"]:
        out["expiry_day"] = p("expiry day")
    RULE.write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cache = Path(sys.argv[sys.argv.index("--cache") + 1]) if "--cache" in sys.argv else Path.home() / ".cache" / "expiry_options"
    R = run(args[0], cache, "--fetch" in sys.argv)
    OUT.write_text(json.dumps(R, indent=1))
    print(json.dumps({k: v for k, v in R.items() if k not in ("by", "coach")}, indent=1))
    print(write_rule(R)["text"])
    for k, c in R["by"].items():
        print(k, c["days"], c["leg_rule"])
        for nm in ("hold to 15:15", "fixed +50% / -35%", "leg manager (picked on the first half)"):
            print("   ", nm, "1st", c[nm]["first_half"].get("avg_rs"), "2nd", c[nm]["second_half"].get("avg_rs"), "win2", c[nm]["second_half"].get("win_pct"))

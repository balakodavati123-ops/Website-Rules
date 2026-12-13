"""Expiry day, 12:00 to 14:00: when buyers are in control of NIFTY's heaviest stocks, does NIFTY go on to rise 100-150 points, and do the
cheap far out-of-the-money options (under Rs 10) blast to 2x, 10x or 15x? And the mirror for sellers and puts.

    python quant/run_expiry_heavyweights.py DB_DIR [--cache DIR] [--cached]

What "buyers in control" can be measured from, on history: the order books themselves (resting bids and offers) are NOT in any archive we
can reach (Upstox and the exchange feeds keep only the live book; NSE sells tick-by-tick history separately). So this study uses the
closest real record of who was in control: the TRADES, from each heavyweight's 1-minute candles (Upstox, adjusted for splits and bonuses).
The live order books are recorded from 14 Dec 2026 (backend/order_books.py) so the book itself can be tested once enough expiries are in.

The heavyweights: the ten largest NIFTY stocks by NSE's 30 Nov 2026 factsheet (HDFC Bank, ICICI Bank, Reliance, Bharti Airtel, L&T, SBI,
Infosys, Axis Bank, Kotak Bank, M&M: about 55% of the index), with those weights for every day (today's list; a small look-back bias).

At a check minute (fixed before looking at results), using only minutes up to it:
  up_w     share of the ten's weight in stocks above yesterday's close
  vwap_w   share of the ten's weight in stocks above their own VWAP since 09:15 (VWAP from minute candles: typical price x volume)
  press    weighted buying pressure over the last 60 minutes: each minute's close location in its range, ((C-L)-(H-C))/(H-L), weighted by that
           minute's volume, -1 = every minute closed at its low, +1 = at its high
  BUYERS   up_w >= 60% and vwap_w >= 60% and press > 0 and NIFTY not down more than 0.05% in the last 15 minutes; SELLERS the mirror
  STRONG   the same at 70% / 70% / press >= +0.05
The trade (the CEO's): on the signal's side, the out-of-the-money option nearest the money that costs at most Rs 10 ("under_10") or Rs 5
("under_5"); sold at the first profit after charges, at 2x, 3x, 5x, 10x or 15x, or at 15:15. The main rule takes the FIRST signal of the
day, checked every 5 minutes from 12:00 to 14:00 (one trade a day); fixed check times 12:00/12:30/13:00/13:30/14:00 are shown too.
Fills, charges and lot: as quant/run_expiry_gamma.py (minute close +/- slippage, full charges, lot 65).

Added after the first results (so labelled as such in the output): the at-the-money option ("atm"), the first signal inside each half
hour (12:00-12:30 ... 13:30-14:00), and a control with no signal at all (the same options bought on every expiry day, both sides, and on
the side NIFTY had moved so far that day), so the signal is judged against doing nothing clever.

Also measured: how often NIFTY actually runs 100+ / 150+ points after each check time on expiry days (the base rate), how often it does
after the signal, and what an under-Rs-10 option did on the days NIFTY really ran (the prize if the signal were perfect), so the accuracy
a signal would need to pay for the losing days is plain. First half / second half of the expiry days; a bootstrap 90% range for the
average. Writes quant/results/expiry_heavyweights.json. Research only: nothing here places an order.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from run_expiry_gamma import EXIT_M, LOT, STEP, Archive, minute_arrays, stats, trade      # noqa: E402
from run_open_close import IST, load_days                                                # noqa: E402

OUT = ROOT / "quant" / "results" / "expiry_heavyweights.json"
HEAVY = [("HDFCBANK", "INE040A01034", 11.09), ("ICICIBANK", "INE090A01021", 9.99), ("RELIANCE", "INE002A01018", 7.65),
         ("BHARTIARTL", "INE397D01024", 5.40), ("LT", "INE018A01030", 4.07), ("SBIN", "INE062A01020", 3.98), ("INFY", "INE009A01021", 3.46),
         ("AXISBANK", "INE238A01034", 3.31), ("KOTAKBANK", "INE237A01036", 3.12), ("M&M", "INE101A01026", 2.59)]
CHECKS = {"12:00": 165, "12:30": 195, "13:00": 225, "13:30": 255, "14:00": 285}
SCAN = list(range(165, 286, 5))                        # every 5 minutes, 12:00 to 14:00
# the first signal inside each half hour; 12:30-13:00 and the at-the-money pick were looked at AFTER the first results (the 12:30 and 13:00
# checks did best), so the half-hour windows are here to show whether that holds next door, not to pick the best one
WINDOWS = {"first": SCAN, "first_1200_1230": list(range(165, 196, 5)), "first_1230_1300": list(range(195, 226, 5)),
           "first_1300_1330": list(range(225, 256, 5)), "first_1330_1400": list(range(255, 286, 5))}
PICKS = {"under_10": 10.0, "under_5": 5.0, "atm": None}     # atm: the at-the-money strike itself (about Rs 50 at 12:30 on expiry)
TARGETS = ("first_profit", "2x", "3x", "5x", "10x", "15x", "hold")
SPAN = 450                                             # option strikes read: ATM .. ATM+450 for calls, the mirror for puts
LEVELS = {"STRONG": (0.7, 0.05), "BUYERS": (0.6, 0.0)}


# ----------------------------------------------------------------------------------------------------------------- the stock reads
def stock_day(candles: list) -> dict[str, list]:
    """{day: [(o, h, l, c, v) or None per minute 09:15..15:29]}, from Upstox candles (newest first)."""
    out: dict[str, list] = {}
    for ts, o, h, l, c, v, *_ in candles or []:
        t = datetime.fromisoformat(ts)
        m = t.hour * 60 + t.minute - 555
        if 0 <= m < 375:
            out.setdefault(t.strftime("%Y-%m-%d"), [None] * 375)[m] = (float(o), float(h), float(l), float(c), float(v or 0))
    for d, a in out.items():
        last = None
        for i in range(375):
            if a[i] is None and last is not None:
                a[i] = (last, last, last, last, 0.0)
            elif a[i] is not None:
                last = a[i][3]
    return out


def read_stock(a: list, prev_close: float, m: int) -> dict | None:
    """One stock at minute m: above yesterday's close, above its VWAP, and its last hour's volume-weighted close location."""
    if a[m] is None or not prev_close:
        return None
    pv = vv = 0.0
    for x in a[: m + 1]:
        if x:
            pv += (x[1] + x[2] + x[3]) / 3 * x[4]
            vv += x[4]
    vwap = pv / vv if vv else a[m][3]
    num = den = 0.0
    for x in a[max(0, m - 59): m + 1]:
        if x and x[1] > x[2]:
            num += ((x[3] - x[2]) - (x[1] - x[3])) / (x[1] - x[2]) * x[4]
            den += x[4]
    return {"up": a[m][3] > prev_close, "down": a[m][3] < prev_close, "above_vwap": a[m][3] > vwap, "below_vwap": a[m][3] < vwap,
            "press": num / den if den else 0.0}


def heavy_read(reads: list[tuple[float, dict]]) -> dict | None:
    """Weighted: share up, share above VWAP, buying pressure (needs at least 8 of the ten)."""
    rs = [(w, r) for w, r in reads if r]
    if len(rs) < 8:
        return None
    W = sum(w for w, _ in rs)
    return {"up_w": sum(w for w, r in rs if r["up"]) / W, "down_w": sum(w for w, r in rs if r["down"]) / W,
            "vwap_w": sum(w for w, r in rs if r["above_vwap"]) / W, "below_w": sum(w for w, r in rs if r["below_vwap"]) / W,
            "press": sum(w * r["press"] for w, r in rs) / W, "n": len(rs)}


def signal(h: dict | None, nifty15_pct: float, level: str = "BUYERS") -> int:
    """+1 buyers in control, -1 sellers in control, 0 neither."""
    if not h:
        return 0
    share, pmin = LEVELS[level]
    if h["up_w"] >= share and h["vwap_w"] >= share and h["press"] > 0 and h["press"] >= pmin and nifty15_pct >= -0.05:
        return 1
    if h["down_w"] >= share and h["below_w"] >= share and h["press"] < 0 and h["press"] <= -pmin and nifty15_pct <= 0.05:
        return -1
    return 0


def pick_strike(by: dict, kind: str, atm: float, m: int, cap: float) -> float | None:
    """The out-of-the-money strike nearest the money whose price at minute m is at most `cap` (and at least Rs 0.30)."""
    sgn = 1 if kind == "CE" else -1
    best = None
    for (kd, k), arr in by.items():
        if kd != kind or sgn * (k - atm) < STEP:
            continue
        px = arr[0][m]
        if px is not None and 0.30 <= px <= cap and (best is None or sgn * (k - best) < 0):
            best = k
    return best


# ----------------------------------------------------------------------------------------------------------------- the study
def run(db_dir: str, cache: Path, cached_only: bool, lot: int = LOT) -> dict:
    t0 = time.time()
    days = load_days(db_dir)
    idx = {d: i for i, (d, _) in enumerate(days)}
    A = Archive(cache, cached_only)
    exps = [e for e in A.expiries() if e in idx and idx[e] > 0]

    # 1. the heavyweights' minutes, a month a call (from the month before the first expiry)
    months = sorted({e[:7] for e in exps} | {days[idx[exps[0]] - 1][0][:7]})

    def month_end(ym: str) -> str:
        y, m = int(ym[:4]), int(ym[5:])
        nxt = date(y + (m == 12), m % 12 + 1, 1)
        return date.fromordinal(nxt.toordinal() - 1).isoformat()

    def get_month(job):
        sym, isin, ym = job
        q = urllib.parse.quote(f"NSE_EQ|{isin}")
        d = A._cached(f"eq/{sym}/{ym}.json.gz", f"https://api.upstox.com/v3/historical-candle/{q}/minutes/1/{month_end(ym)}/{ym}-01")
        return sym, (d or {}).get("candles") or []
    S: dict[str, dict] = {s: {} for s, _, _ in HEAVY}
    with ThreadPoolExecutor(max_workers=2) as ex:
        for sym, cd in ex.map(get_month, [(s, i, ym) for s, i, _ in HEAVY for ym in months]):
            S[sym].update(stock_day(cd))
    print(f"heavyweights read: {', '.join(f'{s} {len(S[s])}d' for s, _, _ in HEAVY)}; {A.calls} downloads", flush=True)

    def prev_close(sym: str, day: str) -> float | None:
        ds = sorted(d for d in S[sym] if d < day)
        return S[sym][ds[-1]][-1][3] if ds and S[sym][ds[-1]][-1] else None

    # 2. the options each day needs
    need = {}
    for e in exps:
        a = days[idx[e]][1]
        atms = [round(a[m, 3] / STEP) * STEP for m in SCAN]
        want = []
        for c in A.contracts(e):
            k, kd = float(c["strike_price"]), c["instrument_type"]
            if k % STEP == 0 and ((kd == "CE" and min(atms) <= k <= max(atms) + SPAN) or (kd == "PE" and min(atms) - SPAN <= k <= max(atms))):
                want.append((kd, k, c["instrument_key"]))
        need[e] = want
    flat = [(e, kd, k, key) for e in exps for (kd, k, key) in need[e]]
    print(f"{len(flat)} option contracts (cached ones are free)", flush=True)
    got = {}
    with ThreadPoolExecutor(max_workers=2) as ex:
        for n, (kk, cd) in enumerate(ex.map(lambda j: ((j[0], j[1], j[2]), A.candles(j[0], j[3], f"{j[1]}{int(j[2])}")), flat)):
            got[kk] = cd
            if n % 500 == 0:
                print(f"  {n}/{len(flat)}, {A.calls} downloads", flush=True)

    # 3. every day
    trades, checks, prize, controls, fired_days = [], [], [], [], {}
    for e in exps:
        a = days[idx[e]][1]
        hi, lo, cl = a[:, 1], a[:, 2], a[:, 3]
        by = {(kd, k): minute_arrays(got.get((e, kd, k))) for (kd, k, _) in need[e]}
        if not any(v[0][285] for v in by.values()):
            continue
        pcs = {s: prev_close(s, e) for s, _, _ in HEAVY}
        prev_nifty = float(days[idx[e] - 1][1][-1, 3])

        def read_at(m):
            h = heavy_read([(w, read_stock(S[s].get(e) or [None] * 375, pcs[s], m)) for s, _, w in HEAVY])
            return h, (cl[m] / cl[m - 15] - 1) * 100

        def outcome(m, side):
            path_hi, path_lo = max(hi[m + 1: EXIT_M + 1]), min(lo[m + 1: EXIT_M + 1])
            run_ = (path_hi - cl[m]) if side > 0 else (cl[m] - path_lo)
            return round(float(run_), 1), round(float(side * (cl[EXIT_M] - cl[m])), 1)

        reads = {m: read_at(m) for m in sorted(set(SCAN) | set(CHECKS.values()))}
        # base rates and the prize, at the fixed check times, both directions
        for t, m in CHECKS.items():
            atm = round(cl[m] / STEP) * STEP
            for side, kd in ((1, "CE"), (-1, "PE")):
                run_, end_ = outcome(m, side)
                k = pick_strike(by, kd, atm, m, 10.0)
                tr = trade(*by[(kd, k)][:2], m, "hold", lot) if k is not None else None
                h, n15 = reads[m]
                prize.append({"day": e, "t": t, "side": side, "run_pts": run_, "end_pts": end_, "paid": tr["paid"] if tr else None,
                              "best_x": tr["best_x"] if tr else None, "otm": abs(k - cl[m]) if k is not None else None,
                              "signal": {lv: signal(h, n15, lv) for lv in LEVELS}})
                # the control: the same option with no signal at all, and on the side NIFTY has moved so far today
                trend = 1 if cl[m] > prev_nifty else -1
                for pk, cap in (("atm", None), ("under_10", 10.0)):
                    kc = (atm if (kd, atm) in by and by[(kd, atm)][0][m] else None) if cap is None else k
                    for tg in ("2x", "hold"):
                        tc = trade(*by[(kd, kc)][:2], m, tg, lot) if kc is not None else None
                        if tc:
                            controls.append({"day": e, "t": t, "pick": pk, "target": tg, "with_trend": side == trend, "net": tc["net"]})
        # the trades: the first signal of the day in 12:00-14:00 ("first") and at each fixed check time
        for lv in LEVELS:
            entries = []
            for wn, ms in WINDOWS.items():
                hit = next(((m, s) for m in ms if (s := signal(*reads[m], lv))), None)
                if hit:
                    entries.append((wn, *hit))
            entries += [(t, m, signal(*reads[m], lv)) for t, m in CHECKS.items()]
            for when, m, side in entries:
                if not side:
                    continue
                if when == "first":
                    fired_days.setdefault(lv, []).append(e)
                kd, atm = ("CE" if side > 0 else "PE"), round(cl[m] / STEP) * STEP
                run_, end_ = outcome(m, side)
                h, _ = reads[m]
                for pk, cap in PICKS.items():
                    k = (atm if (kd, atm) in by and by[(kd, atm)][0][m] else None) if cap is None else pick_strike(by, kd, atm, m, cap)
                    if k is None:
                        continue
                    for tg in TARGETS:
                        tr = trade(*by[(kd, k)][:2], m, tg, lot)
                        if tr:
                            trades.append({"day": e, "level": lv, "when": when, "at": f"{9 + (m + 15) // 60:02d}:{(m + 15) % 60:02d}", "side": side,
                                           "pick": pk, "target": tg, "net": tr["net"], "paid": tr["paid"], "best_x": tr["best_x"],
                                           "otm": abs(k - cl[m]), "run_pts": run_, "end_pts": end_,
                                           "up_w": round(h["up_w"], 2), "vwap_w": round(h["vwap_w"], 2), "press": round(h["press"], 3)})

    used = sorted({p["day"] for p in prize})
    split = used[len(used) // 2]

    # 4. tables
    def base(rows):
        n = len(rows)
        return {"cases": n, **{f"ran_{x}_pct": round(100 * sum(r["run_pts"] >= x for r in rows) / n, 1) if n else None for x in (50, 100, 150)},
                "ended_up_that_way_pct": round(100 * sum(r["end_pts"] > 0 for r in rows) / n, 1) if n else None}
    base_rates = {}
    for t in CHECKS:
        rows = [p for p in prize if p["t"] == t]
        base_rates[t] = {"every_expiry_either_way": base(rows)}
        for lv in LEVELS:
            base_rates[t][f"{lv}_signal_its_way"] = base([p for p in rows if p["signal"][lv] == p["side"]])
    first_base = {}
    for lv, when in ((l_, w_) for l_ in LEVELS for w_ in WINDOWS):
        rs = [r for r in trades if r["level"] == lv and r["when"] == when and r["pick"] == "under_10" and r["target"] == "hold"]
        first_base[f"{lv} {when}"] = {"days": len(rs), "of": len(used), **base(rs), "avg_otm_pts": round(sum(r["otm"] for r in rs) / len(rs)) if rs else None,
                          "calls": sum(r["side"] > 0 for r in rs), "puts": sum(r["side"] < 0 for r in rs)}

    def prize_tab(rows):
        n = len(rows)
        if not n:
            return {"cases": 0}
        bx = sorted(r["best_x"] for r in rows)
        return {"cases": n, "avg_paid": round(sum(r["paid"] for r in rows) / n, 2), "median_best_x": bx[n // 2],
                **{f"reached_{x}x_pct": round(100 * sum(b >= x for b in bx) / n, 1) for x in (2, 3, 5, 10, 15)}}
    prize_by_run = {}
    for t in CHECKS:
        rows = [p for p in prize if p["t"] == t and p["paid"]]
        prize_by_run[t] = {lab: prize_tab([p for p in rows if lo_ <= p["run_pts"] < hi_]) for lab, lo_, hi_ in
                           (("ran_under_50", -1e9, 50), ("ran_50_100", 50, 100), ("ran_100_150", 100, 150), ("ran_150_plus", 150, 1e9))}

    cells = {}
    for r in trades:
        cells.setdefault((r["level"], r["when"], r["pick"], r["target"]), []).append(r)
    grid = []
    for (lv, when, pk, tg), rs in sorted(cells.items()):
        s = stats([r["net"] for r in rs])
        right = [r["net"] for r in rs if r["run_pts"] >= 100]
        wrong = [r["net"] for r in rs if r["run_pts"] < 100]
        gw, gl = (sum(right) / len(right) if right else None), (sum(wrong) / len(wrong) if wrong else None)
        need_ = round(100 * -gl / (gw - gl), 1) if gw is not None and gl is not None and gw > 0 > gl else None
        grid.append({"level": lv, "when": when, "pick": pk, "target": tg, **s, "avg_paid": round(sum(r["paid"] for r in rs) / len(rs), 2),
                     "reached_2x_pct": round(100 * sum(r["best_x"] >= 2 for r in rs) / len(rs), 1),
                     "reached_10x_pct": round(100 * sum(r["best_x"] >= 10 for r in rs) / len(rs), 1),
                     "nifty_ran_100_pct": round(100 * len(right) / len(rs), 1),
                     "avg_net_when_nifty_ran_100": round(gw) if gw is not None else None, "avg_net_otherwise": round(gl) if gl is not None else None,
                     "accuracy_needed_to_break_even_pct": need_,
                     "first_half": stats([r["net"] for r in rs if r["day"] < split]), "second_half": stats([r["net"] for r in rs if r["day"] >= split])})
    control = {}
    for t in CHECKS:
        for pk in ("atm", "under_10"):
            for tg in ("2x", "hold"):
                rs = [c for c in controls if c["t"] == t and c["pick"] == pk and c["target"] == tg]
                control[f"{t} {pk} {tg}"] = {"both_sides_every_expiry": stats([c["net"] for c in rs]),
                                             "nifty_trend_side_only": stats([c["net"] for c in rs if c["with_trend"]]),
                                             "against_the_trend": stats([c["net"] for c in rs if not c["with_trend"]])}
    days_list = [{k: r[k] for k in ("day", "at", "side", "otm", "paid", "best_x", "run_pts", "end_pts", "up_w", "vwap_w", "press", "net")}
                 for r in trades if r["level"] == "BUYERS" and r["when"] == "first" and r["pick"] == "under_10" and r["target"] == "hold"]
    return {"generated": datetime.now(IST).isoformat(timespec="seconds"),
            "status": "VERIFIED_HISTORICAL: Upstox 1-minute candles of the ten heaviest NIFTY stocks, expired NIFTY option 1-minute candles, NIFTY 1-minute candles",
            "order_books": "not in any reachable archive: the signal reads the heavyweights' trades (minute candles); the live books are recorded from 14 Dec 2026",
            "period": [used[0], used[-1]], "expiry_days": len(used), "split_day": split, "lot": lot, "heavyweights": [[s, w] for s, _, w in HEAVY],
            "base_rates": base_rates, "first_signal_12_to_14": first_base, "prize_if_the_signal_were_perfect": prize_by_run,
            "grid": grid, "control_no_signal": control, "first_signal_days_buyers_under10_hold": days_list,
            "network_calls": A.calls, "seconds": round(time.time() - t0)}


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    cache = Path(sys.argv[sys.argv.index("--cache") + 1]) if "--cache" in sys.argv else Path.home() / ".cache" / "expiry_options"
    R = run(args[0], cache, "--cached" in sys.argv)
    OUT.write_text(json.dumps(R, separators=(",", ":")))
    print(f"wrote {OUT}: {R['expiry_days']} expiry days, {len(R['grid'])} cells, {R['network_calls']} downloads, {R['seconds']}s")

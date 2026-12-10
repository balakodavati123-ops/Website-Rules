"""Can the open and the close of NIFTY be predicted? Measured on every 1-minute NIFTY candle since January 2022.

    python quant/run_open_close.py DB_DIR          (DB_DIR holds nifty50_1m_YYYY.bin.gz from the `charts` branch)

Writes quant/results/open_close.json. Questions, all answered with information available at the time (walk-forward, no look-ahead):
  1. How much of the day happens in the first 15 and 30 minutes? (share of the day's move and range, how often the high or low is set)
  2. Can the opening gap be predicted before 09:15? (the US close since NIFTY's last close, fitted on the previous 250 days only)
  3. Once open, can the rest of the day be predicted? (the first 30 minutes' direction, the gap, the US close, and the 40 most similar
     days since 2022 by their path so far: the "analog" method)
The US close comes from Yahoo Finance (^GSPC daily closes); without it, question 2 is skipped.
"""
from __future__ import annotations

import gzip
import glob
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

IST = timezone(timedelta(hours=5, minutes=30))
OUT = Path(__file__).resolve().parent / "results" / "open_close.json"


def load_days(db_dir: str) -> list[tuple[str, np.ndarray]]:
    """[(day, 375 x 4 array of open, high, low, close per minute 09:15..15:29)] for complete sessions, gaps filled forward."""
    parts = [np.frombuffer(gzip.open(f).read(), dtype="<i4").reshape(-1, 5) for f in sorted(glob.glob(os.path.join(db_dir, "nifty50_1m_*.bin.gz")))]
    a = np.concatenate(parts)
    days: dict[str, dict[int, tuple]] = {}
    for ts, o, h, l, c in a:
        d = datetime.fromtimestamp(int(ts), IST)
        m = d.hour * 60 + d.minute - 555
        if 0 <= m < 375:
            days.setdefault(d.strftime("%Y-%m-%d"), {})[m] = (o / 100, h / 100, l / 100, c / 100)
    out = []
    for d in sorted(days):
        mm = days[d]
        if len(mm) < 360:
            continue
        arr = np.full((375, 4), np.nan)
        for m, v in mm.items():
            arr[m] = v
        for i in range(375):
            if np.isnan(arr[i, 3]):
                arr[i] = arr[i - 1] if i else arr[min(mm)]
        out.append((d, arr))
    return out


def pct(x) -> float:
    return round(float(x) * 100, 1)


def study(D: list, spx: dict | None) -> dict:
    R = []
    for i in range(1, len(D)):
        (d, a), pc = D[i], D[i - 1][1][374, 3]
        R.append({"d": d, "pc": pc, "o": a[0, 0], "p15": a[14, 3], "p30": a[29, 3], "c": a[374, 3], "hi": a[:, 1].max(), "lo": a[:, 2].min(),
                  "h30": a[:30, 1].max(), "l30": a[:30, 2].min(), "a": a})
    tot = np.array([(x["c"] / x["pc"] - 1) * 100 for x in R])
    gap = np.array([(x["o"] / x["pc"] - 1) * 100 for x in R])
    m30 = np.array([(x["p30"] / x["pc"] - 1) * 100 for x in R])
    f30 = np.array([x["p30"] - x["o"] for x in R])
    rest = np.array([(x["c"] / x["p30"] - 1) * 100 for x in R])
    big = np.abs(tot) > 0.5
    first = {"days": len(R), "from": R[0]["d"], "to": R[-1]["d"],
             "median_abs_day_move_pct": round(float(np.median(np.abs(tot))), 2), "median_abs_gap_pct": round(float(np.median(np.abs(gap))), 2),
             "share_of_move_done_by_0945_on_big_days_pct": pct(np.median(m30[big] / tot[big])), "big_days": int(big.sum()),
             "first30_share_of_day_range_pct": pct(np.median([(x["h30"] - x["l30"]) / (x["hi"] - x["lo"]) for x in R])),
             "high_or_low_set_by_0945_pct": pct(np.mean([(x["h30"] >= x["hi"] - 0.01) or (x["l30"] <= x["lo"] + 0.01) for x in R])),
             "direction_at_0945_matches_close_pct": pct(np.mean(np.sign(m30) == np.sign(tot)))}
    rest_dir = {"rest_follows_first30_pct": pct(np.mean(np.sign(rest) == np.sign(f30))), "rest_follows_gap_pct": pct(np.mean(np.sign(rest) == np.sign(gap))),
                "first30_fades_gap_pct": pct(np.mean(np.sign(f30) != np.sign(gap)))}
    # analogs: 5-minute path relative to the previous close; the 40 closest days from the previous three years
    S = np.array([(x["a"][4::5, 3] / x["pc"] - 1) * 100 for x in R])
    analog = {}
    for name, cut in (("09:30", 2), ("09:45", 5), ("10:15", 11), ("11:15", 23), ("13:15", 47)):
        right, n, conf_r, conf_n = 0, 0, 0, 0
        for i in range(250, len(R)):
            P = S[max(0, i - 750):i]
            k = np.argsort(((P[:, :cut + 1] - S[i, :cut + 1]) ** 2).sum(1))[:40]
            cont = P[k, -1] - P[k, cut]
            act = S[i, -1] - S[i, cut]
            if abs(act) <= 0.02:
                continue
            n += 1
            right += np.sign(np.median(cont)) == np.sign(act)
            pu = (cont > 0).mean()
            if pu >= 0.65 or pu <= 0.35:
                conf_n += 1
                conf_r += np.sign(pu - 0.5) == np.sign(act)
        analog[name] = {"days": n, "right_pct": pct(right / n), "confident_days": conf_n, "confident_right_pct": pct(conf_r / conf_n) if conf_n else None}
    out = {"made": datetime.now(IST).strftime("%Y-%m-%d %H:%M IST"), "first_half_hour": first, "rest_of_day": rest_dir, "analog_rest_of_day": analog}
    if spx:
        keys = sorted(spx)
        rows = []
        for i in range(1, len(R)):
            a_ = [k for k in keys if k < R[i - 1]["d"]]
            b_ = [k for k in keys if k < R[i]["d"]]
            if a_ and b_:
                rows.append((spx[b_[-1]] / spx[a_[-1]] - 1) * 100)
            else:
                rows.append(None)
        X = [(r, g, t) for r, g, t in zip(rows, gap[1:], tot[1:]) if r is not None]
        sp, gp, tt = (np.array(v) for v in zip(*X))
        pred = []
        for i in range(250, len(sp)):
            b = np.linalg.lstsq(np.c_[np.ones(250), sp[i - 250:i]], gp[i - 250:i], rcond=None)[0]
            pred.append(b[0] + b[1] * sp[i])
        pred, g2, t2 = np.array(pred), gp[250:], tt[250:]
        nz, bigp = np.abs(g2) > 0.05, np.abs(pred) > 0.25
        out["gap"] = {"days": int(nz.sum()), "direction_right_pct": pct(np.mean(np.sign(pred[nz]) == np.sign(g2[nz]))),
                      "big_expected_days": int(bigp.sum()), "big_expected_right_pct": pct(np.mean(np.sign(pred[bigp]) == np.sign(g2[bigp]))),
                      "whole_day_direction_right_pct": pct(np.mean(np.sign(pred) == np.sign(t2))),
                      "beta": round(float(np.linalg.lstsq(np.c_[np.ones(len(sp)), sp], gp, rcond=None)[0][1]), 3),
                      "corr": round(float(np.corrcoef(sp, gp)[0, 1]), 2)}
    return out


def spx_closes() -> dict | None:
    try:
        import yfinance as yf
        h = yf.Ticker("^GSPC").history(start="2021-11-01", interval="1d", auto_adjust=False)["Close"]
        return {i.strftime("%Y-%m-%d"): float(v) for i, v in h.items()}
    except Exception as e:                                         # no network: the gap question is skipped
        print("US closes unavailable:", e)
        return None


if __name__ == "__main__":
    res = study(load_days(sys.argv[1] if len(sys.argv) > 1 else "/tmp/db"), spx_closes())
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))

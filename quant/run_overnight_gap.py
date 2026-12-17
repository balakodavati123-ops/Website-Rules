"""NIFTY's opening gap, estimated overnight from world markets, tested on real data.

For each trading day since mid-2024: how far S&P 500 futures, the Nikkei, the Hang Seng, the rupee, Brent crude and the dollar index
moved from NIFTY's previous close (15:30) to a check time that night or the next morning, against the gap NIFTY actually opened with.
One linear model per check time, fitted on the first half of the days and tested on the second; the live model is then refitted on
all days. The errors of the test half give the range ("8 in 10 opens fall between ...").

Data: Yahoo Finance hourly bars (about two years is all Yahoo keeps), and NIFTY's daily gaps from docs/models/qbank.npz (1-minute
history). Writes docs/models/overnight_gap.json.

    python quant/run_overnight_gap.py [folder of saved Yahoo files]"""
from __future__ import annotations

import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "models" / "overnight_gap.json"
IST = timezone(timedelta(hours=5, minutes=30))
SYMS = {"es": "ES=F", "n225": "^N225", "hsi": "^HSI", "usdinr": "INR=X", "brent": "BZ=F", "dxy": "DX-Y.NYB"}
CHECKS = ["18:30", "21:30", "00:30", "06:45", "08:45"]        # evening, night, after the US close, Asia and GIFT open, last before 09:00
NQ = 40                                                      # error quantiles kept for the range and the odds


def fetch(sym: str, folder: Path | None) -> dict:
    f = folder / ("h_" + sym.replace("^", "").replace("=", "") + ".json") if folder else None
    if f and f.exists():
        return json.loads(f.read_text())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=730d&interval=60m"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def series(js: dict) -> tuple[np.ndarray, np.ndarray]:
    r = js["chart"]["result"][0]
    pts = [(t, c) for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c is not None]
    return np.array([p[0] for p in pts], float), np.array([p[1] for p in pts], float)


def px(s: tuple, ts: float) -> float | None:
    """The close of the last hourly bar that had ended by ts (and not more than four days before it)."""
    t, c = s
    i = int(np.searchsorted(t + 3600, ts, side="right")) - 1
    return float(c[i]) if i >= 0 and ts - (t[i] + 3600) < 4 * 86400 else None


def check_ts(prev_day: str, day: str, hm: str) -> float:
    d = prev_day if hm >= "15:30" else day
    return datetime.fromisoformat(f"{d}T{hm}:00").replace(tzinfo=IST).timestamp()


def main(folder: Path | None = None) -> dict:
    B = np.load(ROOT / "docs" / "models" / "qbank.npz")
    days, gap = [str(x) for x in B["days"]], B["gap"].astype(float) * 100
    S = {k: series(fetch(v, folder)) for k, v in SYMS.items()}
    t0 = max(s[0][0] for s in S.values()) + 86400
    keys = list(SYMS)
    out = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "inputs": keys, "checks": {},
           "source": "Yahoo Finance hourly bars; NIFTY gaps from 1-minute history (docs/models/qbank.npz)"}
    for hm in CHECKS:
        X, y, dd = [], [], []
        for i in range(1, len(days)):
            ref = datetime.fromisoformat(days[i - 1] + "T15:30:00").replace(tzinfo=IST).timestamp()
            if ref < t0:
                continue
            ts = check_ts(days[i - 1], days[i], hm)
            row = []
            for k in keys:
                a, b = px(S[k], ref), px(S[k], ts)
                row.append((b / a - 1) * 100 if a and b else 0.0)
            X.append(row)
            y.append(gap[i])
            dd.append(days[i])
        X, y = np.array(X), np.array(y)
        n, h = len(y), len(y) // 2
        A = np.c_[np.ones(n), X]
        w1, *_ = np.linalg.lstsq(A[:h], y[:h], rcond=None)
        pr = A[h:] @ w1
        e = y[h:] - pr
        big = np.abs(pr) >= 0.3
        w, *_ = np.linalg.lstsq(A, y, rcond=None)                     # live model: all days
        out["checks"][hm] = {
            "intercept": round(float(w[0]), 4), "weights": {k: round(float(v), 4) for k, v in zip(keys, w[1:])},
            "train": {"days": h, "from": dd[0], "to": dd[h - 1]},
            "test": {"days": n - h, "from": dd[h], "to": dd[-1], "corr": round(float(np.corrcoef(pr, y[h:])[0, 1]), 3),
                     "direction_hit": round(float((np.sign(pr) == np.sign(y[h:])).mean() * 100), 1),
                     "mae_pct": round(float(np.abs(e).mean()), 3), "mae_if_no_gap_pct": round(float(np.abs(y[h:]).mean()), 3),
                     "big_days": int(big.sum()), "big_hit": round(float((np.sign(pr[big]) == np.sign(y[h:][big])).mean() * 100), 1) if big.any() else None,
                     "p10_pct": round(float(np.quantile(e, 0.1)), 3), "p90_pct": round(float(np.quantile(e, 0.9)), 3)},
            "errors": [round(float(v), 3) for v in np.quantile(e, (np.arange(NQ) + 0.5) / NQ)]}
        t = out["checks"][hm]["test"]
        print(f"{hm}: test {t['days']} days {t['from']}..{t['to']}: corr {t['corr']}, direction {t['direction_hit']}%, "
              f"off by {t['mae_pct']}% (no-gap guess {t['mae_if_no_gap_pct']}%), 0.3%+ calls {t['big_days']} right {t['big_hit']}%, "
              f"8 in 10 within {t['p10_pct']:+}..{t['p90_pct']:+}%")
    OUT.write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)

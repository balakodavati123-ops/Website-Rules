"""Download NSE's participant-wise open interest (FII, DII, Pro, Client) for every trading day in a range and keep it in
quant/data/participants_hist.json (one row per day: each participant's index futures and index options, long and short).
Public data: nsearchives.nseindia.com/content/nsccl/fao_participant_oi_DDMMYYYY.csv, published after each close."""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.smart_money import _fetch  # noqa: E402

OUT = ROOT / "quant/data/participants_hist.json"
KEEP = ("Future Index Long", "Future Index Short", "Option Index Call Long", "Option Index Call Short", "Option Index Put Long", "Option Index Put Short")


def main(start: date, end: date) -> None:
    from concurrent.futures import ThreadPoolExecutor
    have = json.loads(OUT.read_text()) if OUT.exists() else {}
    days, d = [], start
    while d <= end:
        if d.weekday() < 5 and d.isoformat() not in have:
            days.append(d)
        d += timedelta(days=1)
    with ThreadPoolExecutor(6) as ex:
        for k, (d, got) in enumerate(zip(days, ex.map(_fetch, days))):
            if got:
                have[d.isoformat()] = {w: {c: v for c, v in p.items() if c in KEEP} for w, p in got.items()}
            if k % 50 == 0:
                OUT.write_text(json.dumps(dict(sorted(have.items()))))
                print(d, len(have), flush=True)
    OUT.write_text(json.dumps(dict(sorted(have.items()))))
    print("days", len(have))


if __name__ == "__main__":
    main(date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2]))

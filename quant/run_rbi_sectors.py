"""RBI decision days: what banks and lending companies (NBFCs) actually did in the hours after the announcement, on Upstox 1-minute
candles. Tests the playbook "rate hike -> buy bank calls (higher lending margins), buy NBFC puts (dearer funding)"; cuts the other way.
Events: every RBI repo decision with a change since 2022 that we can date with confidence, plus 4 Dec 2026. Moves are measured from the
announcement minute. Small sample: read it as evidence, not proof. Writes quant/results/rbi_sectors.json. Research only."""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from src.data.upstox_client import IST, UpstoxClient   # noqa: E402

EVENTS = [("2022-05-04", "14:00", 40), ("2022-06-08", "10:00", 50), ("2022-08-05", "10:00", 50), ("2022-09-30", "10:00", 50),
          ("2022-12-07", "10:00", 35), ("2023-02-08", "10:00", 25), ("2025-02-07", "10:00", -25), ("2025-04-09", "10:00", -25),
          ("2025-06-06", "10:00", -50), ("2026-12-04", "10:00", 50)]
K = json.loads((ROOT / "quant/sector_keys.json").read_text())["eq"]
BANKS = ["HDFCBANK", "ICICIBANK", "SBIN", "AXISBANK", "KOTAKBANK", "INDUSINDBK"]
NBFC = ["BAJFINANCE", "SHRIRAMFIN", "BAJAJFINSV", "CHOLAFIN", "MUTHOOTFIN", "LICHSGFIN"]
IDX = {"BANKNIFTY": "NSE_INDEX|Nifty Bank", "NIFTY": "NSE_INDEX|Nifty 50"}


def main() -> None:
    c = UpstoxClient(min_interval=0.35)
    out = []
    for day, t0, bps in EVENTS:
        d = date.fromisoformat(day)
        row = {"day": day, "time": t0, "bps": bps, "kind": "hike" if bps > 0 else "cut", "moves": {}}
        for name, key in [*[(s, K[s]) for s in BANKS + NBFC if s in K], *IDX.items()]:
            try:
                cs = c.index_candles(key, "minutes", 1, d, d)
            except Exception as e:
                row["moves"][name] = {"error": str(e)[:80]}
                continue
            b = {x.ts.strftime("%H:%M"): x for x in cs if x.ts.date() == d}
            ks = sorted(b)
            pre = [k for k in ks if k < t0]
            if not pre:
                continue
            p0 = b[pre[-1]].close
            after = [k for k in ks if k >= t0]
            at = lambda m: next((b[k].close for k in after if k >= m), None)
            hm = lambda mins: f"{(int(t0[:2]) * 60 + int(t0[3:]) + mins) // 60:02d}:{(int(t0[:2]) * 60 + int(t0[3:]) + mins) % 60:02d}"
            pct = lambda x: round((x / p0 - 1) * 100, 2) if x else None
            row["moves"][name] = {"15m": pct(at(hm(15))), "60m": pct(at(hm(60))), "close": pct(b[ks[-1]].close),
                                  "best_up": pct(max(b[k].high for k in after)), "best_down": pct(min(b[k].low for k in after))}
        avg = lambda names, f: (lambda xs: round(sum(xs) / len(xs), 2) if xs else None)([row["moves"][n][f] for n in names if n in row["moves"] and row["moves"][n].get(f) is not None])
        row["banks"] = {f: avg(BANKS, f) for f in ("15m", "60m", "close", "best_up", "best_down")}
        row["nbfc"] = {f: avg(NBFC, f) for f in ("15m", "60m", "close", "best_up", "best_down")}
        row["banks_minus_nbfc"] = {f: round(row["banks"][f] - row["nbfc"][f], 2) if row["banks"][f] is not None and row["nbfc"][f] is not None else None for f in ("15m", "60m", "close")}
        out.append(row)
        print(day, bps, "banks", row["banks"], "nbfc", row["nbfc"], "spread", row["banks_minus_nbfc"], flush=True)
    sgn = lambda r: 1 if r["bps"] > 0 else -1
    res = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "status": "VERIFIED_HISTORICAL: Upstox 1-minute candles (equities and indices)",
           "events": out,
           "playbook_hits": {f: f"{sum(1 for r in out if r['banks_minus_nbfc'][f] is not None and sgn(r) * r['banks_minus_nbfc'][f] > 0)} of {sum(1 for r in out if r['banks_minus_nbfc'][f] is not None)}"
                             for f in ("15m", "60m", "close")},
           "banks_up_after_hike": f"{sum(1 for r in out if r['bps'] > 0 and (r['banks']['60m'] or 0) > 0)} of {sum(1 for r in out if r['bps'] > 0)} (60 minutes)",
           "nbfc_down_after_hike": f"{sum(1 for r in out if r['bps'] > 0 and (r['nbfc']['60m'] or 0) < 0)} of {sum(1 for r in out if r['bps'] > 0)} (60 minutes)"}
    (ROOT / "quant/results/rbi_sectors.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != "events"}, indent=1))


if __name__ == "__main__":
    main()

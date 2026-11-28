"""How NIFTY and India VIX behave on big scheduled days, measured on daily data from Jan 2022 (Yahoo Finance ^NSEI, ^INDIAVIX).

Events with dates known for certain:
  RBI policy days      the decision is announced at about 10:00 IST, inside the session. Dates from RBI's published MPC schedules
                       (2022-23 includes the unscheduled 4 May 2022 hike).
  Fed decision days    announced at 14:00 US Eastern, which is after NIFTY's close (00:30 IST in winter, 23:30 in summer), so the Indian
                       reaction is the next NIFTY session. Dates from the Federal Reserve's FOMC calendars.
For each: NIFTY's absolute close-to-close move, its high-low range, the opening gap, how often it rose, and India VIX's change, against
every other session. Writes docs/models/event_study.json. Research only.
"""
from __future__ import annotations

import json
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
import urllib.request   # noqa: E402

RBI = ["2022-02-10", "2022-04-08", "2022-05-04", "2022-06-08", "2022-08-05", "2022-09-30", "2022-12-07",
       "2023-02-08", "2023-04-06", "2023-06-08", "2023-08-10", "2023-10-06", "2023-12-08",
       "2024-02-08", "2024-04-05", "2024-06-07", "2024-08-08", "2024-10-09", "2024-12-06",
       "2025-02-07", "2025-04-09", "2025-06-06", "2025-08-06", "2025-10-01", "2025-12-05",
       "2026-02-06", "2026-04-08", "2026-06-05", "2026-08-05", "2026-10-07"]
FOMC = ["2022-01-26", "2022-03-16", "2022-05-04", "2022-06-15", "2022-07-27", "2022-09-21", "2022-11-02", "2022-12-14",
        "2023-02-01", "2023-03-22", "2023-05-03", "2023-06-14", "2023-07-26", "2023-09-20", "2023-11-01", "2023-12-13",
        "2024-01-31", "2024-03-20", "2024-05-01", "2024-06-12", "2024-07-31", "2024-09-18", "2024-11-07", "2024-12-18",
        "2025-01-29", "2025-03-19", "2025-05-07", "2025-06-18", "2025-07-30", "2025-09-17", "2025-10-29", "2025-12-10",
        "2026-01-28", "2026-03-18", "2026-04-29", "2026-06-17", "2026-07-29", "2026-09-16", "2026-10-28"]


def daily(sym: str) -> dict:
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(sym)}?period1={int(datetime(2021, 12, 1).timestamp())}&period2={int(datetime.now().timestamp())}&interval=1d"
    r = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read())["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    out = {}
    for i, t in enumerate(r["timestamp"]):
        if None not in (q["open"][i], q["high"][i], q["low"][i], q["close"][i]):
            out[(datetime.utcfromtimestamp(t) + timedelta(hours=5, minutes=30)).date()] = (q["open"][i], q["high"][i], q["low"][i], q["close"][i])
    return out


def main() -> None:
    n, vx = daily("^NSEI"), daily("^INDIAVIX")
    days = sorted(d for d in n if d >= date(2022, 1, 3))
    prev = {days[i]: days[i - 1] for i in range(1, len(days))}
    nxt = {days[i]: days[i + 1] for i in range(len(days) - 1)}

    def row(d: date) -> dict | None:
        p = prev.get(d)
        if not p:
            return None
        o, h, l, c = n[d]
        pc = n[p][3]
        v = (vx[d][3] / vx[p][3] - 1) * 100 if d in vx and p in vx and vx[p][3] else None
        return {"day": str(d), "chg": (c / pc - 1) * 100, "range": (h - l) / pc * 100, "gap": (o / pc - 1) * 100, "oc": (c / o - 1) * 100, "vix": v}

    def summary(rows: list[dict]) -> dict:
        rows = [r for r in rows if r]
        if not rows:
            return {"days": 0}
        vs = [r["vix"] for r in rows if r["vix"] is not None]
        return {"days": len(rows), "avg_abs_move_pct": round(statistics.mean(abs(r["chg"]) for r in rows), 2), "median_abs_move_pct": round(statistics.median(abs(r["chg"]) for r in rows), 2),
                "avg_range_pct": round(statistics.mean(r["range"] for r in rows), 2), "avg_abs_gap_pct": round(statistics.mean(abs(r["gap"]) for r in rows), 2),
                "up_pct": round(100 * sum(r["chg"] > 0 for r in rows) / len(rows), 1), "big_moves_1pct": sum(abs(r["chg"]) >= 1 for r in rows),
                "vix_fell_pct": round(100 * sum(v < 0 for v in vs) / len(vs), 1) if vs else None, "avg_vix_change_pct": round(statistics.mean(vs), 1) if vs else None,
                "median_vix_change_pct": round(statistics.median(vs), 1) if vs else None}
    rbi_days = [date.fromisoformat(x) for x in RBI if date.fromisoformat(x) in n]
    fed_react = []
    for x in FOMC:
        d = date.fromisoformat(x)
        r = next((k for k in days if k > d), None)
        if r:
            fed_react.append(r)
    ev = set(rbi_days) | set(fed_react)
    normal = [row(d) for d in days if d not in ev]
    out = {"generated": datetime.now().isoformat(timespec="seconds"), "from": str(days[0]), "to": str(days[-1]),
           "status": "VERIFIED_HISTORICAL: Yahoo Finance daily ^NSEI and ^INDIAVIX; event dates from RBI MPC schedules and Federal Reserve FOMC calendars",
           "rbi_day": summary([row(d) for d in rbi_days]), "fed_next_session": summary([row(d) for d in fed_react]), "normal_day": summary(normal),
           "rbi_rows": [row(d) for d in rbi_days], "fed_rows": [row(d) for d in fed_react]}
    for k in ("rbi_rows", "fed_rows"):
        out[k] = [{kk: (round(v, 2) if isinstance(v, float) else v) for kk, v in r.items()} for r in out[k] if r]
    (ROOT / "docs/models/event_study.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("from", "to", "rbi_day", "fed_next_session", "normal_day")}, indent=1))


if __name__ == "__main__":
    main()

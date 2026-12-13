"""1-minute candles for the Charts page: NIFTY, the near-the-money NIFTY options (this expiry, ATM +/- 3 strikes, calls and puts) and
every NIFTY option in your INDmoney account that has not expired (from audit_trail.json and broker.json; security_id is the NSE token).

Exchange candles from Upstox, never made up:
  - each finished minute from the OHLC quote (one call for every instrument, `prev_ohlc` at 1-minute interval), polled every 15 seconds;
  - the part of the day before the engine saw an instrument, once, from the intraday candle API; for your own options also the two
    sessions before today (the historical candle API), so your earlier buys and sells sit on the chart.
Written as one small file per instrument, so a phone downloads only the chart it shows:
  cx_index.json      the list: {"series": [{"key", "label", "src": nifty|yours|chain, "kind", "strike", "expiry", "file", "last", "n"}]}
  cx_<id>.json       one instrument: {..., "t0": epoch seconds, "c": [[minutes after t0, o, h, l, c, v], ...]}
These are rebuilt from Upstox every run, so they are kept out of git (.gitignore) and only published to the data branch.
Read-only: nothing here places an order."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
NIFTY_KEY = "NSE_INDEX|Nifty 50"
WIDTH = 3                                   # strikes either side of the money
POLL_S = 15
MAX_YOURS = 12


def _epoch(day: str, hm: str) -> int:
    return int(datetime.fromisoformat(f"{day}T{hm}:00").replace(tzinfo=IST).timestamp())


class Feed:
    """The day's candles per instrument: {key: {epoch minute start: [o, h, l, c, v]}} plus a label per key."""

    def __init__(self):
        self.day = ""
        self.meta: dict[str, dict] = {}
        self.c: dict[str, dict[int, list]] = {}
        self.filled: set[str] = set()
        self.last_poll = 0.0

    # --------------------------------------------------------------------------------------------------- which instruments
    def want(self, today: str, chain: dict | None, yours: list[dict]) -> list[str]:
        """Sets today's instruments. chain: fno_chain.json; yours: [{key, label, kind, strike, expiry}]. Returns keys to poll."""
        if self.day != today:
            self.day, self.c, self.filled = today, {}, set()               # refilled with the sessions before today by `fill`
            self.meta = {k: v for k, v in self.meta.items() if v["src"] == "yours" and (v.get("expiry") or "") >= today}
        self.meta[NIFTY_KEY] = {"key": NIFTY_KEY, "label": "NIFTY 50", "src": "nifty"}
        ch = chain or {}
        if ch.get("rows") and ch.get("atm"):
            atm = float(ch["atm"])
            for r in ch["rows"]:
                k = float(r["k"])
                if abs(k - atm) <= WIDTH * 50 + 1:
                    for kd in ("ce", "pe"):
                        o = r.get(kd) or {}
                        if o.get("key") and o["key"] not in self.meta:
                            self.meta[o["key"]] = {"key": o["key"], "label": f"NIFTY {k:.0f} {kd.upper()}", "src": "chain", "kind": kd.upper(),
                                                   "strike": k, "expiry": ch.get("expiry")}
        for y in yours[:MAX_YOURS]:
            if (y.get("expiry") or "9999") >= today:
                self.meta[y["key"]] = {**self.meta.get(y["key"], {}), **y, "src": "yours"}
        return list(self.meta)

    # --------------------------------------------------------------------------------------------------- the candles
    def add_quotes(self, data: dict) -> int:
        """data: the OHLC quote response's `data` (any key style). Records each finished minute (`prev_ohlc`). Returns candles added."""
        n = 0
        for v in (data or {}).values():
            key, p = v.get("instrument_token"), v.get("prev_ohlc") or {}
            if key not in self.meta or not p.get("ts") or p.get("open") is None:
                continue
            ts = int(p["ts"]) // 1000
            if datetime.fromtimestamp(ts, IST).strftime("%Y-%m-%d") != self.day or not ("09:15" <= datetime.fromtimestamp(ts, IST).strftime("%H:%M") <= "15:29"):
                continue
            row = self.c.setdefault(key, {})
            if ts not in row:
                n += 1
            row[ts] = [p["open"], p["high"], p["low"], p["close"], int(p.get("volume") or 0)]
        return n

    def add_candles(self, key: str, day: str, candles: list) -> None:
        """candles: [[HH:MM, o, h, l, c, v], ...] for one session (the intraday or historical API), oldest first."""
        row = self.c.setdefault(key, {})
        for hm, o, h, l, c, v in candles:
            if not ("09:15" <= hm <= "15:29"):
                continue
            ts = _epoch(day, hm)
            row.setdefault(ts, [o, h, l, c, int(v or 0)])

    def fill(self, key: str, past: dict[str, list], today_candles: list | None) -> None:
        """Earlier minutes for one instrument: past = {day: candles} from the historical API (the last session for NIFTY and the
        strikes, the last two for your options; the strikes keep only that session's last 150 minutes, enough for the indicators)."""
        src = self.meta.get(key, {}).get("src")
        days = sorted(d for d in past if d < self.day)[-(2 if src == "yours" else 1):]
        for d in days:
            self.add_candles(key, d, past[d][-150:] if src == "chain" else past[d])
        if today_candles:
            self.add_candles(key, self.day, today_candles)
        self.filled.add(key)

    def to_fill(self) -> list[str]:
        """Instruments whose earlier minutes have not been fetched yet: NIFTY and yours first."""
        order = {"nifty": 0, "yours": 1, "chain": 2}
        return sorted((k for k in self.meta if k not in self.filled), key=lambda k: order[self.meta[k]["src"]])

    # --------------------------------------------------------------------------------------------------- the files
    def series(self, key: str) -> dict | None:
        row = self.c.get(key)
        if not row:
            return None
        ts = sorted(row)
        t0 = ts[0]
        return {**self.meta[key], "t0": t0, "c": [[(t - t0) // 60, *[round(float(x), 2) for x in row[t][:4]], row[t][4]] for t in ts]}

    @staticmethod
    def file_of(key: str) -> str:
        return "cx_NIFTY.json" if key == NIFTY_KEY else "cx_" + key.replace("|", "_").replace(" ", "") + ".json"

    def files(self, now: datetime, only: set[str] | None = None) -> dict[str, dict]:
        """{file name: content}: the index, and each instrument's candles (only those in `only`, when given)."""
        idx, out = [], {}
        for k, m in self.meta.items():
            s = self.series(k)
            if not s:
                continue
            last = s["c"][-1]
            idx.append({k_: m.get(k_) for k_ in ("key", "label", "src", "kind", "strike", "expiry", "status")} |
                       {"file": self.file_of(k), "n": len(s["c"]), "last": [s["t0"] + 60 * last[0], last[4]]})
            if only is None or k in only:
                out[self.file_of(k)] = {"at": now.strftime("%H:%M:%S"), "day": self.day, **s}
        order = {"nifty": 0, "yours": 1, "chain": 2}
        idx.sort(key=lambda x: (order[x["src"]], x.get("status") != "OPEN", -(x.get("strike") or 0) if x["src"] == "chain" else 0))
        out["cx_index.json"] = {"at": now.strftime("%H:%M:%S"), "day": self.day, "series": idx,
                                "status": "LIVE: Upstox 1-minute exchange candles" if idx else "waiting for the first minute"}
        return out


def yours_from(audit: dict, broker: dict) -> list[dict]:
    """Your NIFTY options: every contract in the audit trail and every open position, newest expiry first."""
    seen: dict[str, dict] = {}
    for c in (audit or {}).get("contracts") or []:
        if c.get("sid") and c.get("kind") in ("CE", "PE"):
            seen["NSE_FO|" + str(c["sid"])] = {"key": "NSE_FO|" + str(c["sid"]), "label": c.get("name") or f"NIFTY {c.get('strike')} {c['kind']}",
                                               "kind": c["kind"], "strike": c.get("strike"), "expiry": c.get("expiry"), "status": c.get("status")}
    for r in (broker or {}).get("open") or []:
        if r.get("symbol") == "NIFTY" and r.get("kind") in ("CE", "PE") and r.get("security_id"):
            k = "NSE_FO|" + str(r["security_id"])
            seen.setdefault(k, {"key": k, "label": f"NIFTY {float(r.get('strike') or 0):.0f} {r['kind']}", "kind": r["kind"],
                                "strike": r.get("strike"), "expiry": r.get("expiry"), "status": "OPEN"})
    return sorted(seen.values(), key=lambda y: (y.get("status") != "OPEN", y.get("expiry") or ""), reverse=False)

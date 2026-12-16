"""Upstox read-only market data (Analytics token). One place for every call the desks make.

Quotes take 500 instruments per call, so all ~2,760 NSE equities come back in about 5 seconds.
The token only reads; it cannot place, change or cancel an order.
"""
from __future__ import annotations

import gzip
import json
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "paper-desk/1.0"
_cache: dict = {}


LOAD = {"minute": "", "calls": 0, "refused": 0, "last": (0, 0)}   # Upstox calls this minute, and how many it refused (HTTP 429), for the status line
_lock = threading.Lock()


def _count(refused: bool = False) -> None:
    m = time.strftime("%H:%M")
    with _lock:
        if LOAD["minute"] != m:
            LOAD["last"], LOAD["minute"], LOAD["calls"], LOAD["refused"] = (LOAD["calls"], LOAD["refused"]), m, 0, 0
        LOAD["calls"] += int(not refused)
        LOAD["refused"] += int(refused)


def _get(url: str, token: str = "") -> bytes:
    h = {"Accept": "application/json", "User-Agent": UA}
    if token and token != "proxy-injected":       # in the build sandbox the network proxy adds the real header itself
        h["Authorization"] = f"Bearer {token}"
    api = "api.upstox.com" in url
    wait = 20 if "/market-quote/" in url else 60   # a quote that has not come in 20 seconds is better asked again than waited for
    for attempt in (0, 1):
        try:
            if api:
                _count()
            return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=wait).read()
        except urllib.error.HTTPError as e:
            if api and e.code == 429:
                _count(refused=True)
            if attempt == 0 and (e.code == 429 or e.code >= 500):   # a rate limit or a passing server fault (502, 503, 504): wait a moment and try once more
                time.sleep(1.0 + random.random())
                continue
            raise
        except (TimeoutError, OSError) as e:      # a read that timed out or a dropped connection: a read is safe to repeat once
            if attempt == 0 and not isinstance(e, urllib.error.HTTPError):
                time.sleep(0.5 + random.random())
                continue
            raise
    raise RuntimeError("unreachable")


def _post(url: str, body: dict, token: str = "") -> bytes:
    h = {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": UA}
    if token and token != "proxy-injected":
        h["Authorization"] = f"Bearer {token}"
    return urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(body).encode(), headers=h, method="POST"), timeout=30).read()


def margin_calc(token: str, legs: list[tuple]) -> dict:
    """Upstox's own margin calculator. legs: [(instrument_key, quantity, 'BUY'|'SELL')]; NSE quantity is in units (lots x lot size), MCX in lots.
    Buys go first so the hedge benefit is counted. Returns {'final': rupees, 'required': rupees, 'legs': [rupees per leg]}."""
    legs = sorted(legs, key=lambda x: x[2] != "BUY")
    body = {"instruments": [{"instrument_key": k, "quantity": int(q), "transaction_type": s, "product": "D"} for k, q, s in legs]}
    d = json.loads(_post("https://api.upstox.com/v2/charges/margin", body, token)).get("data", {})
    return {"final": float(d["final_margin"]), "required": float(d["required_margin"]), "legs": [float(m.get("total_margin") or 0) for m in d.get("margins", [])]}


def instruments(exchange: str) -> list[dict]:
    if exchange not in _cache:
        _cache[exchange] = json.loads(gzip.decompress(_get(f"https://assets.upstox.com/market-quote/instruments/exchange/{exchange}.json.gz")))
    return _cache[exchange]


def quotes(keys: list[str], token: str) -> dict[str, dict]:
    """{instrument_key: quote} with last_price, net_change, ohlc, volume, depth, oi."""
    out: dict[str, dict] = {}
    for i in range(0, len(keys), 500):
        q = urllib.parse.quote(",".join(keys[i:i + 500]), safe=",")
        data = json.loads(_get("https://api.upstox.com/v2/market-quote/quotes?instrument_key=" + q, token)).get("data", {})
        for v in data.values():
            out[v.get("instrument_token", "")] = v
    return out


def _depth_qty(v: dict, side: str) -> float:
    """Quantity waiting at the best five prices on one side of a full quote's order book ('buy' or 'sell')."""
    return float(sum(float(x.get("quantity") or 0) for x in ((v.get("depth") or {}).get(side) or [])[:5]))


def equity_rows(token: str) -> list[dict]:
    """Real-time snapshot of every NSE equity: price, change on the previous close, day high and low, volume, open, VWAP the order book's total buy and sell quantity, and the quantity at the best five bids and offers."""
    keys = [x["instrument_key"] for x in instruments("NSE") if x.get("segment") == "NSE_EQ" and x.get("instrument_type") == "EQ"]
    rows = []
    for v in quotes(keys, token).values():
        last, net, oh = v.get("last_price"), v.get("net_change"), v.get("ohlc") or {}
        if not last or net is None or not v.get("volume") or last - net <= 0:
            continue
        rows.append({"symbol": v["symbol"], "price": float(last), "chg_pct": net / (last - net) * 100, "day_high": float(oh.get("high") or last),
                     "day_low": float(oh.get("low") or last), "volume": float(v["volume"]), "open": float(oh.get("open") or 0), "prev_close": float(last - net),
                     "vwap": float(v.get("average_price") or 0), "buy_qty": float(v.get("total_buy_quantity") or 0), "sell_qty": float(v.get("total_sell_quantity") or 0),
                     "bid5": _depth_qty(v, "buy"), "ask5": _depth_qty(v, "sell")})
    return rows


def expiries(token: str, underlying_key: str) -> list[str]:
    if ("exp", underlying_key) not in _cache:
        d = json.loads(_get("https://api.upstox.com/v2/option/contract?instrument_key=" + urllib.parse.quote(underlying_key, safe=""), token)).get("data", [])
        _cache[("exp", underlying_key)] = sorted({x["expiry"] for x in d}), {x["expiry"]: x.get("lot_size") for x in d}
    return _cache[("exp", underlying_key)][0]


def lot_size(underlying_key: str, expiry: str) -> int:
    return int(_cache[("exp", underlying_key)][1].get(expiry) or 0)


def option_chain(token: str, underlying_key: str, expiry: str) -> list[dict]:
    q = f"instrument_key={urllib.parse.quote(underlying_key, safe='')}&expiry_date={expiry}"
    return json.loads(_get("https://api.upstox.com/v2/option/chain?" + q, token)).get("data", [])


def holiday(token: str, day: str) -> dict:
    """Exchange holiday for one date (YYYY-MM-DD): {"name", "closed": [exchanges], "open": {exchange: (start epoch, end epoch)}}.
    On a normal trading day both are empty."""
    rows = json.loads(_get(f"https://api.upstox.com/v2/market/holidays/{day}", token)).get("data") or []
    out = {"name": "", "closed": [], "open": {}}
    for h in rows:
        out["name"] = h.get("description") or out["name"]
        out["closed"] += [x for x in h.get("closed_exchanges") or [] if x not in out["closed"]]
        for o in h.get("open_exchanges") or []:
            out["open"][o["exchange"]] = (o["start_time"] / 1000, o["end_time"] / 1000)
    return out


def ohlc_1m(keys: list[str], token: str) -> dict[str, dict]:
    """The last finished minute (`prev_ohlc`) and the forming one (`live_ohlc`) for many instruments, 500 a call: {key: quote}."""
    out: dict[str, dict] = {}
    for i in range(0, len(keys), 500):
        q = urllib.parse.quote(",".join(keys[i:i + 500]), safe=",")
        data = json.loads(_get("https://api.upstox.com/v3/market-quote/ohlc?interval=I1&instrument_key=" + q, token)).get("data", {})
        for v in data.values():
            out[v.get("instrument_token", "")] = v
    return out


def minutes_between(token: str, key: str, frm: str, to: str) -> dict[str, list[list]]:
    """1-minute candles of past sessions (YYYY-MM-DD to YYYY-MM-DD, at most a month): {day: [[HH:MM, o, h, l, c, v], ...] oldest first}."""
    url = f"https://api.upstox.com/v3/historical-candle/{urllib.parse.quote(key, safe='')}/minutes/1/{to}/{frm}"
    out: dict[str, list[list]] = {}
    for k in reversed(json.loads(_get(url, token)).get("data", {}).get("candles", [])):
        out.setdefault(k[0][:10], []).append([k[0][11:16], k[1], k[2], k[3], k[4], int(k[5])])
    return out


def intraday(token: str, key: str, minutes: int = 5) -> list[list]:
    """Today's candles for one instrument, oldest first: [HH:MM, open, high, low, close, volume]."""
    url = f"https://api.upstox.com/v3/historical-candle/intraday/{urllib.parse.quote(key, safe='')}/minutes/{minutes}"
    c = json.loads(_get(url, token)).get("data", {}).get("candles", [])
    return [[k[0][11:16], k[1], k[2], k[3], k[4], int(k[5])] for k in reversed(c)]

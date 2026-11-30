"""Your INDmoney account (INDstocks API), read every minute: F&O buying power, funds, open F&O positions with live P&L, and today's orders.

The access token, either way:
  1. Set once, never pasted again: GitHub secrets INDMONEY_CLIENT_ID (the Client ID shown after you set up TOTP on
     indstocks.com/app/api-trading/access-tokens), INDMONEY_MPIN and INDMONEY_TOTP_SECRET (the authenticator secret shown once during that
     setup). The engine then generates a fresh token itself after 07:00 IST each day, when the old one expires (POST
     api.indmoney.com/generate/token with a 6-digit code it computes from the secret).
  2. Or paste the day's token as the secret INDSTOCKS_TOKEN (it expires at 07:00 IST the next day).
The token lives only in this process: it is never written to a file or to the published data. Everything here only reads: nothing places
an order. Only one TOTP-made token is live at a time, so a second program generating tokens for the same account would log this one out.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import struct
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
GEN_URL = "https://api.indmoney.com/generate/token"


def totp(secret_b32: str, t: float | None = None, step: int = 30, digits: int = 6) -> str:
    """RFC 6238 code from a base32 secret (what an authenticator app shows)."""
    s = secret_b32.replace(" ", "").upper()
    key = base64.b32decode(s + "=" * (-len(s) % 8))
    msg = struct.pack(">Q", int((time.time() if t is None else t) // step))
    h = hmac.new(key, msg, hashlib.sha1).digest()
    o = h[-1] & 0x0F
    return str((struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF) % 10 ** digits).zfill(digits)


def _post(url: str, headers: dict, body: dict) -> tuple[int, dict]:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={**headers, "Content-Type": "application/json", "User-Agent": "paper-desk/1.0"}, method="POST")
    try:
        r = urllib.request.urlopen(req, timeout=20)
        return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {"message": str(e)[:120]}


class Auth:
    """The day's access token: the pasted one, or one generated from the TOTP secret after 07:00 IST (at most once a day, backing off on failure)."""

    def __init__(self, env: dict, post=_post):
        self.manual = (env.get("INDSTOCKS_TOKEN") or "").strip()
        self.cid, self.mpin, self.secret = (env.get("INDMONEY_CLIENT_ID") or "").strip(), (env.get("INDMONEY_MPIN") or "").strip(), (env.get("INDMONEY_TOTP_SECRET") or "").strip()
        self.post, self.token, self.made, self.next_try, self.status = post, None, None, 0.0, ""

    @property
    def auto(self) -> bool:
        return bool(self.cid and self.mpin and self.secret)

    def ensure(self, now: datetime) -> str | None:
        if self.auto:
            cutoff = now.replace(hour=7, minute=0, second=0, microsecond=0)
            stale = self.made is None or (now >= cutoff and self.made < cutoff)
            if stale and time.time() >= self.next_try:
                code, r = self.post(GEN_URL, {"x-api-key": self.cid}, {"mpin": self.mpin, "totp": totp(self.secret)})
                tok = ((r or {}).get("data") or {}).get("token") or (r or {}).get("token")
                if code == 200 and tok:
                    self.token, self.made, self.status = tok, now, f"token generated at {now.strftime('%H:%M')} from your authenticator secret"
                else:
                    self.next_try = time.time() + 16 * 60                      # never hammer: a wrong code counts toward a 15-minute lockout
                    self.status = f"could not generate a token (HTTP {code}): {str((r or {}).get('message') or (r or {}).get('error') or '')[:80]}"
            if self.token:
                return self.token
        if self.manual:
            self.status = self.status or "using the pasted INDSTOCKS_TOKEN (expires 07:00 IST)"
            return self.manual
        if not self.auto:
            self.status = "not connected: add INDMONEY_CLIENT_ID, INDMONEY_MPIN and INDMONEY_TOTP_SECRET (or INDSTOCKS_TOKEN) as GitHub secrets"
        return None

    def expired(self) -> None:
        """The broker refused the token: make a new one at the next chance (auto mode)."""
        self.made = None


def _expiry(s: str) -> str | None:
    try:
        return datetime.strptime(str(s).strip()[:10], "%m/%d/%Y").date().isoformat()
    except Exception:
        return None


def position_rows(data: list, ltp_of=None) -> list[dict]:
    """Open positions (net quantity not zero) with live P&L where a price is known. ltp_of(row) -> price or None."""
    out = []
    for p in data or []:
        q = float(p.get("net_qty") or 0)
        row = {"symbol": p.get("symbol"), "segment": p.get("segment"), "product": p.get("product"), "security_id": p.get("security_id"),
               "kind": p.get("drv_option_type") or ("FUT" if str(p.get("drv_instrument") or "").startswith("FUT") else None),
               "strike": p.get("drv_strike_price"), "expiry": _expiry(p.get("drv_expiry_date")), "qty": q, "avg": float(p.get("avg_price") or 0),
               "realized": round(float(p.get("realized_profit") or 0), 2), "buy_qty": p.get("buy_qty"), "sell_qty": p.get("sell_qty")}
        row["name"] = " ".join(str(x) for x in (row["symbol"], row["expiry"] or "", int(row["strike"]) if row["strike"] else "", row["kind"] or "") if x)
        ltp = ltp_of(row) if ltp_of and q else None
        row["ltp"] = ltp
        row["pnl"] = round((ltp - row["avg"]) * q + row["realized"], 2) if ltp is not None else None
        if q or row["realized"]:
            out.append(row)
    return out


def snapshot(client, now: datetime, ltp_of=None) -> dict:
    """{ok, broker, at, buying_power, funds, positions, orders, pnl_today} or {ok: False, reason}. client: indstocks.Client."""
    f = client.funds()
    if not f.get("ok"):
        return {"ok": False, "broker": "INDmoney", "at": now.isoformat(timespec="seconds"), "reason": f"funds not available (HTTP {f.get('code')}): {str(f.get('error') or '')[:80]}",
                "code": f.get("code")}
    d = f.get("data") or {}
    av = d.get("detailed_avl_balance") or {}
    pos = client.call("GET", "/portfolio/positions")
    ob = client.order_book()
    rows = position_rows(pos.get("data") if pos.get("ok") else [], ltp_of)
    orders = []
    for o in (ob.get("data") if ob.get("ok") else []) or []:
        orders.append({"id": o.get("id"), "time": str(o.get("created_at") or "")[11:19], "name": o.get("name"), "side": o.get("txn_type"), "type": o.get("order_type"),
                       "qty": o.get("requested_qty"), "filled": o.get("traded_qty"), "price": o.get("traded_price") or o.get("requested_price"), "status": o.get("status"),
                       "segment": o.get("segment"), "security_id": o.get("security_id")})
    real, unreal = float(d.get("realized_pnl") or 0), float(d.get("unrealized_pnl") or 0)
    return {"ok": True, "broker": "INDmoney", "at": now.isoformat(timespec="seconds"), "buying_power": av.get("option_buy"),
            "funds": {"start_of_day": d.get("sod_balance"), "withdrawable": d.get("withdrawal_balance"), "option_buy": av.get("option_buy"), "option_sell": av.get("option_sell"),
                      "future": av.get("future"), "eq_intraday": av.get("eq_mis"), "eq_delivery": av.get("eq_cnc"), "realized_pnl": real, "unrealized_pnl": unreal,
                      "fno_charges": d.get("fno_charges"), "brokerage": d.get("brokerage")},
            "pnl_today": round(real + unreal, 2), "positions": rows, "open": [r for r in rows if r["qty"]], "orders": sorted(orders, key=lambda o: o["time"], reverse=True)[:60],
            "positions_ok": bool(pos.get("ok")), "orders_ok": bool(ob.get("ok"))}


def ledger_add(ledger: list, snap: dict, day: str) -> list:
    """Keep every filled order (your real trades) across days, newest first, without duplicates."""
    have = {x["id"] for x in ledger}
    for o in snap.get("orders") or []:
        if o.get("id") and o["id"] not in have and str(o.get("status") or "").upper() in ("SUCCESS", "COMPLETE", "EXECUTED", "FILLED") and float(o.get("filled") or 0) > 0:
            ledger.insert(0, {**o, "day": day})
            have.add(o["id"])
    return ledger[:3000]

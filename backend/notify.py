"""Phone alerts through ntfy.sh: free, no account. Set NTFY_TOPIC to a long random name, install the ntfy app, subscribe to that name.
Anyone who knows the topic name can read the alerts, so keep it private. Nothing here places an order."""
from __future__ import annotations

import os
import time
import urllib.request

STATS: dict = {}                       # "late" / "lost": messages that went out on a later try, or never; "error": the last failure
QUEUE: list = []                       # important messages that failed, waiting for flush()
RETRY_S, KEEP_S = 20, 300
HOLD = None     # set by the engine: HOLD(title) -> True to keep a phone alert back (your daily loss STOP holds every BUY alert)


def enabled() -> bool:
    """True when phone alerts are configured (the NTFY_TOPIC secret is set)."""
    return bool(os.environ.get("NTFY_TOPIC", "").strip())


def send(title: str, body: str, priority: int = 3, tags: str = "", links: list[tuple[str, str]] | None = None, again: bool = True) -> str:
    """"sent", "held" (kept back by today's STOP), "off" (alerts not set up) or "failed". A message of priority 4 or 5 that fails is tried again
    by flush() for five minutes, so a SELL or a SWITCH is not lost to one bad minute of the network; again=False when the caller retries itself.
    links: up to three (label, url) buttons on the alert, e.g. Approve / Reject (they open the URL; nothing is approved by the tap alone)."""
    if HOLD is not None:
        try:
            if HOLD(title):
                return "held"
        except Exception:
            pass
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        return "off"
    try:
        h = {"Title": title.encode("ascii", "ignore").decode(), "Priority": str(priority), "User-Agent": "desk/1.0"}
        if tags:
            h["Tags"] = tags
        if links:
            h["Actions"] = "; ".join(f"view, {lab}, {url}, clear=true" for lab, url in links[:3])
        req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=body.encode("utf-8"), headers=h, method="POST")
        urllib.request.urlopen(req, timeout=10).read()
        return "sent"
    except Exception as e:
        STATS["error"] = f"{time.strftime('%H:%M', time.gmtime(time.time() + 19800))} {type(e).__name__}{' ' + str(e.code) if hasattr(e, 'code') else ''}"      # never the address: it holds the private topic
        if again and priority >= 4:
            QUEUE.append({"t": time.time(), "last": time.time(), "a": (title, body, priority, tags, links)})
            del QUEUE[:-30]
        return "failed"


def push(title: str, body: str, priority: int = 3, tags: str = "", links: list[tuple[str, str]] | None = None) -> bool:
    return send(title, body, priority, tags, links) == "sent"


def flush() -> int:
    """Once a pass: the important messages that failed, tried again every 20 seconds for five minutes. Returns how many went out."""
    n, now = 0, time.time()
    for q in list(QUEUE):
        if now - q["last"] < RETRY_S:
            continue
        q["last"] = now
        title, body, pr, tags, links = q["a"]
        late = int(now - q["t"])
        r = send(title, f"{body}\n(sent {late} seconds late: the alert service did not answer the first time)", pr, tags, links, again=False)
        if r != "failed" or late >= KEEP_S:
            QUEUE.remove(q)
            STATS["late" if r == "sent" else "lost" if r == "failed" else "dropped"] = STATS.get("late" if r == "sent" else "lost" if r == "failed" else "dropped", 0) + 1
            n += r == "sent"
    return n


def ticket(t: dict) -> tuple[str, str]:
    """A trade as a ticket you can key into the Upstox app yourself: what to buy or sell, how many, at what price, where the stop is."""
    if t["desk"] == "FNO":
        u, hz = t.get("underlying", "NIFTY"), t.get("horizon", "daily")
        legs = "\n".join(f"{'SELL' if l['side'] == 'S' else 'BUY'} {u} {l['strike']} {l['kind']} @ {l['entry']}" for l in (t.get("legs") or []))
        hold = "Held position: keep it until the target, stop or expiry rule fires; the exit alert tells you when." if hz in ("weekly", "monthly") else "Intraday: flat by 15:15."
        return f"F&O {hz}: {t['label']}", f"{legs}\nLot {t.get('lot')} x {t.get('qty')}. Max loss {t.get('max_loss_rs') or 'see margin'}, margin {t.get('margin_rs')}.\n{hold}\n{t.get('reason', '')}"
    side = "SELL (short, intraday)" if t["side"] == "SHORT" else "BUY"
    if t.get("horizon") == "scalp":
        return f"SCALP {side}: {t['label'].rsplit(' ', 1)[0]}", f"Qty {t['qty']} at about {t['entry']}, product INTRADAY. Stop-loss {t.get('stop')}, target {t.get('target_px')}. Out within {t.get('hold_min')} minutes at the latest.\n{t.get('reason', '')}"
    return f"{side}: {t['label'].rsplit(' ', 1)[0]}", f"Qty {t['qty']} at about {t['entry']} (use a limit order a hair through the market). Stop {t.get('stop')}. Exit by 15:10.\n{t.get('reason', '')}"


def _n(x) -> str:
    return f"{float(x):,.2f}".rstrip("0").rstrip(".") if x is not None else "?"


def option_buy(t: dict) -> tuple[str, str]:
    """The desk bought (or opened) an options position: each leg as you would key it into INDmoney."""
    u, lot, q = t.get("underlying", "NIFTY"), t.get("lot") or 65, t.get("qty") or 1
    legs = t.get("legs") or []
    head = " + ".join(f"{'SELL' if l['side'] == 'S' else 'BUY'} {u} {int(float(l['strike'])):,} {l['kind']}" for l in legs) or t.get("label", "")
    px = " + ".join(_n(l.get("entry")) for l in legs)
    cost = sum(float(l.get("entry") or 0) * lot * q * (-1 if l["side"] == "S" else 1) for l in legs)
    one = len(legs) == 1 and legs[0]["side"] == "B"
    e0 = float(legs[0].get("entry") or 0) if one else 0.0            # stop_u / target_u are premium points away from the entry
    stop = f" Stop {_n(e0 - float(t['stop_u']))}." if one and t.get("stop_u") and float(t["stop_u"]) < e0 else ""
    tgt = f" Target {_n(e0 + float(t['target_u']))}." if one and t.get("target_u") else ""
    ex = f" Expiry {t['expiry']}." if t.get("expiry") else ""
    return (f"{head} @ {px}", f"{q} lot{'s' if q > 1 else ''} of {lot} · {'cost' if cost >= 0 else 'credit'} Rs {abs(cost):,.0f}.{tgt}{stop}{ex} "
            f"{t.get('book_name') or t.get('strategy', '')}: {t.get('reason', '')}")


def option_sell(t: dict) -> tuple[str, str]:
    """The desk closed an options position: the exit price of each leg, the % move and the result after charges."""
    u, legs = t.get("underlying", "NIFTY"), t.get("legs") or []
    parts = []
    for l in legs:
        e, x = float(l.get("entry") or 0), l.get("exit") if l.get("exit") is not None else l.get("last")
        if x is None and len(legs) == 1:
            x = t.get("exit_premium")
        ch = f" ({(float(x) / e - 1) * 100:+.1f}%)" if x is not None and e else ""
        parts.append(f"{'BUY BACK' if l['side'] == 'S' else 'SELL'} {u} {int(float(l['strike'])):,} {l['kind']}" + (f" @ {_n(x)}{ch}" if x is not None else ""))
    pnl = float(t.get("pnl_rs") or 0)
    o, c = str(t.get("opened") or ""), str(t.get("closed") or "")
    held = f" Held {o[:5]} to {c[:5]}." if o[2:3] == ":" and c[2:3] == ":" else ""
    return (" + ".join(parts) or f"EXIT {t.get('label', '')}", f"{'Profit' if pnl > 0 else 'Loss'} Rs {pnl:+,.0f} after charges. Why: {t.get('why', '')}.{held} "
            "Close yours on INDmoney if you took it.")

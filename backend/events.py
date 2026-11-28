"""Big scheduled days that move Indian markets (docs/models/events.json): RBI and Fed decisions, GDP and jobs data, index rebalances.

For each event, every minute:
  status     upcoming (with a countdown), today, just out (first 90 minutes), out
  hits       the NIFTY session where it shows: the same session if it lands during market hours, else the next session
  result     after release, the matching headlines from the news feed, quoted as published
  reaction   NIFTY and Bank Nifty since the release (same-session events), or on the session it hits (gap and move so far); for an index
             rebalance, the named stocks' moves today
  measured   how NIFTY and India VIX behaved on past days of the same kind (quant/run_event_study.py -> docs/models/event_study.json)
Alerts go to the phone the evening before (18:00), 30 minutes before a same-session event, and once the result is out (20 minutes after a
same-session release; at 09:30 on the session it hits for an overnight one).
On a day with a same-session event that has "delay_entry_to" (the RBI decision at 10:00), the F&O desk's 10:00 entry moves to that time
so its call or put tilt follows the market's first answer. Nothing here places an order.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def load(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return {"events": []}


def when(ev: dict) -> datetime:
    return datetime.fromisoformat(ev["at"]).replace(tzinfo=IST)


def _session_open(t: datetime) -> bool:
    return t.weekday() < 5 and "09:15" <= t.strftime("%H:%M") <= "15:30"


def impact_day(ev: dict, holidays: set | None = None) -> date:
    """The NIFTY session that first trades on the news."""
    t = when(ev)
    hol = holidays or set()
    if t.weekday() < 5 and t.strftime("%H:%M") <= "15:30" and t.date().isoformat() not in hol:
        return t.date()
    d = t.date() + timedelta(days=1)
    while d.weekday() >= 5 or d.isoformat() in hol:
        d += timedelta(days=1)
    return d


def _countdown(mins: float) -> str:
    if mins < 60:
        return f"in {max(1, int(mins))} min"
    h = mins / 60
    if h < 24:
        return f"in {int(h)} h {int(mins % 60)} min"
    d = int(h // 24)
    return f"in {d} day{'s' if d != 1 else ''} {int(h % 24)} h"


def _news_time(s: str, year: int) -> datetime | None:
    m = re.match(r"\s*(\d{1,2})\s+([A-Za-z]{3})\s+(\d{1,2}):(\d{2})", str(s or ""))
    if not m or m.group(2).lower() not in MON:
        return None
    return datetime(year, MON[m.group(2).lower()], int(m.group(1)), int(m.group(3)), int(m.group(4)), tzinfo=IST)


def headlines(ev: dict, news: list, since: datetime, n: int = 3) -> list[dict]:
    """Feed headlines that name the event, seen after `since` (newest first)."""
    rx = re.compile(r"\b(" + "|".join(re.escape(k) for k in ev.get("keywords") or []) + r")\b", re.I) if ev.get("keywords") else None
    out = []
    for x in reversed(news or []):
        h = str(x.get("headline") or "")
        t = _news_time(x.get("time"), since.year)
        if rx and rx.search(h) and t and t >= since:
            out.append({"headline": h[:220], "source": x.get("source"), "time": x.get("time")})
        if len(out) >= n:
            break
    return out


def measured_text(key: str | None, study: dict) -> str | None:
    s, base = (study or {}).get(key or ""), (study or {}).get("normal_day")
    if not s or not base or not s.get("days"):
        return None
    what = {"rbi_day": "RBI policy days", "fed_next_session": "sessions after a Fed decision"}.get(key, "days like this")
    return (f"On {s['days']} past {what} (2022-26) NIFTY moved {s['avg_abs_move_pct']:.2f}% on average (a normal day {base['avg_abs_move_pct']:.2f}%) and rose on "
            f"{s['up_pct']:.0f}% of them. India VIX fell on {s['vix_fell_pct']:.0f}% of them (normal days {base['vix_fell_pct']:.0f}%): options usually lose value once the news is out.")


def build(now: datetime, cfg: dict, state: dict, news: list | None = None, india: dict | None = None, study: dict | None = None,
          ahead_days: int = 21) -> list[dict]:
    """The events from two days ago to `ahead_days` ahead, with status, countdown, headlines and reaction. state keeps release snapshots."""
    india, snaps = india or {}, state.setdefault("snap", {})
    out = []
    for ev in cfg.get("events") or []:
        t = when(ev)
        mins = (t - now).total_seconds() / 60
        hit = impact_day(ev)
        if mins > ahead_days * 1440 or (mins < -2 * 1440 and hit < now.date()):
            continue                                                       # kept until the session it hits is over
        st = "upcoming" if mins > 0 and t.date() != now.date() else "today" if mins > 0 else "just out" if mins >= -90 else "out"
        row = {k: ev.get(k) for k in ("id", "title", "country", "kind", "at", "expected", "sectors", "scenarios", "playbook", "sources", "consensus", "unit", "hits", "in_session")}
        row.update(status=st, when_text=t.strftime("%a %d %b, %H:%M IST"), countdown=_countdown(mins) if mins > 0 else None, hits_day=hit.isoformat(),
                   measured=measured_text(ev.get("measured"), study))
        if mins <= 0:
            row["headlines"] = headlines(ev, news or [], t - timedelta(minutes=20))
            n_, b_ = india.get("nifty") or {}, india.get("banknifty") or {}
            if ev.get("in_session") and t.date() == now.date():
                sp = snaps.get(ev["id"])
                if not sp and n_.get("last") and mins >= -10:
                    sp = snaps[ev["id"]] = {"nifty": n_["last"], "banknifty": b_.get("last"), "at": now.strftime("%H:%M")}
                if sp and n_.get("last"):
                    row["reaction"] = {"basis": f"since the release ({sp['at']})", "nifty_pct": round((n_["last"] / sp["nifty"] - 1) * 100, 2),
                                       "banknifty_pct": round((b_["last"] / sp["banknifty"] - 1) * 100, 2) if sp.get("banknifty") and b_.get("last") else None}
            elif hit == now.date() and _session_open(now) and n_.get("last") and n_.get("prev"):
                gap = (n_.get("open") / n_["prev"] - 1) * 100 if n_.get("open") else None
                row["reaction"] = {"basis": "today's session", "nifty_pct": round((n_["last"] / n_["prev"] - 1) * 100, 2), "gap_pct": round(gap, 2) if gap is not None else None,
                                   "banknifty_pct": round((b_["last"] / b_["prev"] - 1) * 100, 2) if b_.get("last") and b_.get("prev") else None}
            if ev.get("watch") and (india.get("qs") or {}) and t.date() == now.date():
                q = india["qs"]
                row["stocks"] = [{"symbol": s, "chg_pct": round(float(q[s][1]), 2)} for s in ev["watch"] if s in q]
        out.append(row)
    return sorted(out, key=lambda r: r["at"])


def alerts(rows: list[dict], cfg: dict, state: dict, now: datetime) -> list[tuple[str, str]]:
    """New phone alerts (title, body); each sent once."""
    sent = state.setdefault("sent", [])
    new = []
    by = {e["id"]: e for e in cfg.get("events") or []}

    def add(key: str, title: str, body: str) -> None:
        if key not in sent:
            sent.append(key)
            new.append((title, body))
    for r in rows:
        ev = by.get(r["id"]) or {}
        t = when(ev)
        mins = (t - now).total_seconds() / 60
        if r["status"] == "upcoming" and (t.date() - now.date()).days == 1 and now.strftime("%H:%M") >= "18:00":
            word = "Tonight" if t.hour < 6 else "Tomorrow"
            add(f"{r['id']}:eve", f"{word} {t.strftime('%H:%M')} IST: {r['title']}", f"Expected: {r['expected']} Hits NIFTY: {r['hits']}.")
        if r["status"] == "today" and ev.get("in_session") and mins <= 30:
            add(f"{r['id']}:soon", f"In {max(1, int(mins))} min: {r['title']}", f"Expected: {r['expected']} {r.get('playbook') or ''}")
        ready = (ev.get("in_session") and mins <= -20) or (not ev.get("in_session") and r.get("hits_day") == now.date().isoformat() and now.strftime("%H:%M") >= "09:30")
        if ready and (r.get("hits_day") or "") >= now.date().isoformat():
            h = (r.get("headlines") or [{}])[0].get("headline")
            re_ = r.get("reaction") or {}
            body = (f"Headline: {h}. " if h else "No headline in the feed yet. ") + (f"NIFTY {re_['nifty_pct']:+.2f}% {re_['basis']}" + (f", Bank Nifty {re_['banknifty_pct']:+.2f}%" if re_.get("banknifty_pct") is not None else "") + "." if re_ else "")
            add(f"{r['id']}:out", f"Result: {r['title']}", body)
    state["sent"] = sent[-200:]
    return new


def entry_time(cfg: dict, now: datetime, default: str = "10:00") -> tuple[str, str | None]:
    """The F&O desk's entry time today, and why it moved (an in-session event with delay_entry_to today)."""
    for ev in cfg.get("events") or []:
        t = when(ev)
        if ev.get("delay_entry_to") and t.date() == now.date() and ev.get("in_session") and ev["delay_entry_to"] > default:
            return ev["delay_entry_to"], f"{ev['title']} at {t.strftime('%H:%M')}: the desk waits for the first reaction"
    return default, None


def adjust_call(call: dict | None, cfg: dict, now: datetime) -> dict | None:
    """The live NIFTY call on an event day: flagged before a same-session event, held neutral for 15 minutes after it."""
    if not call:
        return call
    for ev in cfg.get("events") or []:
        t = when(ev)
        if t.date() != now.date() or not ev.get("in_session"):
            continue
        mins = (t - now).total_seconds() / 60
        if 0 < mins <= 330:
            call = {**call, "event": f"{ev['title']} at {t.strftime('%H:%M')}: the market can turn sharply on it."}
        elif -15 <= mins <= 0:
            call = {**call, "direction": "SIDEWAYS", "headline": "Waiting for the market's answer to the event", "confidence": None,
                    "basis": f"{ev['title']} just came out; the call returns after 15 minutes of reaction", "event": ev["title"]}
    return call

"""The COO on your phone (ntfy), so you need not watch Desk TV: his decisions, hires, bonuses, reviews and replies to you as they are
posted on the Company floor, and his warnings about a team (each warning once a day). His requests for your decision come with Approve
and Reject buttons: a tap opens GitHub with the answer written, you tap Submit, and he acts within about 20 seconds in market hours.
This only builds the messages; the engine sends them. Nothing here places an order."""
from __future__ import annotations

import hashlib
import re
import urllib.parse
from datetime import datetime

DESK_TV = "https://balakodavati123-ops.github.io/Website-Rules/#co"
KINDS = {  # message kind on the floor: (phone title, ntfy priority 1-5, ntfy tag)
    "decision": ("COO decision", 4, "briefcase"),
    "hire": ("COO hired an Associate", 3, "handshake"),
    "award": ("COO end of day", 3, "trophy"),
    "review": ("COO review of the day", 3, "memo"),
    "info": ("COO note", 2, "speech_balloon"),          # quiet: it shows in the list without a sound
}
KEEP = 150                                              # how many sent messages to remember (the floor keeps 60)


def _sig(m: dict) -> str:
    return hashlib.sha1(f"{m.get('t')}|{m.get('from')}|{m.get('text')}".encode()).hexdigest()[:12]


def messages(st: dict, now: datetime) -> list[tuple]:
    """The COO's messages posted since the last call, oldest first, as (title, body, priority, tags). Requests are left out (request()
    sends them with buttons). The first call only remembers what is already on the floor, so switching this on never floods the phone."""
    said = st.setdefault("said", {})
    msgs = st.get("messages") or []                     # newest first
    if "phone_msgs" not in said:
        said["phone_msgs"] = [_sig(m) for m in msgs][:KEEP]
        return []
    seen, day, out = set(said["phone_msgs"]), now.strftime("%d %b"), []
    for i in range(len(msgs) - 1, -1, -1):
        m = msgs[i]
        s = _sig(m)
        if s in seen:
            continue
        seen.add(s)
        said["phone_msgs"] = ([s] + said["phone_msgs"])[:KEEP]
        if not str(m.get("t", "")).startswith(day) or "(COO)" not in str(m.get("from", "")) or m.get("kind") not in KINDS:
            continue
        title, prio, tag = KINDS[m["kind"]]
        body = str(m.get("text", ""))
        asked = msgs[i + 1] if i + 1 < len(msgs) and msgs[i + 1].get("kind") == "ceo" and msgs[i + 1].get("t") == m.get("t") else None
        if m["kind"] == "info" and asked:                 # his answer to something you wrote: say what it answers
            title = "COO reply"
            body += "\nYou wrote: " + str(asked.get("text", "")).split(" — ")[0].split("\n")[0][:160]
        out.append((title, body, prio, tag))
    return out


def _key(text: str) -> str:
    """A warning's identity without its numbers, so 'down Rs 600' and 'down Rs 700' count as the same warning."""
    return re.sub(r"[-+−]?(?:₹|Rs\.? ?)?\d[\d,.]*%?", "#", text)[:70]


def warnings(st: dict, now: datetime, notes: list | None) -> list[tuple]:
    """The COO's warnings (level 'warn') not yet sent today, as one message. Only on weekdays from 08:30 to 15:45: a warning found at
    night waits for the morning (it is still on Desk TV), so the phone does not ring at midnight."""
    if now.weekday() >= 5 or not ("08:30" <= now.strftime("%H:%M") <= "15:45"):
        return []
    said = st.setdefault("said", {})
    day = now.strftime("%Y-%m-%d")
    pn = said.get("phone_notes") or {}
    if pn.get("day") != day:
        pn = {"day": day, "keys": []}
    new = []
    for n in notes or []:
        k = _key(str(n.get("text", "")))
        if n.get("level") != "warn" or k in pn["keys"]:
            continue
        pn["keys"].append(k)
        new.append(str(n.get("text", "")))
    said["phone_notes"] = pn
    if not new:
        return []
    if len(new) == 1:
        return [("COO warning", new[0], 3, "warning")]
    return [(f"COO warnings ({len(new)})", "\n".join("- " + t for t in new), 3, "warning")]


def request(r: dict, repo: str | None) -> tuple:
    """A request for your decision as (title, body, priority, tags, buttons)."""
    links = []
    if repo:
        def mk(verb: str) -> str:
            return (f"https://github.com/{repo}/issues/new?title=" + urllib.parse.quote(f"CEO {verb} {r['id']}")
                    + "&body=" + urllib.parse.quote(f"{'Approved' if verb == 'APPROVE' else 'Rejected'} from the phone alert. Tap Submit."))
        links = [("Approve", mk("APPROVE")), ("Reject", mk("REJECT"))]
    links.append(("Desk TV", DESK_TV))
    how = ("Tap Approve or Reject: GitHub opens with your answer written; tap Submit and the COO acts within about 20 seconds in market hours."
           if repo else "Approve or reject on the Company floor (Desk TV).")
    return ("COO needs your decision", f"{r['text']} (request {r['id']})\n{how}", 4, "briefcase", links)

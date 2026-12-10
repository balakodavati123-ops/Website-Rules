import sys
import urllib.parse
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import company as CO       # noqa: E402
import coo_phone as CP     # noqa: E402
import desks as D          # noqa: E402

IST = D.IST
NOW = datetime(2026, 12, 10, 10, 50, tzinfo=IST)
COO = "Raghav (COO)"


def tr(i, pnl=-60.0):
    return {"id": f"T{i}", "desk": "EQUITY", "strategy": "scalp_vwap_pullback", "label": f"X{i} long", "symbol": f"X{i}", "side": "LONG", "entry": 100.0, "stop": 99.7,
            "target_px": 100.45, "qty": 100, "status": "LOSS", "pnl_rs": pnl, "why": "stop", "day": "2026-12-10", "opened": "10:00:00", "closed": "10:10:00"}


def team_reqs(st, status=None):
    return [r for r in st["requests"] if r.get("kind") == "team" and r["team"] == "scalp" and (status is None or r["status"] == status)]


def test_a_rejected_team_pause_is_asked_again_only_after_20_more_trades():
    st = CO.new_state()
    CO.build(st, NOW, [tr(i) for i in range(25)], [], {})
    first = team_reqs(st, "pending")
    assert len(first) == 1 and first[0]["n"] == 25
    CO.apply(st, {"kind": "reject", "arg": first[0]["id"]}, NOW)
    CO.build(st, NOW, [tr(i) for i in range(25)], [], {})
    assert not team_reqs(st, "pending")                                          # no instant second ask (the old loop)
    CO.build(st, NOW, [tr(i) for i in range(44)], [], {})
    assert not team_reqs(st, "pending")
    CO.build(st, NOW, [tr(i) for i in range(45)], [], {})
    again = team_reqs(st, "pending")
    assert len(again) == 1 and again[0]["n"] == 45                               # still losing after 20 more: he may ask again


def test_a_pending_repeat_of_a_rejected_request_is_withdrawn():
    st = CO.new_state()                                                          # what the floor held on 10 Dec: asked again a minute after the no
    st["requests"] = [{"id": "R6", "team": "scalp", "strategy": None, "kind": "team", "status": "rejected", "text": "Scalping desk keeps losing: 60 closed trades, net −₹3,650"},
                      {"id": "R7", "team": "scalp", "strategy": None, "kind": "team", "status": "pending", "text": "Scalping desk keeps losing: 60 closed trades, net −₹3,650"}]
    CO.build(st, NOW, [tr(i) for i in range(60)], [], {})
    assert st["requests"][1]["status"] == "withdrawn" and not team_reqs(st, "pending")
    assert "after 80" in st["messages"][0]["text"] and st["messages"][0]["kind"] == "info"


def test_coo_messages_reach_the_phone_once_and_old_news_never():
    st = CO.new_state()
    CO.say(st, NOW - timedelta(minutes=5), COO, "Old news from before the switch.", "decision")
    assert CP.messages(st, NOW) == []                                            # the first call only remembers what is on the floor
    CO.say(st, NOW, COO, "Done. scalp is paused: no new trades.", "decision")
    CO.say(st, NOW, COO, "Keeps losing. May I pause it? (request R9)", "request")    # requests go with buttons, not here
    CO.say(st, NOW, COO, "Hired Kiran as an Associate on the intraday desk.", "hire")
    out = CP.messages(st, NOW)
    assert [(o[0], o[2]) for o in out] == [("COO decision", 4), ("COO hired an Associate", 3)]
    assert "scalp is paused" in out[0][1] and CP.messages(st, NOW) == []        # each message once
    CO.apply(st, {"kind": "note", "arg": "Keep the scalpers small today", "text": "Keep the scalpers small today — from the dashboard"}, NOW)
    rep = CP.messages(st, NOW)
    assert len(rep) == 1 and rep[0][0] == "COO reply" and rep[0][2] == 2 and "You wrote: Keep the scalpers small today" in rep[0][1]
    st["messages"].insert(0, {"t": "09 Dec 15:45", "from": COO, "text": "Yesterday's award", "kind": "award"})
    assert CP.messages(st, NOW) == []                                            # not today's: never sent late


def test_warnings_once_a_day_whatever_the_numbers():
    st = CO.new_state()
    w = lambda x: {"team": "scalp", "level": "warn", "text": f"Scalping desk is down −₹{x} today. Watching the next trades closely."}
    info = {"team": "fno", "level": "info", "text": "2 trades were skipped today because the broker's margin did not fit the account."}
    one = CP.warnings(st, NOW, [w(600), info])
    assert len(one) == 1 and one[0][0] == "COO warning" and "600" in one[0][1] and one[0][2] == 3
    assert CP.warnings(st, NOW, [w("1,200"), info]) == []                        # the same warning with a new number: not again today
    two = CP.warnings(st, NOW, [w(900), {"team": "intel", "level": "warn", "text": "The Nifty forecast was right on direction only 40% of 15 days."},
                                {"team": None, "level": "warn", "text": "Data problem at the fno desk: error: timeout."}])
    assert two[0][0] == "COO warnings (2)" and two[0][1].count("\n- ") == 1
    assert len(CP.warnings(st, NOW + timedelta(days=1), [w(600)])) == 1         # a new day: sent again


def test_a_request_comes_with_approve_and_reject_buttons():
    title, body, prio, tag, links = CP.request({"id": "R261210-scalp-7", "text": "Scalping desk keeps losing. May I pause the team?"}, "owner/repo")
    assert title == "COO needs your decision" and prio == 4 and "R261210-scalp-7" in body
    assert [l[0] for l in links] == ["Approve", "Reject", "Desk TV"]
    ap, rj = urllib.parse.unquote(links[0][1]), urllib.parse.unquote(links[1][1])
    assert ap.startswith("https://github.com/owner/repo/issues/new?title=CEO APPROVE R261210-scalp-7&body=Approved")
    assert "title=CEO REJECT R261210-scalp-7&body=Rejected" in rj
    assert [l[0] for l in CP.request({"id": "R1", "text": "x"}, None)[4]] == ["Desk TV"]

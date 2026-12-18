"""The swarm (backend/swarm.py): one agent per order book, a weighted vote on NIFTY, and every vote scored 15 minutes later. Made-up
quotes, no network."""
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import swarm as SW          # noqa: E402

IST = ZoneInfo("Asia/Kolkata")
T0 = datetime(2026, 11, 3, 10, 0, tzinfo=IST)


def rows(px=100.0, buy=600, sell=400):
    return [{"symbol": s, "price": px, "buy_qty": buy, "sell_qty": sell} for s, *_ in SW.N50.TABLE]


def chain():
    return [{"k": 25000 + 50 * i, "ce": {"key": f"C{i}"}, "pe": {"key": f"P{i}"}} for i in range(-2, 3)]


def oq(ce_px=100.0, pe_px=100.0, ce_book=(500, 500), pe_book=(500, 500)):
    d = lambda b, a: {"buy": [{"quantity": b}], "sell": [{"quantity": a}]}
    out = {}
    for i in range(-2, 3):
        out[f"C{i}"] = {"last_price": ce_px, "depth": d(*ce_book)}
        out[f"P{i}"] = {"last_price": pe_px, "depth": d(*pe_book)}
    return out


def test_agents_one_per_book_and_puts_vote_against_nifty():
    fut = {"last_price": 25050.0, "total_buy_quantity": 300, "total_sell_quantity": 100}
    A = SW.agents_from(rows(), fut, chain(), oq(pe_book=(900, 100)), 25000.0)
    assert len(A) == 50 + 1 + 10
    pe = next(a for a in A if a["id"] == "25000 PE")
    assert SW.vote(pe, None) == -0.8                                 # put buyers stacked: a DOWN vote for NIFTY
    stock = next(a for a in A if a["id"] == "HDFCBANK")
    assert SW.vote(stock, None) == 0.2 and SW.vote({**stock, "px": 100.3}, 100.0) == round((0.2 + 0.9640275800758169) / 2, 3)
    atm, far = next(a for a in A if a["id"] == "25000 CE"), next(a for a in A if a["id"] == "25100 CE")
    assert atm["w"] > far["w"]


def test_the_swarm_calls_a_side_logs_a_minute_and_is_scored_fifteen_minutes_later():
    st, rec = {}, {}
    for m in range(0, 17):                                           # buyers everywhere, NIFTY rises 2 points a minute
        now = T0 + timedelta(minutes=m)
        A = SW.agents_from(rows(buy=900, sell=100), None, chain(), oq(ce_book=(900, 100), pe_book=(100, 900)), 25000.0)
        st, rec = SW.step(st, rec, now, A, 25000.0 + 2 * m)
    assert st["side"] == "UP" and st["consensus"] == 0.4 and st["n_agents"] == 60          # books 0.8, prices flat for 5 minutes: 0
    assert len(st["log"]) == 17 and st["log"][0]["scored"] and st["log"][0]["move"] == 30.0
    assert rec["swarm"][:2] == [2, 2] and rec["groups"]["stocks"][:2] == [2, 2] and rec["agents"]["HDFCBANK"][:2] == [2, 2]
    assert "a" not in st["log"][0] and "a" in st["log"][-1]          # agents' votes are dropped once scored
    st, rec = SW.step(st, rec, T0 + timedelta(minutes=16, seconds=20), A, 25032.0)
    assert len(st["log"]) == 17 and rec["swarm"][0] == 2              # one row a minute


def test_flat_moves_count_neither_way_and_a_new_day_starts_a_new_log():
    st, rec = {}, {}
    A = SW.agents_from(rows(buy=900, sell=100), None, [], {}, 25000.0)
    for m in range(0, 17):
        st, rec = SW.step(st, rec, T0 + timedelta(minutes=m), A, 25000.0 + (0.5 if m % 2 else 0))
    assert rec["swarm"][0] == 0 and st["log"][0]["scored"]
    st, rec = SW.step(st, rec, T0 + timedelta(days=1), A, 25100.0)
    assert st["day"] == "2026-11-04" and len(st["log"]) == 1 and rec["since"] == "2026-11-03"


def test_group_weights_stay_fixed_until_every_group_has_a_record():
    rec = {"groups": {"stocks": [400, 240, 0], "future": [400, 180, 0], "calls": [100, 60, 0], "puts": [400, 220, 0]}}
    assert SW.weights(rec)[0] == SW.GROUP_W
    rec["groups"]["calls"] = [400, 200, 0]
    w, note = SW.weights(rec)
    assert w["future"] == 0.0 and w["stocks"] > w["puts"] > w["calls"] and note.startswith("from")


def test_the_card_ranks_agents_only_after_enough_calls():
    rec = {"since": "2026-11-03", "swarm": [10, 6, 12.0], "agents": {"A": [120, 70, 0], "B": [150, 60, 0], "C": [20, 19, 0]},
           "days": {"2026-11-03": [10, 6, 12.0]}}
    c = SW.card(rec)
    assert c["swarm"]["hit_pct"] == 60.0 and [x["id"] for x in c["best"]] == ["A", "B"] and c["worst"][0]["id"] == "B"

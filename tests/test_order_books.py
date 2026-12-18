"""The heavyweights' order books (backend/order_books.py): the buyers/sellers read, the order-book numbers, and the paper-only expiry
watch, on hand-made quotes and a hand-made option chain (no network)."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import order_books as OB          # noqa: E402

IST = OB.datetime.now().astimezone().tzinfo


def bars(up: bool, n: int = 60):
    """Minutes that close at their high (buyers) or at their low (sellers)."""
    return [[f"{11 + i // 60:02d}:{i % 60:02d}", 100, 101, 99, 101 if up else 99, 1000] for i in range(n)]


def market(up: bool = True, book=(3000, 1000, 500, 200)):
    s = 1 if up else -1
    qs = {sym: [100 + s, 1.0 * s, 102, 98, 10000] for sym in OB.SYMS}
    books = {sym: [100 - s * 0.5, *book] for sym in OB.SYMS}
    return qs, books, {sym: bars(up) for sym in OB.SYMS}


def chain(day="2026-12-15", atm=26000.0):
    rows = []
    for i in range(-10, 11):
        k = atm + 50 * i
        ce = max(0.4, 60 - 0.5 * (k - atm)) if k >= atm else 60 + (atm - k)
        pe = max(0.4, 60 - 0.5 * (atm - k)) if k <= atm else 60 + (k - atm)
        rows.append({"k": k, "ce": {"key": f"CE{int(k)}", "bid": ce - 0.1, "ask": ce}, "pe": {"key": f"PE{int(k)}", "bid": pe - 0.1, "ask": pe}})
    return {"day": day, "expiry": day, "atm": atm, "lot": 65, "rows": rows}


def test_the_ten_heaviest_by_weight():
    assert len(OB.HEAVY) == 10 and OB.HEAVY[0][0] == "HDFCBANK"
    assert [w for _, w in OB.HEAVY] == sorted((w for _, w in OB.HEAVY), reverse=True)


def test_pressure_reads_where_minutes_close_in_their_range():
    assert OB.pressure(bars(True)) == 1.0 and OB.pressure(bars(False)) == -1.0
    assert OB.pressure([]) is None
    assert OB.pressure(bars(True), upto="11:30") == 1.0 and len([b for b in bars(True) if b[0] < "11:30"]) == 30


def test_buyers_in_control_and_the_book_recorded():
    R = OB.read(*market(True), nifty15_pct=0.1)
    assert R["side"] == 1 and R["verdict"] == "BUYERS IN CONTROL" and R["strong"]
    assert R["up_w"] == 1.0 and R["vwap_w"] == 1.0 and R["press"] == 1.0
    assert R["book"] == 0.5 and round(R["top5"], 3) == round((500 - 200) / 700, 3) and R["book_says"] == "more waiting to buy"
    assert "100% of the ten heaviest" in R["why"]


def test_sellers_mirror_and_nifty_falling_blocks_buyers():
    R = OB.read(*market(False), nifty15_pct=-0.1)
    assert R["side"] == -1 and R["verdict"] == "SELLERS IN CONTROL"
    R = OB.read(*market(True), nifty15_pct=-0.2)
    assert R["side"] == 0 and R["verdict"] == "MIXED" and any("NIFTY -0.20%" in m for m in R["missing"])


def test_the_book_alone_never_makes_a_side():
    qs, books, bs = market(True, book=(1000, 9000, 100, 900))         # a heavy sell book, but trades say buyers: the rule follows the trades
    R = OB.read(qs, books, bs, 0.0)
    assert R["side"] == 1 and R["book"] < 0 and R["book_says"] == "more waiting to sell"
    qs = {s: [100.0, 0.0, 101, 99, 1000] for s in OB.SYMS}            # flat prices, a heavy buy book: no side
    R = OB.read(qs, {s: [100.0, 9000, 1000, 900, 100] for s in OB.SYMS}, {}, 0.0)
    assert R["side"] == 0 and R["book"] > 0


def test_too_few_stocks_is_no_data():
    qs, books, bs = market(True)
    R = OB.read({k: v for k, v in list(qs.items())[:7]}, books, bs, 0.0)
    assert R["verdict"] == "NO DATA" and R["side"] == 0


def test_strong_needs_seventy_percent_and_pressure():
    qs, books, bs = market(True)
    light = sorted(OB.SYMS, key=lambda s: dict(OB.HEAVY)[s])[:4]     # the four lightest fall: about 15% of the weight
    for s in light:
        qs[s] = [99.0, -1.0, 102, 98, 10000]
    R = OB.read(qs, books, bs, 0.0)
    assert R["side"] == 1 and R["strong"] and R["up_w"] < 1
    heavy = [s for s, _ in OB.HEAVY[:2]]                                # HDFCBANK and ICICIBANK fall: about 30% of the weight
    qs, books, bs = market(True)
    for s in heavy:
        qs[s] = [99.0, -1.0, 102, 98, 10000]
    R = OB.read(qs, books, bs, 0.0)
    assert R["side"] == 1 and not R["strong"] and 0.6 <= R["up_w"] < 0.7


def test_picks_from_the_live_chain():
    c = chain()
    o = OB.pick(c, 1)
    assert o["kind"] == "CE" and o["ask"] <= 10 and o["strike"] - 26000 >= 50
    assert all(not (r["k"] > 26000 and 0.3 <= r["ce"]["ask"] <= 10 and r["k"] < o["strike"]) for r in c["rows"])
    p = OB.pick(c, -1)
    assert p["kind"] == "PE" and p["strike"] < 26000 and p["ask"] <= 10
    a = OB.pick_atm(c, 1)
    assert a == {"strike": 26000.0, "kind": "CE", "key": "CE26000", "ask": 60.0}
    assert OB.pick({"rows": []}, 1) is None and OB.pick_atm({"atm": 26000, "rows": []}, -1) is None


def run_day(R_at, bid_at, day="2026-12-15", W=None, c=None):
    """Steps the watch every minute 11:55..15:20; R_at(hm) -> read; bid_at(key, hm) -> bid."""
    W = {} if W is None else W
    c = c or chain(day)
    t = datetime.fromisoformat(f"{day}T11:55:00")
    while t.strftime("%H:%M") <= "15:20":
        hm = t.strftime("%H:%M")
        OB.watch_step(W, t, R_at(hm), c, lambda k: (bid_at(k, hm), None), 65, 26000.0)
        t += timedelta(minutes=1)
    return W


BUY = {"side": 1, "strong": False, "why": "buyers", "verdict": "BUYERS IN CONTROL"}
STRONG = {**BUY, "strong": True}
NONE = {"side": 0, "strong": False, "why": "no side", "verdict": "MIXED"}


def test_the_watch_notes_both_plays_on_the_five_minute_marks():
    R_at = lambda hm: BUY if "12:07" <= hm < "12:40" else STRONG if "12:40" <= hm < "12:50" else NONE
    W = run_day(R_at, lambda k, hm: None)
    first, strong = W["tickets"]["first"], W["tickets"]["strong_1230"]
    assert first["at"] == "12:10" and not first["strong"]                  # 12:07 fires, but the study checks on 5-minute marks
    assert strong["at"] == "12:40" and strong["strong"]
    assert set(first["legs"]) == {"cheap", "atm"} and first["legs"]["cheap"]["paid"] <= 10 and first["legs"]["atm"]["strike"] == 26000


def test_no_strong_signal_in_its_window_notes_nothing():
    R_at = lambda hm: STRONG if "13:05" <= hm < "13:20" else NONE           # strong, but after 13:00
    W = run_day(R_at, lambda k, hm: None)
    assert "strong_1230" not in W["tickets"] and W["tickets"]["first"]["at"] == "13:05"
    assert "no strong signal" in W["status"]


def test_the_watch_follows_the_bid_and_closes_at_1515_after_charges():
    c = chain()
    cheap = OB.pick(c, 1)

    def bid(k, hm):
        if k == cheap["key"]:
            return cheap["ask"] * (12 if "13:30" <= hm < "13:40" else 0.5 if hm >= "15:00" else 1)
        return 60.0
    W = run_day(lambda hm: STRONG if hm == "12:30" else NONE, bid, c=c)
    leg = W["tickets"]["first"]["legs"]["cheap"]
    assert leg["best_x"] == 12 and leg["hits"]["2"] == "13:30" and leg["hits"]["10"] == "13:30" and "15" not in leg["hits"]
    cl = leg["closed"]
    assert cl["at"] == "15:15" and cl["x"] == 0.5
    paid = leg["paid"] * 65
    assert cl["held_rs"] < round(-paid / 2) and cl["held_rs"] > round(-paid / 2) - 70         # half lost, plus charges
    assert cl["sold_2x_rs"] < round(paid) and cl["sold_2x_rs"] > round(paid) - 70             # doubled, less charges
    S = OB.summary(W)
    assert S["first cheap"]["tickets"] == 1 and S["first cheap"]["reached_10x"] == 1 and S["first cheap"]["sold_2x_else_1515_rs"] == cl["sold_2x_rs"]
    assert S["strong_1230 atm"]["tickets"] == 1


def test_not_an_expiry_day_and_the_record_rolls_over():
    W = run_day(lambda hm: STRONG if hm == "12:30" else NONE, lambda k, hm: 1.0)
    assert len(W["tickets"]) == 2
    c = chain()
    c["expiry"] = "2026-12-22"
    OB.watch_step(W, datetime.fromisoformat("2026-12-16T12:30:00"), STRONG, c, lambda k: (1.0, None), 65, 26000.0)
    assert W["tickets"] == {} and len(W["record"]) == 2 and not W["expiry_today"] and "not an expiry day" in W["status"]
    assert OB.summary(W)["first cheap"]["tickets"] == 1


def test_log_row_is_compact():
    R = OB.read(*market(True), nifty15_pct=0.1)
    row = OB.log_row("12:31", R, 26010.5)
    assert row["t"] == "12:31" and row["side"] == 1 and row["strong"] and len(row["s"]) == 10
    assert row["s"]["HDFCBANK"] == [1.0, 0.5, round((500 - 200) / 700, 3), 1.0, 1]


def test_all_fifty_books_are_weighted_by_index_weight_and_need_forty_stocks():
    rows = [{"symbol": s, "price": 100.0, "chg_pct": 1.0, "vwap": 99.0, "buy_qty": 600, "sell_qty": 400, "bid5": 30, "ask5": 70}
            for s, *_ in OB.N50.TABLE]
    rows[0].update(buy_qty=100, sell_qty=900)                      # the heaviest stock: sellers ahead 80%
    r = OB.read50(rows, 26000)
    w0 = OB.N50.TABLE[0][3]
    tot = sum(t[3] for t in OB.N50.TABLE)
    assert r["n"] == 50 and r["top5"] == -0.4 and r["up_w"] == 1.0 and r["vwap_w"] == 1.0
    assert abs(r["book"] - round((0.2 * (tot - w0) - 0.8 * w0) / tot, 3)) < 1e-9
    assert r["buy_w"] == round((tot - w0) / tot, 3)
    assert r["stocks"][0]["sym"] == "HDFCBANK" and r["stocks"][0]["pts"] == round(w0 / 100 * 1.0 / 100 * 26000, 1)
    assert OB.read50(rows[:39], 26000) == {"n": 39}

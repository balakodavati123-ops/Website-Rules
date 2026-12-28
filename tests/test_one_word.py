"""One word per option you hold: the day exit, the exit plan, the position coach and the plan card never disagree, whatever is bought or sold
next to it. On 28 Dec 2026 a call had hit its stop (SELL), a put was bought a minute later, and the coach went back to HOLD while the card said SELL."""
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import day_exit as DX  # noqa: E402
import leg_coach as LC  # noqa: E402
import trade_call as TC  # noqa: E402

IST, EXP, RULE = timezone(timedelta(hours=5, minutes=30)), "2026-12-29", {"win": 0.3, "trail": 0.1, "loser": "hold", "stop": None}
key = lambda k, s: f"NIFTY|{EXP}|{s}|{k}"                                 # noqa: E731


class Desk:
    """The engine's order of work on one account: prices, the day exit, the coach (with the card's last word), the card."""

    def __init__(self):
        self.pos, self.orders, self.dx, self.book, self.card, self.phone = {}, [], {}, {}, {}, []

    def order(self, hm, side, kind, strike, px, qty=65):
        k, sid = key(kind, strike), f"{kind}{strike}"
        p = self.pos.setdefault(k, {"symbol": "NIFTY", "kind": kind, "strike": strike, "expiry": EXP, "qty": 0, "avg": 0.0, "realized": 0.0, "security_id": sid})
        if side == "BUY":
            p["avg"] = (p["avg"] * p["qty"] + px * qty) / (p["qty"] + qty)
            p["qty"] += qty
        else:
            p["realized"] += (px - p["avg"]) * qty
            p["qty"] -= qty
        self.orders.append({"security_id": sid, "side": side, "time": hm + ":00", "filled": qty, "status": "SUCCESS", "name": "NIFTY"})

    def tick(self, hm, spot, px, rule="NONE"):
        now = datetime(2026, 12, 28, int(hm[:2]), int(hm[3:]), 30, tzinfo=IST)
        rows = [{**p, "ltp": px(p["kind"], p["strike"])} for p in self.pos.values()]
        br = {"ok": True, "orders_ok": True, "positions": rows, "open": [r for r in rows if r["qty"] > 0], "orders": self.orders, "buying_power": 20000.0}
        op, _ = LC.legs_from(br)
        self.dx, msgs = DX.step(self.dx, now, [{**{x: l[x] for x in ("key", "name", "kind", "qty", "avg", "today", "bought")}, "px": l["ltp"]} for l in op], spot, 70.0,
                                set(LC.both_open(self.book, "2026-12-28")))
        adv = {p["key"]: p["advice"] for p in DX.overlay({}, self.dx, "2026-12-28")["positions"]}
        wrong = {f"NIFTY|{s['expiry']}|{int(s['strike'])}|{s['kind']}": s["why"] for s in self.card.get("steps") or [] if s["do"] == "SELL" and not s.get("on_stop") and not s.get("on_coach") and s.get("expiry")}
        self.book, p = LC.step(now, br, {l["key"]: (l["ltp"], l["ltp"], l["ltp"]) for l in op}, self.book, RULE, {"lines": [], "tilt": 0}, None, adv, wrong)
        self.phone += [m[0] for m in msgs + p]
        cs = {"direction": rule, "strength": "edge" if rule != "NONE" else "none", "p_up": 0.6 if rule == "UP" else 0.4 if rule == "DOWN" else 0.5, "right_in_100": 60, "why": "", "proven": 0}
        self.card = TC.plan(cs, {"expiry": EXP, "day": "2026-12-28", "lot": 65, "rows": []}, br, DX.overlay({}, self.dx, "2026-12-28"), now, "live", spot=spot, day_open=25000.0,
                            straddle=LC.both_open(self.book, "2026-12-28"))

    def words(self):
        coach = {l["key"]: l["action"] for l in self.book["legs"]}
        return coach, {key(s["kind"], int(s["strike"])): s["do"] for s in self.card["steps"] if s.get("expiry") and s["do"] != "BUY"}


def test_a_put_bought_after_the_calls_stop_does_not_turn_its_sell_into_a_hold():
    d, px = Desk(), {"CE": 100.0, "PE": 40.0}
    see = lambda k, s: px[k]                                              # noqa: E731
    d.order("11:15", "BUY", "CE", 25350, 100.0)
    d.tick("11:16", 25350, see)
    assert d.words() == ({key("CE", 25350): "HOLD"},) * 2
    px["CE"] = 68.0
    d.tick("12:01", 25310, see)
    d.tick("12:02", 25310, see)
    assert d.words() == ({key("CE", 25350): "SELL"},) * 2 and any(m.startswith("SELL 25350 CE") for m in d.phone)
    d.phone.clear()
    d.order("12:03", "BUY", "PE", 25250, 40.0)
    for hm, c, p in (("12:03", 68.0, 40.0), ("12:10", 60.0, 58.0), ("12:14", 66.0, 45.0), ("12:41", 75.0, 40.0)):
        px.update(CE=c, PE=p)
        d.tick(hm, 25300, see)
        d.tick(hm, 25300, see)
        coach, card = d.words()
        assert coach == card and coach[key("CE", 25350)] == "SELL", (hm, coach, card)
    assert not d.book["pairs"] and not any("HOLD 25350" in m or "HOLD NIFTY 25350" in m for m in d.phone)


def test_the_desks_never_disagree_on_600_random_days():
    sells = 0
    for seed in range(600):
        r, d, spot, told = random.Random(seed), Desk(), 25000.0, {}
        rule = "NONE"
        for m in range(30, 350, 5):
            hm, spot = f"{(555 + m) // 60:02d}:{(555 + m) % 60:02d}", spot + r.gauss(0, 14)
            see = lambda k, s, x=spot, t=m: round(max(1.0, 45 * (1 - t / 500) + max(0.0, (x - s) if k == "CE" else (s - x)) * 0.8 - abs(x - s) * 0.1), 2)       # noqa: E731
            if r.random() < 0.05:
                rule = r.choice(["UP", "DOWN", "NONE"])
            held = [p for p in d.pos.values() if p["qty"] > 0]
            if r.random() < 0.12:
                k, s = r.choice(["CE", "PE"]), 25000 + 50 * r.randint(-2, 2)
                d.order(hm, "BUY", k, s, see(k, s), r.choice([65, 130]))
                told.pop(key(k, s), None)
            elif held and r.random() < 0.10:
                p = r.choice(held)
                d.order(hm, "SELL", p["kind"], p["strike"], see(p["kind"], p["strike"]), p["qty"])
                told.pop(key(p["kind"], p["strike"]), None)
            for _ in range(2):                                            # the coach reads the card's last word, 15 seconds later
                d.tick(hm, spot, see, rule)
            d.tick(hm, spot, see, rule)
            coach, card = d.words()
            assert coach == card, (seed, hm, coach, card)
            for k, p in d.dx["pos"].items():                              # a stop, once hit, stands until you are out
                if p["open"] and p["sell"]:
                    assert coach[k] == "SELL", (seed, hm, k)
                    told[k] = 1
            assert all(coach[k] == "SELL" for k in told if k in coach), (seed, hm, told)
        sells += len(told)
    assert sells > 100


def test_a_position_out_of_sight_for_a_pass_keeps_what_it_was_told():
    d = Desk()
    d.order("10:00", "BUY", "CE", 25000, 100.0)
    d.tick("10:01", 25000, lambda k, s: 100.0)
    d.tick("10:10", 24950, lambda k, s: 65.0)
    row = d.pos.pop(key("CE", 25000))
    d.tick("10:11", 24950, lambda k, s: 65.0)
    assert d.book["legs"] == []
    d.pos[key("CE", 25000)] = row
    d.tick("10:12", 24980, lambda k, s: 85.0)
    d.tick("10:13", 24980, lambda k, s: 85.0)
    assert d.words()[0] == {key("CE", 25000): "SELL"} and d.dx["pos"][key("CE", 25000)]["sell"]["hm"] == "10:10"

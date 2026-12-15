"""The fast call: a break of NIFTY's range with the heaviest stocks behind it gives one clear alert with the trade, then one SELL alert."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import fast_call as FC  # noqa: E402

HEAVY = [(f"S{i}", 10 - i) for i in range(10)]
P = {"live": {"look": 10, "mom": 0.1, "target": 0.4, "stop": 0.15, "hold_min": 40}, "expiry_day": {"look": 10, "mom": 0.1, "target": 0.4, "stop": 0.15, "hold_min": 40},
     "flow": {"agree": 0.7, "vol": 1.5, "press": 0.2}, "record": {"not expiry day": {"n": 21, "avg_rs": -116.7, "win_pct": 38.1}}}
CHAIN = {"expiry": "2026-12-22", "lot": 65, "rows": [{"k": 26000.0, "ce": {"key": "C26000", "ask": 101.0}, "pe": {"key": "P26000", "ask": 90.0}},
                                                     {"k": 26050.0, "ce": {"key": "C26050", "ask": 80.0}, "pe": {"key": "P26050", "ask": 115.0}}]}
D0 = datetime(2026, 12, 16, 10, 0, 0)


def run(seq, rule="NONE", falling=True, vol_burst=True, quote=None):
    """seq: NIFTY prices one per 5 seconds from 10:00. Heaviest stocks drift with NIFTY in the last 3 minutes when falling."""
    st, out = {}, []
    t0 = 1_000_000.0
    bars = {"NIFTY": [[f"09:{m:02d}", 26010, 26020, 26000, 26010, 0] for m in range(45, 60)]}
    for i, px in enumerate(seq):
        t = t0 + i * 5
        now = D0 + timedelta(seconds=i * 5)
        i_late = len(seq) - 40
        late = i >= i_late
        steady = 12000.0 * (45 + i / 12)                       # 12,000 shares a minute since 09:15
        stocks = {s: (100.0 - (0.5 * (i - i_late) / 40 if (late and falling) else 0), steady + (4000.0 * (i - i_late) if (late and vol_burst) else 0))
                  for s, _ in HEAVY}
        st, p = FC.tick(st, now, px, stocks, HEAVY, bars, CHAIN, rule, P, False, quote or (lambda k: (None, None, None)), t=t)
        if i == 0:
            st["open_t"] = t0 - 45 * 60
        out += p
    return st, out


def flat_then_drop(n_flat=150, drop=40):
    return [26010.0] * n_flat + [26010.0 - drop * k / 30 for k in range(1, 31)] + [26010.0 - drop] * 3


def test_a_break_with_the_heaviest_stocks_behind_it_fires_one_clear_call():
    st, pushes = run(flat_then_drop())
    assert len(pushes) == 1
    title, body, prio, _ = pushes[0]
    assert title.startswith("NIFTY DOWN ▼ BUY 26000 PE @ ₹90.00") and prio == 5
    assert "Target ₹126.00 · Stop ₹76.50 · Exit by" in body and "Tested on fresh days: -₹117 a call, 38% won (21 calls)" in body
    assert st["active"]["name"] == "26000 PE" and st["calls"][0]["side"] == "DOWN"


def test_no_call_when_the_heaviest_stocks_are_not_behind_it_or_against_your_rule():
    st, pushes = run(flat_then_drop(), falling=False)
    assert not pushes and st["seen"]["fired"] is False and "not behind it" in st["seen"]["why"]
    st, pushes = run(flat_then_drop(), vol_burst=False)
    assert not pushes
    st, pushes = run(flat_then_drop(), rule="CALL")
    assert not pushes and st["seen"]["why"] == "against your rule"


def test_a_small_wobble_is_not_a_call():
    st, pushes = run([26010.0] * 150 + [26005.0] * 30)
    assert not pushes


def test_the_open_call_says_sell_at_the_target():
    st, pushes = run(flat_then_drop())
    q = {"P26000": (127.0, 127.5, 127.0)}
    st, p = FC.tick(st, D0 + timedelta(minutes=20), 25960.0, {}, HEAVY, {}, CHAIN, "NONE", P, False, lambda k: q.get(k, (None, None, None)), t=st["calls"][0]["t"] + 300)
    assert p and p[0][0] == "SELL 26000 PE @ ₹127.00 · TARGET" and st["active"] is None and st["calls"][0]["status"] == "CLOSED"
    assert st["calls"][0]["rs"] == round((127 - 90) * 65 - 60, 2)
    pub = FC.public(st, P, False)
    assert pub["active"] is None and pub["today_rs"] == st["calls"][0]["rs"]


def test_stop_and_time_and_restore():
    st, _ = run(flat_then_drop())
    st2 = FC.restore(FC.public(st, P, False), "2026-12-16")
    assert st2["active"]["name"] == "26000 PE"
    st2, p = FC.tick(st2, D0 + timedelta(minutes=5), 26020.0, {}, HEAVY, {}, CHAIN, "NONE", P, False, lambda k: (70.0, 71.0, 70.0), t=2_000_000)
    assert p[0][0].endswith("· STOP")
    st, _ = run(flat_then_drop())
    late = D0.replace(hour=11, minute=0)
    st, p = FC.tick(st, late, 26000.0, {}, HEAVY, {}, CHAIN, "NONE", P, False, lambda k: (95.0, 96.0, 95.0), t=3_000_000)
    assert p[0][0].endswith("· TIME")


def test_load_params(tmp_path):
    assert FC.load_params(tmp_path / "none.json")["live"] == FC.DEFAULT
    f = tmp_path / "f.json"
    f.write_text('{"live": {"look": 15}, "expiry_day": {"look": 60, "mom": 0.05}, "record": {"expiry day": {"n": 13, "avg_rs": -366.4, "win_pct": 15.4}}}')
    p = FC.load_params(f)
    assert p["live"]["look"] == 15 and p["expiry_day"]["mom"] == 0.05 and p["flow"] == FC.FLOW
    assert FC.record_line(p["record"]["expiry day"]).startswith("Tested on fresh days: -₹366")

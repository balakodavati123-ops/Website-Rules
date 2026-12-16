"""Passing data faults (a 502, a 503, a read timeout) are retried and never ring the phone; a lasting one in market hours does.
The daily paper straddle buys on premium alone when the margin calculator does not answer, and says why when it does not buy."""
import io
import sys
import urllib.error
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import ceo_inbox as CI   # noqa: E402
import company as CO     # noqa: E402
import coo_phone as CP   # noqa: E402
import desks as D        # noqa: E402
import upstox as U       # noqa: E402

IST = D.IST


def test_a_passing_error_does_not_warn_a_lasting_one_does_in_market_hours_only():
    d, since = CO.Desks(), {}
    d["charts"] = "error: HTTP Error 502: Bad Gateway"
    assert CO.lasting_errors(d, since, d.at["charts"], True) == {}                      # just happened: wait
    d["charts"] = "3 live charts"                                                       # the next read worked
    assert CO.lasting_errors(d, since, d.at["charts"] + 400, True) == {} and since == {}
    d["indices"] = "error: The read operation timed out"
    t0 = d.at["indices"]
    CO.lasting_errors(d, since, t0, True)
    d["indices"] = "error: The read operation timed out"                                # still failing, written again
    d.at["indices"] = t0 + 310
    assert list(CO.lasting_errors(d, since, t0 + 310, True)) == ["indices"]
    assert CO.lasting_errors(d, since, t0 + 310, False) == {}                           # night or weekend: no trade waits on it
    assert CO.lasting_errors(d, since, t0 + 310 + 1000, True) == {}                     # nothing wrote it again for 15 minutes: old news


def test_no_coo_warning_at_midnight_it_waits_for_the_morning():
    st = CO.new_state()
    note = [{"team": "scalp", "level": "warn", "text": "Scalping desk: targets hit 5 times against 33.6 expected by pure chance: no edge so far."}]
    assert CP.warnings(st, datetime(2026, 12, 16, 0, 0, tzinfo=IST), note) == []
    assert CP.warnings(st, datetime(2026, 12, 19, 10, 0, tzinfo=IST), note) == []     # Saturday
    assert len(CP.warnings(st, datetime(2026, 12, 16, 8, 30, tzinfo=IST), note)) == 1


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_upstox_read_retries_a_502_and_a_timeout_once(monkeypatch):
    monkeypatch.setattr(U.time, "sleep", lambda s: None)
    calls = []

    def flaky(req, timeout=0):
        calls.append(timeout)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 502, "Bad Gateway", {}, None)
        return _Resp(b'{"ok": 1}')
    monkeypatch.setattr(U.urllib.request, "urlopen", flaky)
    assert U._get("https://api.upstox.com/v2/market-quote/quotes?x=1", "t") == b'{"ok": 1}' and calls == [20, 20]
    calls.clear()

    def slow(req, timeout=0):
        calls.append(timeout)
        if len(calls) == 1:
            raise TimeoutError("The read operation timed out")
        return _Resp(b"[]")
    monkeypatch.setattr(U.urllib.request, "urlopen", slow)
    assert U._get("https://api.upstox.com/v3/historical-candle/x", "t") == b"[]" and calls == [60, 60]

    def down(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 503, "Service Unavailable", {}, None)
    monkeypatch.setattr(U.urllib.request, "urlopen", down)
    try:
        U._get("https://api.upstox.com/v2/x", "t")
        raise AssertionError("a lasting fault must still be reported")
    except urllib.error.HTTPError as e:
        assert e.code == 503


def test_inbox_retries_a_read_but_never_repeats_a_write(monkeypatch):
    monkeypatch.setattr(CI.time, "sleep", lambda s: None)
    n = {"GET": 0, "POST": 0}

    def gh(req, timeout=0):
        n[req.get_method()] += 1
        if n[req.get_method()] == 1:
            raise urllib.error.HTTPError(req.full_url, 503, "Service Unavailable", {}, None)
        return _Resp(b"[]")
    monkeypatch.setattr(CI.urllib.request, "urlopen", gh)
    assert CI._call("GET", "https://api.github.com/x", "t") == [] and n["GET"] == 2
    try:
        CI._call("POST", "https://api.github.com/x", "t", {"body": "hi"})
        raise AssertionError("a write is not repeated")
    except urllib.error.HTTPError:
        assert n["POST"] == 1


def _chain(spot=25000, step=50):
    rows = []
    for k in range(int(spot - 1000), int(spot + 1000) + 1, step):
        tv = 120 * 2.718 ** (-abs(spot - k) / 150) + 1
        c, p = max(spot - k, 0) + tv, max(k - spot, 0) + tv
        mk = lambda v: {"market_data": {"ltp": v, "bid_price": round(v - 0.5, 2), "ask_price": round(v + 0.5, 2)}}
        rows.append({"strike_price": float(k), "call_options": {**mk(c), "instrument_key": f"NSE_FO|C{k}"}, "put_options": {**mk(p), "instrument_key": f"NSE_FO|P{k}"}})
    return rows


class _NoAnswer:
    """The broker's margin calculator, down."""
    log: dict = {}

    def final(self, legs):
        return None

    def skip(self, *a):
        pass


def _ctx(room):
    calm = {"go": True, "lean": 0, "reasons": ["calm morning"], "confidence": "Low"}
    return {"spot": 25130.0, "prev": 25000.0, "chains": {"2026-12-22": _chain(25130)}, "expiry": "2026-12-22", "lot": 65, "margin": _NoAnswer(), "room": [room],
            "straddle": {"ok": True, "mode": "ceo", "quant": True, "trail": False, "expiry": "2026-12-22", "entry": "10:00", "stop": 0.35, "target": 0.5, "conditions": calm}}


def test_straddle_buys_on_premium_when_the_margin_calculator_is_down():
    book = D.new_book()
    D.fno_step(book, datetime(2026, 12, 16, 10, 1, tzinfo=IST), _ctx(100000.0), set())
    t = book["trades"][0]
    assert t["strategy"] == "long_straddle" and t["margin_rs"] == round(t["unit_base"] * 65) and t["margin_src"].startswith("premium")


def test_straddle_says_why_it_did_not_buy():
    book = D.new_book()
    D.fno_step(book, datetime(2026, 12, 16, 10, 1, tzinfo=IST), _ctx(500.0), set())
    assert book["trades"] == [] and book["straddle_why"]["day"] == "2026-12-16" and "paper desk has ₹500 free" in book["straddle_why"]["why"]
    book2 = D.new_book()
    ctx = _ctx(100000.0)
    ctx["straddle"] = {"ok": False, "why": "no trained playbook yet"}
    D.fno_step(book2, datetime(2026, 12, 16, 10, 5, tzinfo=IST), ctx, set())
    assert book2["straddle_why"]["why"] == "no trained playbook yet"

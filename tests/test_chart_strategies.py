"""The chart strategies (quant/run_chart_strategies.py) and the Charts page (docs/charts.js) must draw the same thing: the page's indicators
and signals are checked against the research code's on the same random candles, through node. Plus the arithmetic the page's breakeven
panel rests on, and the research file the page shows beside each strategy."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
import run_chart_strategies as CS    # noqa: E402

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")


def _days(n_days=3, seed=7):
    """n_days of 375 one-minute candles from a random walk (two-decimal prices, like NIFTY)."""
    rng = np.random.default_rng(seed)
    days, px = [], 25800.0
    for _ in range(n_days):
        rows = []
        for _ in range(375):
            o = px
            c = round(o + rng.normal(0, 6), 2)
            h, l = round(max(o, c) + abs(rng.normal(0, 3)), 2), round(min(o, c) - abs(rng.normal(0, 3)), 2)
            rows.append([o, h, l, c])
            px = c
        days.append(("d", np.array(rows)))
    return days


JS = r"""
const CHX = require(process.argv[1]), inp = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
for (const [bar, B] of Object.entries(inp)) {
  const bars = B.o.map((o, i) => ({ t: i * 60, o, h: B.h[i], l: B.l[i], c: B.c[i], v: 0, m: B.m[i], day: 'd' + B.d[i] }));
  const c = B.c, r = {};
  r.ema9 = CHX.ema(c, 9); r.rsi = CHX.rsi(c); r.st = CHX.supertrend(B.h, B.l, c).trend; const m = CHX.macd(c); r.macd = m.m; r.macds = m.s;
  const bb = CHX.bollinger(c); r.bbu = bb.up.map((x) => (x == null ? null : x)); r.avg = CHX.sessionAvg(c, B.m);
  r.sig = {}; for (const s of B.strats) r.sig[s] = CHX.strategy(s, bars).sig;
  out[bar] = r;
}
/* resampling the 1-minute candles, as the page does */
const one = inp['1'], c1 = one.o.map((o, i) => ({ t: i * 60, o, h: one.h[i], l: one.l[i], c: one.c[i], v: 1, m: one.m[i], day: 'd' + one.d[i] }));
out.r5 = CHX.resample(c1, 5).map((b) => [b.o, b.h, b.l, b.c, b.m, b.v]);
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_page_draws_what_the_research_tested():
    days = _days()
    inp, py = {}, {}
    for bar in (1, 3, 5):
        o, h, l, c, m, d = CS.bars_of(days, bar)
        inp[str(bar)] = {"o": o.tolist(), "h": h.tolist(), "l": l.tolist(), "c": c.tolist(), "m": m.tolist(), "d": d.tolist(), "strats": list(CS.STRATS)}
        py[bar] = {"ema9": CS.ema(c, 9), "rsi": CS.rsi(c), "st": CS.supertrend(h, l, c), "macd": CS.macd(c)[0], "macds": CS.macd(c)[1],
                   "bbu": CS.bollinger(c)[1], "avg": CS.session_avg(c, m), "sig": {s: CS.signals(s, o, h, l, c, m, bar) for s in CS.STRATS}}
    res = subprocess.run([NODE, "-e", JS, str(ROOT / "docs" / "charts.js")], input=json.dumps(inp), capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr
    js = json.loads(res.stdout)
    fired = 0
    for bar in (1, 3, 5):
        J, P = js[str(bar)], py[bar]
        for k in ("ema9", "rsi", "st", "macd", "macds", "avg"):
            np.testing.assert_allclose(np.array(J[k], dtype=float), P[k], rtol=0, atol=1e-6, err_msg=f"{k} at {bar}m")
        bbu = np.array([np.nan if x is None else x for x in J["bbu"]], dtype=float)
        np.testing.assert_allclose(bbu, P["bbu"], atol=1e-6, equal_nan=True, err_msg=f"bollinger at {bar}m")
        for s in CS.STRATS:
            assert J["sig"][s] == P["sig"][s].tolist(), f"{s} at {bar}m: the page's arrows differ from the tested signals"
            fired += int(np.abs(P["sig"][s]).sum())
    assert fired > 100, "the random candles should fire every kind of signal"
    o, h, l, c, m, d = CS.bars_of(days, 5)
    assert js["r5"] == [[o[i], h[i], l[i], c[i], m[i], 5] for i in range(len(o))]


BE = r"""
const CHX = require(process.argv[1]), out = {};
const put = { kind: 'PE', K: 25750, paid: 98.47, iv: 0.14, minsToExpiry: 750, minsLeftToday: 375, lot: 65 };
const call = { ...put, kind: 'CE', K: 26000, paid: 60 };
out.put = CHX.breakeven(put); out.call = CHX.breakeven(call); out.cost = CHX.costPerUnit(98.47);
out.putAt = CHX.bs(out.put.today, 25750, 375, 0.14, 'PE');
out.pnlBe = CHX.pnlAt(put, out.put.atExpiry, 750);
out.parity = CHX.bs(25900, 25900, 500, 0.14, 'CE') - CHX.bs(25900, 25900, 500, 0.14, 'PE');
out.intrinsic = [CHX.bs(25700, 25750, 0, 0.14, 'PE'), CHX.bs(25800, 25750, 0, 0.14, 'CE')];
/* the clock: Monday 14 Dec 2026 at 09:00 IST, expiry Tuesday 15 Dec; Sunday; after the close on expiry day */
const at = (s) => CHX.clock(Date.parse(s));
out.mon = [at('2026-12-14T09:00:00+05:30'), CHX.minsToExpiry(at('2026-12-14T09:00:00+05:30'), '2026-12-15')];
out.sun = [at('2026-12-13T12:00:00+05:30'), CHX.minsToExpiry(at('2026-12-13T12:00:00+05:30'), '2026-12-15')];
out.tue = [at('2026-12-15T14:30:00+05:30'), CHX.minsToExpiry(at('2026-12-15T14:30:00+05:30'), '2026-12-15'), CHX.minsToExpiry(at('2026-12-15T16:00:00+05:30'), '2026-12-15')];
out.past = CHX.minsToExpiry(at('2026-12-16T10:00:00+05:30'), '2026-12-15');
console.log(JSON.stringify(out));
"""


@needs_node
def test_breakeven_and_the_clock():
    res = subprocess.run([NODE, "-e", BE, str(ROOT / "docs" / "charts.js")], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    o = json.loads(res.stdout)
    # at expiry a bought put pays from strike - premium - charges; a call from strike + premium + charges
    assert o["put"]["atExpiry"] == pytest.approx(25750 - 98.47 - o["cost"])
    assert o["call"]["atExpiry"] == pytest.approx(26000 + 60 + o["call"]["need"] - 60)
    assert 0.5 < o["cost"] < 1.2          # Rs 40 brokerage + GST and the taxes, over a 65-unit lot
    # today's breakeven: the put is worth exactly what was paid plus charges at the day's close
    assert o["putAt"] == pytest.approx(98.47 + o["cost"], abs=0.01)
    assert o["put"]["today"] > o["put"]["atExpiry"]        # with time value left, the put breaks even nearer the money
    assert o["pnlBe"] == pytest.approx(0, abs=0.5)
    assert o["parity"] == pytest.approx(0, abs=1e-6)       # no rates or carry in the page's model: at the money, call = put
    assert o["intrinsic"] == [50, 50]
    assert o["mon"][0]["left"] == 375 and o["mon"][1] == 750
    assert o["sun"][0]["left"] == 0 and o["sun"][1] == 750
    assert o["tue"][0]["left"] == 60 and o["tue"][1] == 60 and o["tue"][2] == 0
    assert o["past"] == 0


def test_the_record_the_page_shows_is_honest():
    rec = json.loads((ROOT / "docs" / "models" / "strategy_record.json").read_text())
    R = rec["record"]
    for s in CS.STRATS:
        for bar in (1, 3, 5):
            assert f"{s}@{bar}m" in R and f"{s}@{bar}m+heavy" in R
    for k, r in R.items():
        assert r["works"] == (all(x > 0 for x in r["halves_p30_after_cost"]) and r["signals"] >= 100), k
        assert 0 <= r["p30_right_pct"] <= 100
    # what the research found: no chart strategy pays for an option buyer on its own
    assert not any(r["works"] for r in R.values())
    assert rec["period"][0] <= "2022-01-03" and rec["days"] >= 1000


def test_cost_rule():
    assert CS.cost_pts(15) == pytest.approx(6.2, abs=0.05)
    assert CS.cost_pts(30) == pytest.approx(8.6, abs=0.05)
    assert CS.cost_pts(60) == pytest.approx(13.4, abs=0.05)

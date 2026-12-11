"""docs/payoff.js (Desk TV: your positions' payoff and the 50-point strategy finder), checked through node.

The math must agree with the payoff a broker's position screen shows (worked out by hand for a long strangle: max loss = the premium paid,
breakevens = each strike plus or minus the premium over that side's quantity, max profit unlimited), with put-call parity, and with the
charges formula the audit trail uses."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import audit_trail as AT    # noqa: E402

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

SCRIPT = r"""
const PFM = require(process.argv[1]);
const out = {};
const spot = 25666.1, basis = 24.5, T = 989, left = 239, iv = 0.139, ctx = { spot, basis, left, T, atmIv: iv, real: 0.71 };
/* a long strangle: 2 lots of a call, 1 lot of a put */
const legs = [{ kind: 'CE', strike: 26000, qty: 130, avg: 180, iv, T, adj: 0 }, { kind: 'PE', strike: 25600, qty: 65, avg: 140, iv, T, adj: 0 }];
const A = PFM.analyse(legs, ctx);
out.be = A.be; out.maxLoss = A.maxLoss; out.maxProfit = A.maxProfit === Infinity ? 'inf' : A.maxProfit; out.pProfit = A.pProfit; out.theta = A.theta;
out.expAtStrikes = [A.exp(25600), A.exp(26000)];
/* put-call parity off the future */
const y = PFM.years(T), F = spot + basis;
out.parity = PFM.bs(F, 25700, y, iv, 'CE') - PFM.bs(F, 25700, y, iv, 'PE') - (F - 25700);
out.charges = [PFM.charges('BUY', 10000), PFM.charges('SELL', 10000)];
/* a synthetic chain priced by Black-Scholes, with a 0.5-point spread */
const rows = [];
for (let k = 25150; k <= 26150; k += 50) {
  const c = PFM.bs(F, k, y, iv, 'CE'), p = PFM.bs(F, k, y, iv, 'PE');
  rows.push({ k, ce: { bid: c - 0.25, ask: c + 0.25, ltp: c, epm: { iv: 13.9 } }, pe: { bid: p - 0.25, ask: p + 0.25, ltp: p, epm: { iv: 13.9 } } });
}
const chain = { atm: 25650, lot: 65, rows };
const odds = { recent: [{ entry: '10:30', sessions_after: 2, pts: 25, finish_pct: 46 }, { entry: '10:30', sessions_after: 2, pts: 50, finish_pct: 42.9 }, { entry: '10:30', sessions_after: 2, pts: 100, finish_pct: 37 }] };
const Fd = PFM.finder(chain, ctx, { within: 50, odds, hm: '11:30', sessions: 2, bp: 6977 });
out.finder = ['UP', 'DOWN'].flatMap((d) => Fd[d].map((c) => ({ dir: d, type: c.type, band: c.band, need: c.need, be: c.be, buy: c.buy, sell: c.sell, width: c.width,
  debit: c.debit, max_profit: c.max_profit, max_loss: c.max_loss, chg: c.chg, money: c.money, lots: c.lots, p: c.p_profit, odds: c.odds })));
out.odds50 = PFM.moveOdds(odds, '11:00', 2, 50); out.odds75 = PFM.moveOdds(odds, '11:00', 2, 75);
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def R():
    r = subprocess.run([NODE, "-e", SCRIPT, str(ROOT / "docs" / "payoff.js")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_a_long_strangle_matches_the_hand_worked_payoff(R):
    paid = 130 * 180 + 65 * 140                                    # Rs 32,500
    assert R["maxProfit"] == "inf"
    assert R["maxLoss"] == pytest.approx(-paid, abs=1)
    lo, hi = R["be"]
    assert lo == pytest.approx(25600 - paid / 65, abs=0.5) and hi == pytest.approx(26000 + paid / 130, abs=0.5)    # 25,100 and 26,250
    assert R["expAtStrikes"][0] == pytest.approx(-paid, abs=1) and R["expAtStrikes"][1] == pytest.approx(-paid, abs=1)
    assert 0 < R["pProfit"] < 0.2 and R["theta"] < 0              # a long strangle far from its breakevens loses to time


def test_pricing_and_charges_agree_with_the_backend(R):
    assert abs(R["parity"]) < 1e-6
    assert R["charges"][0] == pytest.approx(AT.order_charges("BUY", 10000), abs=0.01)
    assert R["charges"][1] == pytest.approx(AT.order_charges("SELL", 10000), abs=0.01)


def test_finder_only_shows_breakevens_within_50_points_and_honest_spread_math(R):
    F = R["finder"]
    assert F and {c["dir"] for c in F} == {"UP", "DOWN"}
    for c in F:
        assert c["need"] <= 50
        s = 1 if c["dir"] == "UP" else -1
        assert s * (c["be"] - 25666.1) == pytest.approx(c["need"], abs=0.01)
        if c["type"] == "spread":
            assert 0 < c["debit"] < c["width"]
            assert c["max_profit"] - c["max_loss"] == pytest.approx(c["width"] * 65, abs=0.01)    # what you can win plus lose = the width
            assert c["lots"] == min(2, int(0.9 * 6977 // c["money"]))
            assert c["band"] in ("move", "hold", "cushion")
        else:
            assert c["band"] == "intraday"
        assert 0 <= c["p"] <= 1
    assert len([c for c in F if c["dir"] == "UP"]) == len({c["band"] for c in F if c["dir"] == "UP"})   # one pick per band


def test_measured_odds_interpolate_the_table(R):
    assert R["odds50"] == pytest.approx(42.9)
    assert R["odds75"] == pytest.approx((42.9 + 37) / 2)

"""docs/flow.js (Desk TV: your rule, read live in the browser) must reach the same verdict and numbers as backend/flow_agent.py,
which is what the engine and the one trade use. Checked through node on calls, puts, no-trade and missing-data cases."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
import flow_agent as FA                 # noqa: E402
from test_flow_agent import chain, n50  # noqa: E402

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

CASES = {
    "calls": (n50(), chain()),
    "puts": (n50(up_share=0.1, top_up=2, m15=-0.2), chain(put_add=1e6, call_add=6e6, call_vol=1e8, put_vol=2.5e8)),
    "split": (n50(up_share=0.5, top_up=5), chain()),
    "money_bearish": (n50(), chain(put_add=1e6, call_add=5e6, call_vol=1e8, put_vol=1.2e8)),
    "falling_now": (n50(m15=-0.3), chain()),
    "no_stocks": (None, chain()),
    "uneven": (n50(up_share=0.63, top_up=6, m15=-0.05), chain(put_add=2.2e6, call_add=1.9e6, call_vol=1.7e8, put_vol=1.1e8)),
}

SCRIPT = r"""
const F = require(process.argv[1]);
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = {};
for (const [k, [n, c]] of Object.entries(cases)) out[k] = F.read(n, c);
process.stdout.write(JSON.stringify(out));
"""


def test_browser_and_engine_agree():
    js = json.loads(subprocess.run([NODE, "-e", SCRIPT, str(ROOT / "docs" / "flow.js")], input=json.dumps(CASES),
                                   capture_output=True, text=True, check=True).stdout)
    for name, (n, c) in CASES.items():
        py, j = FA.read(n, c), js[name]
        assert (j["fire"], j["direction"], j["strength"]) == (py["fire"], py["direction"], py["strength"]), name
        assert len(j["missing"]) == len(py["missing"]), name
        if py["breadth"]:
            for k in ("w_up", "w_down", "up", "down", "top10_up", "top10_down", "pts"):
                assert j["breadth"][k] == pytest.approx(py["breadth"][k]), (name, k)
        if py["flow"]:
            for k in ("score", "writers", "volume", "put_oi_added", "call_oi_added", "put_call_volume"):
                assert j["flow"][k] == pytest.approx(py["flow"][k]), (name, k)
            assert j["flow"]["buildup"].keys() == py["flow"]["buildup"].keys(), name
    assert js["calls"]["why"].startswith("BUY CALLS") and js["puts"]["why"].startswith("BUY PUTS")
    assert js["split"]["why"].startswith("No trade")


def test_browser_and_engine_agree_on_todays_real_files():
    """Today's published files, when this checkout has them (the data branch is fetched in CI as origin/data)."""
    try:
        n = json.loads(subprocess.run(["git", "show", "origin/data:nifty50.json"], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
        c = json.loads(subprocess.run(["git", "show", "origin/data:fno_chain.json"], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        pytest.skip("no data branch in this checkout")
    js = json.loads(subprocess.run([NODE, "-e", SCRIPT, str(ROOT / "docs" / "flow.js")], input=json.dumps({"real": [n, c]}),
                                   capture_output=True, text=True, check=True).stdout)["real"]
    py = FA.read(n, c)
    assert (js["fire"], js["direction"], js["strength"], len(js["missing"])) == (py["fire"], py["direction"], py["strength"], len(py["missing"]))
    if py["flow"]:
        assert js["flow"]["score"] == pytest.approx(py["flow"]["score"])


SESSION = r"""
const F = require(process.argv[1]);
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
for (const [k, c] of Object.entries(cases)) {
  const r = F.session(c.n50, c.chain, c.now);
  out[k] = { state: r.state, fire: r.fire, direction: r.direction, why: r.why, said: r.last ? r.last.said : null,
             allows: c.side == null ? null : F.allows(c.rule, c.side, c.now, c.expiry) };
}
process.stdout.write(JSON.stringify(out));
"""


def test_browser_and_engine_agree_on_closed_markets_and_buying_hours():
    """The panel and the other cards read the rule the same way the desks do: never firing on a shut market, buying only 09:45-14:45."""
    from datetime import datetime, timedelta, timezone
    IST = timezone(timedelta(hours=5, minutes=30))
    moments = {"fri_1315": datetime(2026, 12, 11, 13, 15, tzinfo=IST), "fri_1605": datetime(2026, 12, 11, 16, 5, tzinfo=IST),
               "sun": datetime(2026, 12, 13, 21, 40, tzinfo=IST), "fri_0930": datetime(2026, 12, 11, 9, 30, tzinfo=IST),
               "stale_1000": datetime(2026, 12, 11, 10, 0, tzinfo=IST)}
    rules = {"calls": {"fire": True, "direction": "UP", "missing": []}, "none": {"fire": False, "direction": "NONE", "missing": ["x"]}}
    cases = {}
    for name, t in moments.items():
        nn = {**n50(), "day": "2026-12-10"} if name == "stale_1000" else n50()
        for rn, rule in rules.items():
            for side in (1, -1):
                cases[f"{name}|{rn}|{side}"] = {"n50": nn, "chain": chain(), "now": {"day": t.strftime("%Y-%m-%d"), "hm": t.strftime("%H:%M"), "wd": (t.weekday() + 1) % 7},
                                                "rule": rule, "side": side, "expiry": "2026-12-11" if name == "fri_1315" and side < 0 else "2026-12-15"}
    js = json.loads(subprocess.run([NODE, "-e", SESSION, str(ROOT / "docs" / "flow.js")], input=json.dumps(cases), capture_output=True, text=True, check=True).stdout)
    for k, c in cases.items():
        t = moments[k.split("|")[0]]
        py = FA.session_read(c["n50"], c["chain"], t)
        j = js[k]
        assert (j["state"], j["fire"], j["direction"]) == (py["state"], py["fire"], py["direction"]), k
        if py["state"] != "live":
            assert j["why"] == py["why"], k                                  # the closed and waiting messages are word for word the same
        assert j["said"] == (py.get("last") or {}).get("said"), k
        assert tuple(j["allows"]) == FA.allows(c["rule"], c["side"], t, c["expiry"]), k

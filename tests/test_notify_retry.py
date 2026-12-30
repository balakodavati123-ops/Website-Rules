"""A SELL that fails to go out is sent again; a BUY kept back by the daily STOP is not a failure and is not retried."""
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import notify as N      # noqa: E402


@pytest.fixture
def net(monkeypatch):
    s = {"down": True, "got": [], "t": 1000.0}

    class R:
        def read(self):
            return b""

    def opened(req, timeout=0):
        if s["down"]:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)
        s["got"].append((req.headers["Title"], req.data.decode()))
        return R()
    monkeypatch.setenv("NTFY_TOPIC", "secret-topic-name")
    monkeypatch.setattr(N.urllib.request, "urlopen", opened)
    monkeypatch.setattr(N.time, "time", lambda: s["t"])
    monkeypatch.setattr(N, "QUEUE", [])
    monkeypatch.setattr(N, "STATS", {})
    monkeypatch.setattr(N, "HOLD", None)
    return s


def test_an_important_message_is_tried_again_and_arrives_once(net):
    assert N.push("SELL 25100 CE", "now", 5) is False and len(N.QUEUE) == 1
    assert "429" in N.STATS["error"] and "secret" not in N.STATS["error"]
    net["down"], net["t"] = False, 1010.0
    assert N.flush() == 0                                    # not before 20 seconds
    net["t"] = 1025.0
    assert N.flush() == 1 and N.flush() == 0 and len(net["got"]) == 1 and "25 seconds late" in net["got"][0][1] and N.STATS["late"] == 1


def test_it_stops_after_five_minutes_and_small_messages_are_not_queued(net):
    N.push("SELL 25100 CE", "now", 5)
    N.push("note", "x", 3)
    assert len(N.QUEUE) == 1
    for t in range(1020, 1340, 20):
        net["t"] = float(t)
        N.flush()
    assert not N.QUEUE and N.STATS["lost"] == 1


def test_a_held_buy_is_not_a_failure(net, monkeypatch):
    monkeypatch.setattr(N, "HOLD", lambda title: title.startswith("BUY"))
    assert N.send("BUY 25000 PE", "x", 5) == "held" and N.push("BUY 25000 PE", "x", 5) is False and not N.QUEUE
    net["down"] = False
    assert N.send("SELL 25100 CE", "x", 5) == "sent"

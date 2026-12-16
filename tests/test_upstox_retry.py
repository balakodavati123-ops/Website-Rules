"""Upstox refuses calls over its rate limits with HTTP 429. The client waits a moment and tries once more, and counts the load for the status line."""
import io
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import upstox as U    # noqa: E402


def _fake(codes):
    seq = list(codes)

    def urlopen(req, timeout=60):
        c = seq.pop(0)
        if c != 200:
            raise urllib.error.HTTPError(req.full_url, c, "Too Many Requests", {}, io.BytesIO(b""))
        return io.BytesIO(b'{"ok": 1}')
    return urlopen


def test_one_retry_after_a_429(monkeypatch):
    monkeypatch.setattr(U.time, "sleep", lambda s: None)
    monkeypatch.setattr(U.urllib.request, "urlopen", _fake([429, 200]))
    U.LOAD.update(minute="", calls=0, refused=0)
    assert U._get("https://api.upstox.com/v2/x", "t") == b'{"ok": 1}'
    assert U.LOAD["calls"] == 2 and U.LOAD["refused"] == 1


def test_gives_up_after_the_second_429_retries_a_server_fault_once_and_never_a_refusal(monkeypatch):
    monkeypatch.setattr(U.time, "sleep", lambda s: None)
    monkeypatch.setattr(U.urllib.request, "urlopen", _fake([429, 429]))
    with pytest.raises(urllib.error.HTTPError):
        U._get("https://api.upstox.com/v2/x", "t")
    monkeypatch.setattr(U.urllib.request, "urlopen", _fake([502, 200]))             # a passing 502 / 503: asked once more (16 Dec 2026)
    assert U._get("https://api.upstox.com/v2/x", "t") == b'{"ok": 1}'
    monkeypatch.setattr(U.urllib.request, "urlopen", _fake([401, 200]))             # a refused token is not a passing fault: no retry
    with pytest.raises(urllib.error.HTTPError):
        U._get("https://api.upstox.com/v2/x", "t")

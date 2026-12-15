"""The live engine imports many desks under short names. Two modules under one name silently breaks the first one (15 Dec: the fast
call was imported as FC, which was already the forecast). The quantum desk's state once clashed with another `qm` the same way."""
import ast
from collections import Counter
from pathlib import Path

SRC = (Path(__file__).resolve().parents[1] / "backend" / "engine.py").read_text()


def test_no_two_imports_share_a_name():
    names = Counter()
    for n in ast.parse(SRC).body:
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                names[a.asname or a.name.split(".")[0]] += 1
    assert [k for k, v in names.items() if v > 1] == []


def test_the_fast_call_state_has_its_own_name():
    assert "fcall = {" in SRC and 'fc["st"]' not in SRC and "FCALL.tick(" in SRC


def test_the_engine_hands_over_to_new_code():
    assert "if new_code():" in SRC and 'sys.exit(75 if CODE["new"] else 0)' in SRC
    wf = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "market.yml").read_text()
    assert '"$rc" -eq 75' in wf and "[ -f /tmp/new_code ]" in wf

"""The quantum desk's scenario bank: every NIFTY trading day 2022-2026 as 375 one-minute log returns, with the day's gap and India VIX.
Each past day is one possible future for the rest of today; backend/quantum.py weights them by how much each resembles today.

    python quant/build_qbank.py <nifty 1-minute db dir> <india vix daily json>

Writes docs/models/qbank.npz (returns stored as int16 in units of 0.001%)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from run_open_close import load_days      # noqa: E402

OUT = ROOT / "docs" / "models" / "qbank.npz"
SCALE = 1e5


def build(days: list, vix: dict) -> dict:
    vd = sorted(vix)
    rows = []
    for i in range(1, len(days)):
        d, a = days[i]
        prev_close = days[i - 1][1][-1, 3]
        pv = [x for x in vd if x < d]
        if not pv or d not in vix:
            continue
        c = a[:, 3]
        r = np.empty(375)
        r[0] = np.log(c[0] / a[0, 0])
        r[1:] = np.diff(np.log(c))
        rows.append((d, float(np.log(a[0, 0] / prev_close)), float(vix[pv[-1]][3]), float(vix[d][0]), float(vix[d][3]), r))
    R = np.clip(np.round(np.array([x[5] for x in rows]) * SCALE), -32767, 32767).astype(np.int16)
    return {"days": np.array([x[0] for x in rows]), "gap": np.array([x[1] for x in rows], dtype=np.float32),
            "vix_prev": np.array([x[2] for x in rows], dtype=np.float32), "vix_open": np.array([x[3] for x in rows], dtype=np.float32),
            "vix_close": np.array([x[4] for x in rows], dtype=np.float32), "r": R}


if __name__ == "__main__":
    B = build(load_days(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT, **B)
    print(len(B["days"]), "days", B["days"][0], "to", B["days"][-1], OUT.stat().st_size, "bytes")

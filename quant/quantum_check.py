"""The quantum desk's chance of profit, measured twice: by the plain weighted count over the past days, and by amplitude estimation on a
simulated quantum circuit (backend/qcircuit.py, Qiskit). 60 days from 2024-2026 at 10:00, the best plan each day. Writes
quant/results/quantum_check.json.

    pip install qiskit==2.6.3 qiskit-algorithms==0.4.0
    python quant/quantum_check.py <nifty 1-minute db dir>"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
sys.path.insert(0, str(ROOT / "backend"))
import qcircuit as QC                     # noqa: E402
import quantum as Q                       # noqa: E402
import run_quantum_backtest as RB         # noqa: E402
from run_open_close import load_days      # noqa: E402

OUT = ROOT / "quant" / "results" / "quantum_check.json"


def main(db: str, n: int = 60) -> dict:
    B = Q.load_bank()
    days = dict(load_days(db))
    pick = [d for d in B["days"] if d >= "2024-01-01" and d in days]
    pick = [pick[int(i)] for i in np.linspace(0, len(pick) - 1, n)]
    rows, t0 = [], time.time()
    for d in pick:
        i = int(np.flatnonzero(B["days"] == d)[0])
        spot = float(days[d][RB.M0, 3])
        f0 = Q.bank_features(B, RB.M0)[i]
        e = RB.expiry_of(d)
        mte, cal = RB.mins_to(d, e, RB.M0)
        C = RB.legs_for(spot, B["vix_prev"][i] / 100 * RB.iv_mult(cal), mte)
        R = Q.plan(B, f0, RB.M0, spot, float(B["vix_open"][i]), C, mte, RB.LOT, before=d, circuit=QC.p_profit)
        c = R["circuit"]
        if c:
            rows.append({"day": d, "plan": R["plans"][0]["name"], "count": c["exact"], "circuit": c["p"], "low": c["low"], "high": c["high"], "qubits": c["qubits"],
                         "oracle_calls": c["oracle_calls"]})
    diff = np.abs([r["circuit"] - r["count"] for r in rows])
    out = {"days": len(rows), "qubits": rows[0]["qubits"] if rows else None, "max_gap_pct_pts": round(float(diff.max()) * 100, 2) if rows else None,
           "avg_gap_pct_pts": round(float(diff.mean()) * 100, 2) if rows else None,
           "count_inside_circuit_95pct_range_pct": round(float(np.mean([r["low"] <= r["count"] <= r["high"] for r in rows])) * 100, 1) if rows else None,
           "seconds": round(time.time() - t0, 1), "rows": rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    r = main(sys.argv[1])
    print(json.dumps({k: v for k, v in r.items() if k != "rows"}, indent=1))

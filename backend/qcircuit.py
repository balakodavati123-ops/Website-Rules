"""The quantum circuit: the chance a plan makes money, measured by amplitude estimation on a simulated quantum computer.

The plan's results on the weighted past days (backend/quantum.py) are loaded into the amplitudes of a small quantum register (one basis
state per profit band, 2^n of them, half below zero and half above). A comparator gate flags the bands above zero, and Iterative Amplitude
Estimation (Grover iterations, then measurement) reads off the flagged probability: the chance of profit. Classically the same number is a
weighted count; the circuit gets it to within about 1 point (95% confidence). It runs in a simulator (Qiskit), not on quantum hardware.

If Qiskit is not installed the desk still works: every function here returns None."""
from __future__ import annotations

import warnings

import numpy as np

QUBITS = 4                                       # 16 profit bands


def bands(pnl: np.ndarray, w: np.ndarray, n: int = QUBITS) -> tuple[np.ndarray, np.ndarray]:
    """(probability per band, band edges): 2^(n-1) bands from the worst loss to zero, 2^(n-1) from just above zero to the best gain."""
    pnl, w = np.asarray(pnl, float), np.asarray(w, float)
    w = w / w.sum()
    half = 2 ** (n - 1)
    lo, hi = min(float(pnl.min()), -1e-9), max(float(pnl.max()), 1e-9)
    edges = np.concatenate([np.linspace(lo, 0, half + 1)[:-1], [0.0], np.linspace(0, hi, half + 1)[1:]])
    idx = np.where(pnl > 0, half + np.minimum(((pnl / hi) * half).astype(int), half - 1),
                   np.minimum(((pnl - lo) / (0 - lo) * half).astype(int), half - 1))
    p = np.bincount(idx, weights=w, minlength=2 * half)
    return p / p.sum(), edges


def p_profit(pnl, w, n: int = QUBITS, epsilon: float = 0.01, seed: int = 7) -> dict | None:
    """{p, low, high, exact, qubits, oracle_calls}: the circuit's chance of profit with its 95% range, beside the plain weighted count."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            from qiskit import QuantumCircuit
            from qiskit.circuit.library import IntegerComparator, StatePreparation
            from qiskit.primitives import StatevectorSampler
            from qiskit_algorithms import EstimationProblem, IterativeAmplitudeEstimation
    except Exception:
        return None
    pnl = np.asarray(pnl, float)
    if len(pnl) == 0:
        return None
    p, _ = bands(pnl, w, n)
    half = 2 ** (n - 1)
    exact = float(p[half:].sum())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        cmp = IntegerComparator(n, half, geq=True)
        A = QuantumCircuit(cmp.num_qubits)
        A.append(StatePreparation(np.sqrt(p)), range(n))
        A.append(cmp, range(cmp.num_qubits))
        prob = EstimationProblem(state_preparation=A, objective_qubits=[n])
        r = IterativeAmplitudeEstimation(epsilon_target=epsilon, alpha=0.05, sampler=StatevectorSampler(seed=seed)).estimate(prob)
    lo, hi = (float(x) for x in r.confidence_interval)
    return {"p": round(float(r.estimation), 4), "low": round(lo, 4), "high": round(hi, 4), "exact": round(exact, 4),
            "qubits": int(cmp.num_qubits), "oracle_calls": int(r.num_oracle_queries)}

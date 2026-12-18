"""Do NIFTY's 50 stocks turn before NIFTY does? A test on real minute prices, Dec 2022 - Nov 2026.

    python quant/run_turn_signal.py STOCK_DIR DB_DIR
        STOCK_DIR: one SYMBOL.npz per NIFTY 50 stock (days, closes: days x 375 one-minute closes, 09:15-15:29)
        DB_DIR:    nifty50_1m_YYYY.bin.gz (NIFTY 1-minute candles)

The question from 18 Dec 2026: NIFTY made its low at 09:37 and reversed 200 points. Could the stocks underneath have said "the selling
is drying up" at the low, before NIFTY itself turned?

At every minute from 09:30 to 15:00 when NIFTY is within 0.1% of its day low (or high, mirrored), using only prices up to that minute:
  at_low   share of index weight in stocks sitting at their own day low (within 0.05%)
  up5      share of index weight in stocks up over the last 5 minutes
  diverge  NIFTY at a new day low while at_low is lower than it was at NIFTY's previous low (fewer stocks confirm the new low)
  ew_gap   equal-weight 5-minute return of the 50 minus NIFTY's (the many small stocks turning before the heavy ones)
What follows: NIFTY's move over the next 15, 30 and 60 minutes, and whether it rose 0.3% before falling another 0.15%.

Thresholds are picked on Dec 2022 - Dec 2024 and checked untouched on 2025 - Nov 2026. A signal counts only if it beats plain "near
the low" in both halves. Writes quant/results/turn_signal.json and docs/models/turn_signal.json."""
from __future__ import annotations

import glob
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
sys.path.insert(0, str(ROOT / "backend"))
from run_open_close import load_days          # noqa: E402
import nifty50 as N50                          # noqa: E402

W = {s: w for s, _, _, w, _ in N50.TABLE}
START, END = 15, 345                           # 09:30 .. 15:00
NEAR, AT = 0.001, 0.0005
HORIZ = (15, 30, 60)
SPLIT = "2025-01-01"


def load_stocks(folder: str) -> tuple[list[str], list[str], np.ndarray, np.ndarray]:
    syms, mats, days = [], [], None
    for f in sorted(glob.glob(os.path.join(folder, "*.npz"))):
        s = Path(f).stem
        if s not in W:
            continue
        z = np.load(f)
        d = [str(x) for x in z["days"]]
        if days is None:
            days = d
        if d != days:
            continue
        syms.append(s)
        mats.append(z["closes"].astype(float))
    C = np.stack(mats, axis=1)                  # days x stocks x 375
    for i in range(C.shape[0]):                 # fill gaps forward within a day
        for j in range(C.shape[1]):
            row = C[i, j]
            if np.isnan(row).all():
                continue
            first = np.flatnonzero(~np.isnan(row))[0]
            row[:first] = row[first]
            for m in range(1, 375):
                if np.isnan(row[m]):
                    row[m] = row[m - 1]
    return syms, days, C, np.array([W[s] for s in syms])


def features(nf: np.ndarray, st: np.ndarray, w: np.ndarray, side: int) -> dict:
    """One day. nf: 375 x 4 NIFTY OHLC; st: stocks x 375 closes; side -1 = lows, +1 = highs (mirrored so 'turn' means against the
    move). Returns per-minute arrays for the minutes NIFTY is near its extreme."""
    c, lo, hi = nf[:, 3], nf[:, 2], nf[:, 1]
    if side < 0:
        ext = np.minimum.accumulate(lo)
        near = c <= ext * (1 + NEAR)
        s_ext = np.minimum.accumulate(st, axis=1)
        at = (st <= s_ext * (1 + AT))
        new_ext = np.r_[False, lo[1:] < ext[:-1]]
    else:
        ext = np.maximum.accumulate(hi)
        near = c >= ext * (1 - NEAR)
        s_ext = np.maximum.accumulate(st, axis=1)
        at = (st >= s_ext * (1 - AT))
        new_ext = np.r_[False, hi[1:] > ext[:-1]]
    ws = w / w.sum()
    at_w = (ws[:, None] * at).sum(0)
    r5 = np.full_like(st, np.nan)
    r5[:, 5:] = st[:, 5:] / st[:, :-5] - 1
    up5 = (ws[:, None] * (r5 > 0)).sum(0) if side < 0 else (ws[:, None] * (r5 < 0)).sum(0)
    n5 = np.full(375, np.nan)
    n5[5:] = c[5:] / c[:-5] - 1
    with np.errstate(all="ignore"):
        ew = np.nanmean(np.where(np.isnan(r5), np.nan, r5), axis=0) if np.isfinite(r5).any() else np.full(375, np.nan)
    ew_gap = (ew - n5) * (1 if side < 0 else -1)
    prev_at = np.full(375, np.nan)              # at_low when NIFTY set its previous extreme, at least 10 minutes earlier
    hist = []
    for t in range(375):
        if new_ext[t]:
            hist.append(t)
        cands = [h for h in hist if h <= t - 10]
        if cands:
            prev_at[t] = at_w[cands[-1]]
    diverge = new_ext & (at_w < prev_at - 0.15)
    fwd = {h: np.full(375, np.nan) for h in HORIZ}
    for h in HORIZ:
        fwd[h][: 375 - h] = (c[h:] / c[: 375 - h] - 1) * (-side)   # positive = NIFTY moved against the extreme (a turn)
    turn = np.full(375, np.nan)
    for t in range(375 - 30):
        p = c[t]
        path = c[t + 1: t + 31] / p - 1
        if side < 0:
            up_i = np.flatnonzero(path >= 0.003)
            dn_i = np.flatnonzero(path <= -0.0015)
        else:
            up_i = np.flatnonzero(path <= -0.003)
            dn_i = np.flatnonzero(path >= 0.0015)
        turn[t] = 1.0 if up_i.size and (not dn_i.size or up_i[0] < dn_i[0]) else 0.0
    idx = np.arange(375)
    keep = near & (idx >= START) & (idx <= END)
    return {"keep": keep, "at": at_w, "up5": up5, "diverge": diverge, "ew_gap": ew_gap, "fwd": fwd, "turn": turn, "c": c}


def collect(days_n: dict, sdays: list[str], C: np.ndarray, w: np.ndarray) -> list[dict]:
    rows = []
    for i, d in enumerate(sdays):
        nf = days_n.get(d)
        if nf is None:
            continue
        st = C[i]
        if np.isnan(st).any():
            continue
        for side in (-1, 1):
            F = features(nf, st, w, side)
            last = -99
            for t in np.flatnonzero(F["keep"]):
                if t - last < 5:                # at most one sample every 5 minutes, so one slow grind is not counted 30 times
                    continue
                if np.isnan(F["fwd"][30][t]) or np.isnan(F["turn"][t]):
                    continue
                last = t
                rows.append({"day": d, "t": int(t), "side": side, "at": float(F["at"][t]), "up5": float(F["up5"][t]),
                             "diverge": bool(F["diverge"][t]), "ew_gap": float(F["ew_gap"][t]),
                             "f15": float(F["fwd"][15][t]), "f30": float(F["fwd"][30][t]),
                             "f60": float(F["fwd"][60][t]) if not np.isnan(F["fwd"][60][t]) else None, "turn": float(F["turn"][t])})
    return rows


def stats(rs: list[dict]) -> dict:
    if not rs:
        return {"n": 0}
    f30 = np.array([r["f30"] for r in rs]) * 100
    f15 = np.array([r["f15"] for r in rs]) * 100
    f60 = np.array([r["f60"] for r in rs if r["f60"] is not None]) * 100
    tn = np.array([r["turn"] for r in rs])
    se = f30.std(ddof=1) / np.sqrt(len(f30)) if len(f30) > 1 else np.nan
    return {"n": len(rs), "days": len({r["day"] for r in rs}), "turn_pct": round(100 * tn.mean(), 1), "f15_pct": round(f15.mean(), 3),
            "f30_pct": round(f30.mean(), 3), "f60_pct": round(f60.mean(), 3) if len(f60) else None, "f30_t": round(f30.mean() / se, 2) if se else None,
            "f30_up_pct": round(100 * (f30 > 0).mean(), 1)}


RULES = {
    "few stocks at their low (at <= x)": ("at", "le", (0.05, 0.10, 0.15, 0.20, 0.30)),
    "stocks turning (up5 >= x)": ("up5", "ge", (0.4, 0.5, 0.6, 0.7)),
    "small stocks leading (ew_gap >= x)": ("ew_gap", "ge", (0.0005, 0.001, 0.0015, 0.002)),
}


def main(stock_dir: str, db_dir: str) -> dict:
    syms, sdays, C, w = load_stocks(stock_dir)
    days_n = dict(load_days(db_dir))
    rows = collect(days_n, sdays, C, w)
    tr = [r for r in rows if r["day"] < SPLIT]
    te = [r for r in rows if r["day"] >= SPLIT]
    out = {"stocks": len(syms), "weight_covered_pct": round(float(w.sum()), 1), "days": len({r["day"] for r in rows}),
           "first": rows[0]["day"] if rows else None, "last": rows[-1]["day"] if rows else None, "split": SPLIT,
           "base": {"train": stats(tr), "test": stats(te)},
           "base_by_side": {("lows" if s < 0 else "highs"): {"train": stats([r for r in tr if r["side"] == s]), "test": stats([r for r in te if r["side"] == s])} for s in (-1, 1)},
           "rules": {}}
    pick = []
    for name, (k, op, xs) in RULES.items():
        res = []
        for x in xs:
            f = (lambda r, k=k, x=x: r[k] <= x) if op == "le" else (lambda r, k=k, x=x: r[k] >= x)
            a, b = stats([r for r in tr if f(r)]), stats([r for r in te if f(r)])
            res.append({"x": x, "train": a, "test": b})
        best = max((r_ for r_ in res if r_["train"]["n"] >= 200), key=lambda r_: r_["train"]["f30_pct"], default=None)
        out["rules"][name] = {"grid": res, "picked_on_train": best}
        if best:
            pick.append((name, best))
    dv_tr, dv_te = [r for r in tr if r["diverge"]], [r for r in te if r["diverge"]]
    out["rules"]["fewer stocks confirm a new low (diverge)"] = {"train": stats(dv_tr), "test": stats(dv_te)}
    bt, be = out["base"]["train"], out["base"]["test"]
    verdict = []
    for name, b in pick + [("fewer stocks confirm a new low (diverge)", {"train": stats(dv_tr), "test": stats(dv_te)})]:
        a_, b_ = b["train"], b["test"]
        if not a_.get("n") or not b_.get("n"):
            continue
        beats = a_["f30_pct"] > bt["f30_pct"] and b_["f30_pct"] > be["f30_pct"] and a_["turn_pct"] > bt["turn_pct"] and b_["turn_pct"] > be["turn_pct"]
        verdict.append({"rule": name, "x": b.get("x"), "beats_base_both_halves": bool(beats),
                        "test_turn_pct": b_["turn_pct"], "base_test_turn_pct": be["turn_pct"], "test_f30_pct": b_["f30_pct"],
                        "base_test_f30_pct": be["f30_pct"], "test_n": b_["n"], "test_t": b_.get("f30_t")})
    out["verdict"] = verdict
    out["model_check"] = model_check(tr, te)
    return out


def model_check(tr: list[dict], te: list[dict]) -> dict:
    """All four reads plus time of day and side together, in a logistic regression and a small gradient-boosted tree, fitted on the
    first half and scored on the second (AUC 0.5 = no information). Needs scikit-learn; skipped without it."""
    try:
        from sklearn.ensemble import GradientBoostingClassifier
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import roc_auc_score
    except ImportError:
        return {"skipped": "scikit-learn not installed"}
    X = lambda rs: np.array([[r["at"], r["up5"], r["ew_gap"] * 1000, float(r["diverge"]), r["t"] / 375, r["side"]] for r in rs])
    out = {}
    for tgt in ("turn", "up30"):
        y = lambda rs: np.array([r["turn"] if tgt == "turn" else float(r["f30"] > 0) for r in rs])
        for nm, m in (("logistic", LogisticRegression(max_iter=1000)), ("trees", GradientBoostingClassifier(n_estimators=150, max_depth=3, random_state=0))):
            m.fit(X(tr), y(tr))
            pr = m.predict_proba(X(te))[:, 1]
            yt, top = y(te), pr >= np.quantile(pr, 0.9)
            out[f"{tgt}|{nm}"] = {"test_auc": round(float(roc_auc_score(yt, pr)), 3), "top10_rate_pct": round(float(yt[top].mean() * 100), 1),
                                  "base_rate_pct": round(float(yt.mean() * 100), 1),
                                  "top10_f30_pct": round(float(np.mean([r["f30"] for r, k in zip(te, top) if k]) * 100), 4)}
    return out


if __name__ == "__main__":
    res = main(sys.argv[1], sys.argv[2])
    for p in (ROOT / "quant/results/turn_signal.json", ROOT / "docs/models/turn_signal.json"):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("stocks", "weight_covered_pct", "days", "first", "last", "base", "base_by_side")}, indent=1))
    for v in res["verdict"]:
        print(v)

"""Your rule (backend/flow_agent.py), replayed minute by minute on 2023-2026 with real data, and traded on real option prices.

Data (public, Hugging Face; raw files are not stored in this repository):
  the 50 stocks   xxparthparekhxx/indian-stock-market-minute-data (MIT): one-minute closes, fetched by quant/fetch_hf_nifty50_minutes.py
  the options     thetrademarkk/india-index-options-1m (CC BY-NC 4.0, educational use): one-minute price, volume and open interest
  NIFTY           the desk's own one-minute NIFTY history

Each minute, as the live rule reads it:
  breadth   share of NIFTY's weight in stocks up on the day (today's weights from backend/nifty50.py: the index's members changed a little
            over these years), and how many of the 10 heaviest are up
  flow      within 300 points of NIFTY: writers (put OI added - call OI added since yesterday's close) / both, and volume (call - put) /
            both, averaged
  now       NIFTY's last 15 minutes (the live rule reads the future)
BUY CALL: 60%+ of the weight up, 6+ of the 10 heaviest up, flow +0.20 or more, NIFTY not down 0.10%+ in 15 minutes. BUY PUT: the mirror.

The trade, as the live paper track (backend/trade_call.py flow_track): 09:45-14:45, never on expiry day, one lot of the at-the-money
option at the real price plus half a spread (0.4% + Rs 0.25); sold at the real price less half a spread when the rule fires the other way,
or at 15:25. Full charges. Then the same signals with fixed exits (target / stop / time), chosen on 2023-24 and checked on 2025-26.

    python quant/run_rule_replay.py <nifty 1-minute db dir> <stock npz dir> <dir of options/NIFTY/*.parquet>"""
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
import flow_agent as FA                  # noqa: E402
import nifty50 as N                      # noqa: E402
import quantum as Q                      # noqa: E402
from run_open_close import load_days     # noqa: E402

OUT = ROOT / "quant" / "results" / "rule_replay.json"
PAGE = ROOT / "docs" / "models" / "rule_record.json"
LOT, FROM = 65, "2023-01-01"
E_FROM, E_TO, OUT_M = 30, 330, 370       # 09:45, 14:45, 15:25 as minutes from 09:15
SPLIT = "2025-01-01"


def hm(m: int) -> str:
    return f"{(555 + m) // 60:02d}:{(555 + m) % 60:02d}"


# ------------------------------------------------------------------------------------------------------------------------ data
def load_stocks(npz_dir: str) -> dict:
    """{sym: (days index {day: row}, closes days x 375, previous close per row)}"""
    out = {}
    for f in glob.glob(os.path.join(npz_dir, "*.npz")):
        z = np.load(f)
        days, c = [str(d) for d in z["days"]], z["closes"].astype(float)
        prev = np.concatenate([[np.nan], c[:-1, -1]])
        out[Path(f).stem] = ({d: i for i, d in enumerate(days)}, c, prev)
    return out


def breadth_series(S: dict, day: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray] | None:
    """Per minute: % of weight up, % of weight down, heaviest-10 up, heaviest-10 down."""
    top = sorted(N.WEIGHT, key=lambda s: -N.WEIGHT[s])[:10]
    up_w, dn_w, tot = np.zeros(375), np.zeros(375), np.zeros(375)
    t_up, t_dn = np.zeros(375), np.zeros(375)
    seen = 0
    for s, w in N.WEIGHT.items():
        if s not in S or day not in S[s][0]:
            continue
        i = S[s][0][day]
        c, p = S[s][1][i], S[s][2][i]
        if not (p > 0) or np.isnan(c).all():
            continue
        seen += 1
        chg = c / p - 1
        ok = ~np.isnan(chg)
        tot += np.where(ok, w, 0)
        up_w += np.where(ok & (chg > 0), w, 0)
        dn_w += np.where(ok & (chg < 0), w, 0)
        if s in top:
            t_up += ok & (chg > 0)
            t_dn += ok & (chg < 0)
    if seen < 40:
        return None
    tot = np.maximum(tot, 1e-9)
    return 100 * up_w / tot, 100 * dn_w / tot, t_up, t_dn


def load_options(opt_dir: str, days: set[str]) -> tuple[dict, set]:
    """{day: {"exp", (strike, kind): (close[375], cum volume[375], OI[375] forward-filled, OI at yesterday's close)}} for the nearest expiry
    after the day, and the set of expiry days."""
    import pandas as pd
    out, expiries = {}, set()
    for f in sorted(glob.glob(os.path.join(opt_dir, "*.parquet"))):
        e = Path(f).stem
        expiries.add(e)
        if os.path.getsize(f) < 1000:
            continue
        df = pd.read_parquet(f, columns=["timestamp", "close", "volume", "open_interest", "trading_day", "strike", "option_type"])
        df["m"] = df["timestamp"].dt.hour * 60 + df["timestamp"].dt.minute - 555
        df = df[(df["m"] >= 0) & (df["m"] < 375)]
        tds = sorted(str(x) for x in df["trading_day"].unique())
        last_oi = {}
        for d in tds:
            g = df[df["trading_day"] == d]
            todays = {}
            for (k, t), h in g.groupby(["strike", "option_type"]):
                m = h["m"].to_numpy()
                c = np.full(375, np.nan)
                c[m] = h["close"].to_numpy()
                v = np.zeros(375)
                v[m] = h["volume"].to_numpy()
                oi = np.full(375, np.nan)
                o = h["open_interest"].to_numpy().astype(float)
                keep = (o > 0) & (m > 0)                                # the 09:15 bar's OI does not line up with the rest: skipped
                oi[m[keep]] = o[keep]
                for i in range(1, 375):
                    if np.isnan(c[i]):
                        c[i] = c[i - 1]
                    if np.isnan(oi[i]):
                        oi[i] = oi[i - 1]
                key = (float(k), str(t))
                todays[key] = (c, np.cumsum(v), oi, last_oi.get(key))
            for key, val in todays.items():
                ok = val[2][~np.isnan(val[2])]
                if len(ok):
                    last_oi[key] = float(ok[-1])
            if d < e and d in days and d not in out:
                out[d] = {"exp": e, **todays}
    return out, expiries


def flow_series(O: dict, spot: np.ndarray, band: float = FA.BAND) -> np.ndarray:
    """The flow score per minute (NaN where it cannot be read)."""
    keys = [k for k in O if isinstance(k, tuple)]
    if not keys:
        return np.full(375, np.nan)
    K = np.array([k[0] for k in keys])
    isce = np.array([k[1] == "CE" for k in keys])
    vol = np.stack([O[k][1] for k in keys])
    oi = np.stack([O[k][2] for k in keys])
    base = np.array([O[k][3] if O[k][3] is not None else np.nan for k in keys])
    add = oi - base[:, None]
    near = np.abs(K[:, None] - spot[None, :]) <= band
    okadd = near & ~np.isnan(add)
    a_ce = np.where(okadd & isce[:, None], add, 0).sum(0)
    a_pe = np.where(okadd & ~isce[:, None], add, 0).sum(0)
    v_ce = np.where(near & isce[:, None], vol, 0).sum(0)
    v_pe = np.where(near & ~isce[:, None], vol, 0).sum(0)
    den, vden = np.abs(a_ce) + np.abs(a_pe), v_ce + v_pe
    writers = np.where(den > 0, (a_pe - a_ce) / np.maximum(den, 1e-9), np.nan)
    volume = np.where(vden > 0, (v_ce - v_pe) / np.maximum(vden, 1e-9), np.nan)
    return (writers + volume) / 2


# ------------------------------------------------------------------------------------------------------------------------ the rule
def signals(wu, wd, tu, td, fl, spot) -> np.ndarray:
    """+1 BUY CALL, -1 BUY PUT, 0 nothing, per minute."""
    m15 = np.full(375, np.nan)
    m15[15:] = (spot[15:] / spot[:-15] - 1) * 100
    up = (wu >= FA.W_MIN) & (tu >= FA.TOP_MIN) & (fl >= FA.FLOW_MIN) & (m15 > -FA.M15_MAX_AGAINST)
    dn = (wd >= FA.W_MIN) & (td >= FA.TOP_MIN) & (fl <= -FA.FLOW_MIN) & (m15 < FA.M15_MAX_AGAINST)
    return np.where(up, 1, np.where(dn, -1, 0))


def hs(px: float) -> float:
    return 0.004 * px + 0.25


def trade(px: np.ndarray, i: int, j: int) -> float:
    e = px[i] + hs(px[i])
    x = px[j] - hs(px[j])
    return float((x - e) * LOT - Q.charges(e * LOT, x * LOT))


def replay_day(sig: np.ndarray, spot: np.ndarray, O: dict) -> list[dict]:
    """flow_track: buy on a fire, out when it fires the other way or at 15:25; again on the next fire."""
    out, m = [], E_FROM
    while m <= E_TO:
        if sig[m] == 0:
            m += 1
            continue
        side = int(sig[m])
        k = float(round(spot[m] / 50) * 50)
        key = (k, "CE" if side > 0 else "PE")
        if key not in O or not (O[key][0][m] > 1):
            m += 1
            continue
        px = O[key][0]
        j = next((x for x in range(m + 1, OUT_M) if sig[x] == -side), OUT_M)
        out.append({"at": hm(m), "out": hm(j), "side": side, "strike": k, "entry": round(float(px[m]), 2), "exit": round(float(px[j]), 2),
                    "pnl": round(trade(px, m, j), 1), "pts": round(float(spot[j] - spot[m]) * side, 1), "m": m, "j": j})
        m = j if j < OUT_M and sig[j] == -side else OUT_M + 1          # the turn opens the other side at once, as flow_track does
    return out


def plan_grid(px: np.ndarray, m: int) -> np.ndarray:
    """Real result of every (target, stop, hold) exit plan for one entry at minute m, out by 15:25."""
    end = OUT_M - (m + 1)
    V = px[m + 1: OUT_M + 1][None, :]
    O = Q.outcomes(V, np.array([px[m] + hs(px[m])]), np.zeros(1, int), end, LOT, 1, min(0.2, hs(px[m]) / px[m]))
    return O["pnl"][:, 0]


# ------------------------------------------------------------------------------------------------------------------------ run
def run(db: str, npz_dir: str, opt_dir: str) -> dict:
    nd = {d: a for d, a in load_days(db) if d >= FROM}
    S = load_stocks(npz_dir)
    OPT, expiries = load_options(opt_dir, set(nd))
    print("days:", len(nd), "with options:", len(OPT), "stocks:", len(S), flush=True)
    trades, days_used, first_fire = [], 0, []
    plans = [(t, s, h) for t in Q.TARGETS for s in Q.STOPS for h in Q.HOLDS]
    for d in sorted(nd):
        if d in expiries or d not in OPT:
            continue
        spot = nd[d][:, 3]
        b = breadth_series(S, d)
        if b is None:
            continue
        fl = flow_series(OPT[d], spot)
        sig = signals(*b, fl, spot)
        days_used += 1
        for t in replay_day(sig, spot, OPT[d]):
            trades.append({"day": d, **t})
        fm = next((m for m in range(E_FROM, E_TO + 1) if sig[m] != 0), None)
        if fm is not None:
            side = int(sig[fm])
            k = float(round(spot[fm] / 50) * 50)
            key = (k, "CE" if side > 0 else "PE")
            if key in OPT[d] and OPT[d][key][0][fm] > 1:
                first_fire.append({"day": d, "at": hm(fm), "side": side, "grid": plan_grid(OPT[d][key][0], fm).round(1).tolist(),
                                   "opp": round(trade(OPT[d][(k, "PE" if side > 0 else "CE")][0], fm, OUT_M), 1) if (k, "PE" if side > 0 else "CE") in OPT[d] and OPT[d][(k, "PE" if side > 0 else "CE")][0][fm] > 1 else None,
                                   "hold": round(trade(OPT[d][key][0], fm, OUT_M), 1), "pts": round(float(spot[OUT_M] - spot[fm]) * side, 1)})
    return summarise(trades, first_fire, plans, days_used)


def _s(x):
    x = np.asarray([v for v in x if v is not None], dtype=float)
    return {"n": int(len(x)), "avg_rs": round(float(x.mean()), 1) if len(x) else None, "total_rs": round(float(x.sum())) if len(x) else 0,
            "win_pct": round(float((x > 0).mean() * 100), 1) if len(x) else None}


def summarise(trades: list[dict], ff: list[dict], plans: list, days_used: int) -> dict:
    yrs = sorted({t["day"][:4] for t in trades} | {f["day"][:4] for f in ff})
    G = np.array([f["grid"] for f in ff]) if ff else np.zeros((0, len(plans)))
    tr_ = np.array([f["day"] < SPLIT for f in ff])
    best = int(np.argmax(G[tr_].mean(0))) if tr_.any() else 0
    out = {"period": [min(t["day"] for t in trades), max(t["day"] for t in trades)] if trades else None, "days": days_used,
           "source": "Hugging Face: xxparthparekhxx/indian-stock-market-minute-data (stocks), thetrademarkk/india-index-options-1m (options)",
           "as_live": {**_s([t["pnl"] for t in trades]), "right_pct": round(float(np.mean([t["pts"] > 0 for t in trades]) * 100), 1) if trades else None,
                       "avg_pts": round(float(np.mean([t["pts"] for t in trades])), 1) if trades else None,
                       "calls": sum(t["side"] > 0 for t in trades), "puts": sum(t["side"] < 0 for t in trades),
                       "days_with_a_signal": len({t["day"] for t in trades}),
                       "by_year": {y: _s([t["pnl"] for t in trades if t["day"][:4] == y]) for y in yrs},
                       "by_side": {"calls": _s([t["pnl"] for t in trades if t["side"] > 0]), "puts": _s([t["pnl"] for t in trades if t["side"] < 0])}},
           "first_signal_held_to_1525": {**_s([f["hold"] for f in ff]), "right_pct": round(float(np.mean([f["pts"] > 0 for f in ff]) * 100), 1) if ff else None,
                                         "avg_pts": round(float(np.mean([f["pts"] for f in ff])), 1) if ff else None,
                                         "by_year": {y: _s([f["hold"] for f in ff if f["day"][:4] == y]) for y in yrs}},
           "opposite_side_same_moments": _s([f["opp"] for f in ff]),
           "exits_picked_on_2023_24": {"plan": {"target": plans[best][0], "stop": plans[best][1], "hold_min": plans[best][2]},
                                       "2023_24": _s(G[tr_, best].tolist()), "2025_26_unseen": _s(G[~tr_, best].tolist())},
           "trades": trades[-400:], "first_signals": [{k: v for k, v in f.items() if k != "grid"} for f in ff]}
    return out


if __name__ == "__main__":
    R = run(*sys.argv[1:4])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(R))
    PAGE.write_text(json.dumps({k: v for k, v in R.items() if k not in ("trades", "first_signals")}, indent=1))
    print(json.dumps({k: v for k, v in R.items() if k not in ("trades", "first_signals")}, indent=1))

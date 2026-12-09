"""Can a candle's footprint (order flow inside the candle) tell where the next candle goes? Tested on real trade-by-trade data.

Why this data: a footprint needs every trade with its aggressor (did a buyer lift the offer or a seller hit the bid?). NSE does not
publish that history for free, and Upstox gives candles, not classified trades. Binance publishes every USDT-M futures trade with that
flag (data.binance.vision, aggTrades: price, quantity, time, is_buyer_maker). BTC and ETH perpetual futures are among the most traded
contracts in the world, with fast market makers on both sides: the same mechanics the reel describes for MCX crude.

Footprint candles at 15 seconds, 1 minute and 5 minutes. Rows: a fixed price step per symbol and timeframe (about an eighth of a typical
candle's range). Per row: volume bought by market orders (aggressive buyers) and sold by market orders (aggressive sellers).

Signals tested (as footprint traders describe them):
  absorption at the low   (the reel's example) a big red candle whose two lowest rows hold the heaviest share of its aggressive
                          selling (top fifth of big red candles), at least 2x the buying there. Claim: a big buyer is absorbing,
                          so price stops / turns up.
                          Also with "price held": the candle closed in the upper three quarters of its range.
  absorption at the high  the mirror: big green candle, heavy aggressive buying in the top two rows. Claim: turns down.
  stacked imbalances      3+ consecutive rows where buyers beat sellers 3:1 on the diagonal (or sellers beat buyers). Claim: continuation.
  delta divergence        green candle with net selling, or red candle with net buying. Claim: reversal.
  strong delta            the top / bottom 10% of net buying as a share of volume. Claim: continuation.
Each is compared with the plain candle that has the same shape (a big red candle without the footprint condition), because the question
is what the footprint adds to the candle, and with all candles.

Outcome: the next candle's return (close to close, basis points), how often it moved the way the signal says, and for absorption at the
low, how often the next candle still made a lower low. Costs: a market-order trader pays about 5 bps a side on Binance (10 bps round trip);
NIFTY futures cost less, options more. Results on the first and second half of the days separately.

Usage: python quant/run_footprint.py <dir with SYMBOL-aggTrades-YYYY-MM-DD.zip files>
Writes quant/results/footprint.json. Research only.
"""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TFS = {"15s": 15, "1m": 60, "5m": 300}
COST_BPS = 10.0
BIG = 1.5                      # a "big" candle: range at least 1.5x the median of the previous 60 candles
COLS = ["agg_trade_id", "price", "quantity", "first_trade_id", "last_trade_id", "transact_time", "is_buyer_maker"]


def read_trades(f: Path) -> pd.DataFrame:
    head = pd.read_csv(f, nrows=1, header=None)
    has_header = not str(head.iloc[0, 0]).isdigit()
    df = pd.read_csv(f, header=0 if has_header else None, names=None if has_header else COLS, usecols=["price", "quantity", "transact_time", "is_buyer_maker"],
                     dtype={"price": "float64", "quantity": "float64", "transact_time": "int64"})
    m = df["is_buyer_maker"]
    df["sell"] = m.astype(str).str.lower().isin(("true", "1")).to_numpy() if m.dtype != bool else m.to_numpy()
    return df


def bars(df: pd.DataFrame, tf: int, row: float) -> pd.DataFrame:
    """Footprint candles: OHLC, volumes and the footprint features, one row per candle."""
    b = (df["transact_time"].to_numpy() // (tf * 1000)).astype(np.int64)
    px, q, sell = df["price"].to_numpy(), df["quantity"].to_numpy(), df["sell"].to_numpy()
    lv = np.floor(px / row).astype(np.int64)
    t = pd.DataFrame({"b": b, "px": px, "buy": np.where(sell, 0.0, q), "sel": np.where(sell, q, 0.0), "lv": lv})
    g = t.groupby("b", sort=True)
    o = pd.DataFrame({"open": g["px"].first(), "high": g["px"].max(), "low": g["px"].min(), "close": g["px"].last(),
                      "buy": g["buy"].sum(), "sel": g["sel"].sum()})
    o["vol"] = o["buy"] + o["sel"]
    L = t.groupby(["b", "lv"], sort=True)[["buy", "sel"]].sum().reset_index()
    L["tot"] = L["buy"] + L["sel"]
    gb = L.groupby("b")
    L["rb"] = gb.cumcount()                                    # rank from the bottom row
    L["rt"] = gb.cumcount(ascending=False)                     # rank from the top row
    L["nl"] = gb["lv"].transform("size")
    bot = L[(L["rb"] < 2) & (L["nl"] >= 4)].groupby("b")[["buy", "sel"]].sum()
    top = L[(L["rt"] < 2) & (L["nl"] >= 4)].groupby("b")[["buy", "sel"]].sum()
    o["bot_buy"], o["bot_sel"] = bot["buy"], bot["sel"]
    o["top_buy"], o["top_sel"] = top["buy"], top["sel"]
    poc = L.loc[L.groupby("b")["tot"].idxmax(), ["b", "rb", "nl"]].set_index("b")
    o["poc_pos"] = (poc["rb"] / (poc["nl"] - 1).clip(lower=1))
    # diagonal imbalances: buyers at row i against sellers at the row below; sellers at row i against buyers at the row above
    same = (L["b"].to_numpy()[1:] == L["b"].to_numpy()[:-1])
    bi, si = np.zeros(len(L), bool), np.zeros(len(L), bool)
    mv = float(np.median(L["tot"])) * 0.5
    bu, se = L["buy"].to_numpy(), L["sel"].to_numpy()
    bi[1:] = same & (bu[1:] >= 3 * np.maximum(se[:-1], 1e-12)) & (bu[1:] >= mv)
    si[:-1] = same & (se[:-1] >= 3 * np.maximum(bu[1:], 1e-12)) & (se[:-1] >= mv)
    L["bi"], L["si"] = bi, si
    o["stack_buy"] = _max_run(L, "bi")
    o["stack_sel"] = _max_run(L, "si")
    o["nlev"] = gb.size()
    return o.fillna({"bot_buy": 0, "bot_sel": 0, "top_buy": 0, "top_sel": 0, "stack_buy": 0, "stack_sel": 0})


def _max_run(L: pd.DataFrame, col: str) -> pd.Series:
    """Longest run of consecutive True rows inside each candle."""
    f = L[col].to_numpy()
    b = L["b"].to_numpy()
    new = np.ones(len(L), bool)
    new[1:] = (b[1:] != b[:-1]) | (f[1:] != f[:-1])
    rid = np.cumsum(new)
    run = pd.Series(f.astype(int)).groupby(rid).transform("sum").to_numpy() * f
    return pd.Series(run, index=b).groupby(level=0).max()


def features(o: pd.DataFrame, tf: int) -> pd.DataFrame:
    o = o.sort_index().copy()
    o["rng"] = o["high"] - o["low"]
    o["med_rng"] = o["rng"].rolling(60, min_periods=20).median().shift(1)
    o["big"] = o["rng"] >= BIG * o["med_rng"]
    o["red"], o["green"] = o["close"] < o["open"], o["close"] > o["open"]
    o["cp"] = np.where(o["rng"] > 0, (o["close"] - o["low"]) / o["rng"].replace(0, np.nan), 0.5)
    o["dpct"] = (o["buy"] - o["sel"]) / o["vol"]
    nxt = o.index.to_series().shift(-1) == o.index.to_series() + 1
    nx3 = o.index.to_series().shift(-3) == o.index.to_series() + 3
    o["r0"] = (o["close"] / o["open"] - 1) * 1e4
    o["r1"] = np.where(nxt, (o["close"].shift(-1) / o["close"] - 1) * 1e4, np.nan)
    o["r3"] = np.where(nx3, (o["close"].shift(-3) / o["close"] - 1) * 1e4, np.nan)
    o["lower_low"] = np.where(nxt, o["low"].shift(-1) < o["low"], np.nan)
    o["higher_high"] = np.where(nxt, o["high"].shift(-1) > o["high"], np.nan)
    sel_share = o["bot_sel"] / o["sel"].replace(0, np.nan)
    buy_share = o["top_buy"] / o["buy"].replace(0, np.nan)
    br, bg = o["big"] & o["red"], o["big"] & o["green"]
    ql, qh = sel_share[br].quantile(0.8), buy_share[bg].quantile(0.8)   # the heaviest fifth of big candles, so every timeframe has cases
    o["abs_low"] = br & (sel_share >= ql) & (o["bot_sel"] >= 2 * o["bot_buy"])
    o["abs_low_held"] = o["abs_low"] & (o["cp"] >= 0.25)
    o["abs_high"] = bg & (buy_share >= qh) & (o["top_buy"] >= 2 * o["top_sel"])
    o["abs_high_held"] = o["abs_high"] & (o["cp"] <= 0.75)
    o["big_red_plain"] = o["big"] & o["red"] & ~o["abs_low"]
    o["big_red_held_plain"] = o["big"] & o["red"] & (o["cp"] >= 0.25) & ~o["abs_low"]
    o["big_green_plain"] = o["big"] & o["green"] & ~o["abs_high"]
    o["stack_up"] = o["stack_buy"] >= 3
    o["stack_dn"] = o["stack_sel"] >= 3
    o["div_bear"] = o["green"] & (o["dpct"] < -0.05)
    o["div_bull"] = o["red"] & (o["dpct"] > 0.05)
    return o


SIGNALS = [  # name, column, direction the claim expects (+1 up, -1 down), plain-candle control
    ("absorption at the low (the reel's pattern)", "abs_low", 1, "big_red_plain"),
    ("absorption at the low, price held", "abs_low_held", 1, "big_red_held_plain"),
    ("absorption at the high", "abs_high", -1, "big_green_plain"),
    ("absorption at the high, price held", "abs_high_held", -1, None),
    ("stacked buying imbalances (3+ rows)", "stack_up", 1, None),
    ("stacked selling imbalances (3+ rows)", "stack_dn", -1, None),
    ("delta divergence: green candle, net selling", "div_bear", -1, None),
    ("delta divergence: red candle, net buying", "div_bull", 1, None),
    ("strong net buying (top 10%)", "d_top", 1, None),
    ("strong net selling (bottom 10%)", "d_bot", -1, None),
]


def stats(x: pd.DataFrame, d: int) -> dict:
    r1 = x["r1"].dropna()
    n = len(r1)
    if n < 20:
        return {"n": n}
    m, sd = float(r1.mean()), float(r1.std(ddof=1))
    return {"n": n, "next_bps": round(m, 2), "t": round(m / (sd / math.sqrt(n)), 2) if sd > 0 else None,
            "right_pct": round(float(((np.sign(r1) * d) > 0).mean() * 100), 1), "flat_pct": round(float((r1 == 0).mean() * 100), 1),
            "next3_bps": round(float(x["r3"].dropna().mean()), 2),
            "after_cost_bps": round(d * m - COST_BPS, 2)}


def main() -> None:
    t0 = time.time()
    src = Path(sys.argv[1])
    files = sorted(src.glob("*-aggTrades-*.zip"))
    syms = sorted({f.name.split("-")[0] for f in files})
    res = {"generated": datetime.now().strftime("%Y-%m-%dT%H:%M"), "source": "Binance USDT-M futures aggTrades (data.binance.vision), every trade with its aggressor",
           "status": "VERIFIED_HISTORICAL", "cost_bps_round_trip": COST_BPS, "symbols": {}}
    for sym in syms:
        fs = [f for f in files if f.name.startswith(sym + "-")]
        days = [f.name.split("-aggTrades-")[1][:10] for f in fs]
        half_day = days[len(days) // 2]
        per_tf: dict = {tf: [] for tf in TFS}
        rows: dict = {}
        ntr = 0
        for f, day in zip(fs, days):
            df = read_trades(f)
            ntr += len(df)
            for tf, sec in TFS.items():
                if tf not in rows:                                    # row size from the first day: an eighth of the median range
                    g = df.groupby(df["transact_time"] // (sec * 1000))["price"]
                    med = float((g.max() - g.min()).median())
                    mag = 10 ** math.floor(math.log10(max(med / 8, 1e-9)))
                    rows[tf] = max(mag * min((1, 2, 2.5, 5, 10), key=lambda k: abs(k * mag - med / 8)), 0.01)
                o = bars(df, sec, rows[tf])
                o["day"] = day
                per_tf[tf].append(o)
            print(f"{sym} {day}: {len(df):,} trades ({time.time() - t0:.0f}s)", flush=True)
            del df
        out = {"days": len(days), "from": days[0], "to": days[-1], "trades": ntr, "timeframes": {}}
        for tf, parts in per_tf.items():
            o = features(pd.concat(parts), TFS[tf])
            q90, q10 = o["dpct"].quantile(0.9), o["dpct"].quantile(0.1)
            o["d_top"], o["d_bot"] = o["dpct"] >= q90, o["dpct"] <= q10
            o["half"] = np.where(o["day"] < half_day, "first", "second")
            base = o[o["r1"].notna()]
            tfo = {"row_size": rows[tf], "candles": int(len(o)), "avg_levels": round(float(o["nlev"].mean()), 1),
                   "all_candles": {"next_bps": round(float(base["r1"].mean()), 2), "up_pct": round(float((base["r1"] > 0).mean() * 100), 1),
                                   "flat_pct": round(float((base["r1"] == 0).mean() * 100), 1), "abs_next_bps": round(float(base["r1"].abs().mean()), 2)},
                   "delta_vs_this_candle_corr": round(float(base[["dpct", "r0"]].corr().iloc[0, 1]), 3),
                   "delta_vs_next_candle_corr": round(float(base[["dpct", "r1"]].corr().iloc[0, 1]), 3),
                   "next_by_delta_decile": [round(float(v), 2) for v in base.groupby(pd.qcut(base["dpct"], 10, labels=False, duplicates="drop"))["r1"].mean()],
                   "signals": []}
            for nm, col, d, ctrl in SIGNALS:
                x = o[o[col]]
                row = {"signal": nm, "expects": "up" if d > 0 else "down", "all": stats(x, d),
                       "first_half": stats(x[x["half"] == "first"], d), "second_half": stats(x[x["half"] == "second"], d)}
                if col in ("abs_low", "abs_low_held"):
                    ll = x["lower_low"].dropna()
                    row["next_makes_lower_low_pct"] = round(float(ll.mean() * 100), 1) if len(ll) else None
                if ctrl:
                    c = o[o[ctrl]]
                    row["plain_candle"] = {"control": ctrl, **stats(c, d)}
                    if col.startswith("abs_low"):
                        cl = c["lower_low"].dropna()
                        row["plain_candle"]["next_makes_lower_low_pct"] = round(float(cl.mean() * 100), 1) if len(cl) else None
                        if len(ll) >= 20 and len(cl) >= 20:            # is the gap to the plain candle bigger than chance?
                            p = (ll.sum() + cl.sum()) / (len(ll) + len(cl))
                            se = math.sqrt(p * (1 - p) * (1 / len(ll) + 1 / len(cl)))
                            row["lower_low_gap_z"] = round(float((ll.mean() - cl.mean()) / se), 2) if se > 0 else None
                tfo["signals"].append(row)
            out["timeframes"][tf] = tfo
            print(f"  {sym} {tf}: {len(o):,} candles, row {rows[tf]}, delta-vs-this {tfo['delta_vs_this_candle_corr']}, delta-vs-next {tfo['delta_vs_next_candle_corr']}")
            for s in tfo["signals"]:
                a, p = s["all"], s.get("plain_candle") or {}
                print(f"    {s['signal'][:44]:44s} n={a.get('n'):6} next {a.get('next_bps')} bps right {a.get('right_pct')}% t {a.get('t')} | "
                      f"halves {s['first_half'].get('next_bps')}/{s['second_half'].get('next_bps')} | plain {p.get('next_bps')} right {p.get('right_pct')}"
                      + (f" | lower low {s.get('next_makes_lower_low_pct')} vs plain {p.get('next_makes_lower_low_pct')} z {s.get('lower_low_gap_z')}" if 'next_makes_lower_low_pct' in s else ""))
        res["symbols"][sym] = out
    res["seconds"] = round(time.time() - t0)
    (ROOT / "quant/results/footprint.json").write_text(json.dumps(res, indent=1))
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()

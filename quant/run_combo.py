"""Strategy by market type and big days: does switching NIFTY option strategies by the month's market and by big news days pay?

Data: quant/results/trades_ledger.json.gz, every NIFTY weekly option from Oct 2024 to Nov 2026 on real 1-minute traded prices (Upstox
expired-instrument candles), 0 to 4 days to expiry (DTE). Each day has up to 180 intraday trade rules: 5 structures (at-the-money straddle,
two "lean" straddles, one option with the morning move, one option against it) x 4 entry times (09:20, 10:30, 11:00, 12:45) x 9 target/stop
pairs, out by 15:20 at the latest. One lot, slippage and full charges included. NIFTY daily closes: Yahoo Finance ^NSEI.

What is known before each day's trade:
  market type of the last month   the previous 20 sessions. Trend efficiency = |net move| / sum of daily moves. At or above 0.315 (the top
                                  third of 2022 to Sep 2024, before this data starts) the month is TRENDING UP or DOWN; below, SIDEWAYS.
  big days                        scheduled: RBI policy day (decision at 10:00), the session after a US Fed decision, Union Budget day.
                                  news shock: NIFTY at 09:20 is 1% or more away from the previous close (big overnight news).
  days to expiry                  0, 1-2, 3-4.

The combination picks one rule (or no trade) per cell, walk-forward: each month's picks use only the months before it (at least six), so
every result is out of sample (Apr 2025 to Nov 2026). A rule qualifies with 15+ past trades in its cell (8 for big-day cells), a positive
average after costs and a profit factor of 1.1+; the best average minus one standard error wins; with none, the cell does not trade.

Versions compared: one rule for every day; India VIX mode x DTE (the desk's earlier regime study); last month's market type x DTE; the same
skipping big days; the same with big days given their own rules; market type x VIX mode x DTE; the same idea with this month's type known in
hindsight (not tradable, an upper bound); and a research-only version that may also SELL the straddle (naked selling: needs about
Rs 2-3 lakh margin a lot and is against the desk's rules).

Reported per version: trades, win rate, profit factor (rupees won / rupees lost), average win / average loss, net, net without the 5 best
trades of each year, worst drawdown, lowest account from Rs 1 lakh, and the worst drawdown and result for each DTE.
Writes quant/results/combo_strategy.json and quant/results/report_combo.md. Research only; nothing places an order.
"""
from __future__ import annotations

import gzip
import json
import math
import sys
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from run_event_study import FOMC, RBI   # noqa: E402

OUT = ROOT / "quant/results"
BUDGET = ["2025-02-01", "2026-02-01"]
TREND_ER = 0.315          # top third of 20-session trend efficiency, Jan 2022 to Sep 2024
SHOCK_PCT = 1.0
START_CAPITAL = 100000.0
MIN_MONTHS = 6
REF = ["atm|09:20|TP50|SL35", "lean_100|10:30|TP50|SL35", "dir_with|09:20|TP50|SL35", "dir_against|09:20|TP50|SL35", "short_atm|09:20|TP35|SL50"]
DTE_BUCKET = {0: "DTE 0", 1: "DTE 1-2", 2: "DTE 1-2", 3: "DTE 3-4", 4: "DTE 3-4"}
STRUCT_TXT = {"atm": "buy straddle at the money", "lean_100": "buy straddle leaning 100 pts with the morning move",
              "lean_150_250": "buy straddle leaning 150-250 pts", "dir_with": "buy one option with the morning move",
              "dir_against": "buy one option against the morning move", "short_atm": "SELL straddle at the money (research only)"}


def nifty_daily() -> list[tuple[str, float]]:
    u = ("https://query1.finance.yahoo.com/v8/finance/chart/%5ENSEI?period1=" + str(int(datetime(2024, 6, 1).timestamp()))
         + "&period2=" + str(int(datetime.now().timestamp())) + "&interval=1d")
    r = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read())["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    return [(str((datetime.fromtimestamp(t, timezone.utc) + timedelta(hours=5, minutes=30)).date()), q["close"][i])
            for i, t in enumerate(r["timestamp"]) if q["close"][i]]


def month_type(closes: list[float]) -> tuple[str, float, float]:
    ch = [closes[i + 1] - closes[i] for i in range(len(closes) - 1)]
    path = sum(abs(x) for x in ch)
    er = abs(sum(ch)) / path if path else 0.0
    ret = closes[-1] / closes[0] - 1
    if er >= TREND_ER:
        return ("TRENDING UP" if ret > 0 else "TRENDING DOWN"), er, ret
    return "SIDEWAYS", er, ret


def short_rows(rows: list[dict]) -> list[dict]:
    """The same at-the-money straddle path, sold instead of bought: the buyer's stop is the seller's target and the other way round.
    Charges are taken as the buyer's (the sale moves to the entry; the difference is a few rupees)."""
    out = []
    for r in rows:
        if r["strike_policy"] != "atm":
            continue
        s = dict(r)
        s["strike_policy"] = "short_atm"
        s["config_id"] = f"short_atm|{r['entry_window']}|TP{round(r['stop_pct'] * 100)}|SL{round(r['target_pct'] * 100)}"
        s["net_pnl_inr"] = round(-r["gross_pnl_inr"] - r["slippage_inr"] - r["est_charges_inr"], 2)
        out.append(s)
    return out


def _dd(xs: list[float], start: float = 0.0) -> tuple[float, float]:
    eq, peak, dd, low = start, start, 0.0, start
    for x in xs:
        eq += x
        peak = max(peak, eq)
        dd = min(dd, eq - peak)
        low = min(low, eq)
    return round(dd), round(low)


def metrics(tr: list[dict]) -> dict:
    tr = sorted(tr, key=lambda r: r["entry_timestamp_ist"])
    xs = [r["net_pnl_inr"] for r in tr]
    n = len(xs)
    if not n:
        return {"trades": 0}
    w, l = [x for x in xs if x > 0], [x for x in xs if x <= 0]
    sd = math.sqrt(sum((x - sum(xs) / n) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    by_year = defaultdict(list)
    for r in tr:
        by_year[r["entry_timestamp_ist"][:4]].append(r["net_pnl_inr"])
    top5 = sum(sum(sorted(v, reverse=True)[:5]) for v in by_year.values())
    dd, _ = _dd(xs)
    _, low = _dd(xs, START_CAPITAL)
    run = best_run = 0
    for x in xs:
        run = run + 1 if x <= 0 else 0
        best_run = max(best_run, run)
    by_dte = {}
    for k in range(5):
        v = [r["net_pnl_inr"] for r in tr if r["dte"] == k]
        if v:
            wl, ll = sum(x for x in v if x > 0), -sum(x for x in v if x <= 0)
            by_dte[str(k)] = {"trades": len(v), "won_pct": round(sum(1 for x in v if x > 0) / len(v) * 100, 1), "net": round(sum(v)),
                              "profit_factor": round(wl / ll, 2) if ll else None, "max_drawdown": _dd(v)[0], "worst_trade": round(min(v))}
    return {"trades": n, "won_pct": round(len(w) / n * 100, 1), "profit_factor": round(sum(w) / -sum(l), 2) if l and sum(l) else None,
            "avg_win_to_avg_loss": round((sum(w) / len(w)) / (-sum(l) / len(l)), 2) if w and l and sum(l) else None,
            "net": round(sum(xs)), "avg": round(sum(xs) / n), "t": round(sum(xs) / n / (sd / math.sqrt(n)), 2) if sd else None,
            "net_without_5_best_each_year": round(sum(xs) - top5), "max_drawdown": dd, "lowest_account_from_1L": low,
            "longest_losing_run": best_run,
            "by_year": {y: {"trades": len(v), "net": round(sum(v)), "without_5_best": round(sum(v) - sum(sorted(v, reverse=True)[:5]))} for y, v in sorted(by_year.items())},
            "by_dte": by_dte}


def _lcb(xs: list[float]) -> float:
    n = len(xs)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return m - sd / math.sqrt(n)


def choose(by_cfg: dict, min_n: int) -> tuple[str | None, dict]:
    best, key, info = None, None, {}
    for cid, xs in by_cfg.items():
        if len(xs) < min_n:
            continue
        w, l = sum(x for x in xs if x > 0), -sum(x for x in xs if x <= 0)
        pf = w / l if l > 0 else 9.9
        avg = sum(xs) / len(xs)
        if avg <= 0 or pf < 1.1:
            continue
        k = _lcb(xs)
        if key is None or k > key:
            best, key, info = cid, k, {"n": len(xs), "avg": round(avg), "pf": round(pf, 2), "won_pct": round(sum(1 for x in xs if x > 0) / len(xs) * 100, 1)}
    return best, info


def walk_forward(days: list[str], by_day: dict, cell_of, min_n_of=lambda c: 15) -> dict:
    """cell_of(day) -> cell name, or None for no trade that day. Returns the trades taken and the decisions."""
    months = sorted({d[:7] for d in days})
    taken, decisions = [], []
    for m in months[MIN_MONTHS:]:
        stats: dict = defaultdict(lambda: defaultdict(list))
        for d in days:
            if d[:7] >= m:
                break
            c = cell_of(d)
            if c:
                for cid, r in by_day[d].items():
                    stats[c][cid].append(r["net_pnl_inr"])
        picks = {c: choose(v, min_n_of(c)) for c, v in stats.items()}
        for d in (x for x in days if x[:7] == m):
            c = cell_of(d)
            cid = picks.get(c, (None, {}))[0] if c else None
            decisions.append({"day": d, "cell": c, "rule": cid or "NO TRADE"})
            if cid and cid in by_day[d]:
                taken.append(by_day[d][cid])
    final: dict = defaultdict(lambda: defaultdict(list))
    for d in days:
        c = cell_of(d)
        if c:
            for cid, r in by_day[d].items():
                final[c][cid].append(r["net_pnl_inr"])
    today = {c: dict(zip(("rule", "past_record"), choose(v, min_n_of(c)))) for c, v in sorted(final.items())}
    return {"taken": taken, "decisions": decisions, "test_from": months[MIN_MONTHS], "test_to": months[-1], "rules_from_all_data": today}


def main() -> None:
    rows = json.loads(gzip.decompress((OUT / "trades_ledger.json.gz").read_bytes()))
    shorts = short_rows(rows)
    by_day: dict = defaultdict(dict)
    by_day_s: dict = defaultdict(dict)

    def put(dct: dict, r: dict) -> None:   # about 30 days sit in two expiry weeks (DTE 0 of one, DTE 4 of the next): keep the nearest expiry
        d, cid = r["entry_timestamp_ist"][:10], r["config_id"]
        if cid not in dct[d] or r["dte"] < dct[d][cid]["dte"]:
            dct[d][cid] = r
    for r in rows:
        put(by_day, r)
        put(by_day_s, r)
    for r in shorts:
        put(by_day_s, r)
    days = sorted(by_day)
    first = {}
    for d in days:
        c = [r for r in by_day[d].values() if r["entry_window"] == "09:20"]
        if c:
            first[d] = min(c, key=lambda r: r["dte"])
    nd = nifty_daily()
    dates = [d for d, _ in nd]
    feat = {}
    for d in days:
        i = next((k for k in range(len(dates) - 1, -1, -1) if dates[k] < d), None)
        if i is None or i < 20 or d not in first:
            continue
        closes = [c for _, c in nd[i - 20:i + 1]]
        mt, er, ret = month_type(closes)
        r0 = first[d]
        open_move = (r0["spot_at_entry"] / closes[-1] - 1) * 100
        feat[d] = {"month": mt, "er": round(er, 3), "ret20_pct": round(ret * 100, 2), "dte": r0["dte"], "vix_mode": r0["mode"],
                   "open_move_pct": round(open_move, 2), "prev_close": closes[-1]}
    fed_next = {next((d for d in days if d > f), None) for f in FOMC}
    for d, f in feat.items():
        f["event"] = ("RBI policy" if d in RBI else "Union Budget" if d in BUDGET else "after Fed decision" if d in fed_next else None)
        f["shock"] = abs(f["open_move_pct"]) >= SHOCK_PCT
        f["big"] = "scheduled event" if f["event"] else ("news shock open" if f["shock"] else None)
    # this calendar month's type, known only once the month is over (hindsight)
    by_month: dict = defaultdict(list)
    for d, c in nd:
        by_month[d[:7]].append(c)
    prev_close = {}
    ms = sorted(by_month)
    for k in range(1, len(ms)):
        prev_close[ms[k]] = by_month[ms[k - 1]][-1]
    hind = {m: month_type([prev_close[m]] + v)[0] for m, v in by_month.items() if m in prev_close}
    days = [d for d in days if d in feat]

    F = feat
    B = DTE_BUCKET
    versions = {
        "one_rule": ("One rule for every day", lambda d: "ALL", by_day, None),
        "vix_dte": ("India VIX mode x DTE (earlier desk study)", lambda d: f"{F[d]['vix_mode']} | {B[F[d]['dte']]}", by_day, None),
        "month_dte": ("Last month's market type x DTE", lambda d: f"{F[d]['month']} | {B[F[d]['dte']]}", by_day, None),
        "month_dte_skip_big": ("Market type x DTE, no trade on big days", lambda d: None if F[d]["big"] else f"{F[d]['month']} | {B[F[d]['dte']]}", by_day, None),
        "month_dte_big_rules": ("Market type x DTE, big days get their own rules",
                                lambda d: f"BIG: {F[d]['big']}" if F[d]["big"] else f"{F[d]['month']} | {B[F[d]['dte']]}", by_day,
                                lambda c: 8 if c.startswith("BIG") else 15),
        "month_vix_dte": ("Market type x VIX mode x DTE", lambda d: f"{F[d]['month']} | {F[d]['vix_mode']} | {B[F[d]['dte']]}", by_day, None),
        "hindsight_month_dte": ("This month's type known in hindsight x DTE (NOT tradable)", lambda d: f"{hind.get(d[:7], 'SIDEWAYS')} | {B[F[d]['dte']]}", by_day, None),
        "with_selling_research": ("Market type x DTE + big-day rules, may also SELL the straddle (research only)",
                                  lambda d: f"BIG: {F[d]['big']}" if F[d]["big"] else f"{F[d]['month']} | {B[F[d]['dte']]}", by_day_s,
                                  lambda c: 8 if c.startswith("BIG") else 15),
    }
    res = {"generated": datetime.now().strftime("%Y-%m-%dT%H:%M"), "status": "VERIFIED_HISTORICAL",
           "source": "Upstox expired NIFTY weekly options, 1-minute traded prices (trades_ledger); NIFTY daily closes from Yahoo ^NSEI",
           "days": len(days), "from": days[0], "to": days[-1], "lot": "1 lot per trade (25 to Dec 2024, 75 in 2025, 65 in 2026); straddles are 1 lot of each leg",
           "rules": {"trend_efficiency_threshold": TREND_ER, "shock_open_pct": SHOCK_PCT, "min_months_before_testing": MIN_MONTHS},
           "day_counts": {}, "versions": {}}
    cnt: dict = defaultdict(int)
    for d in days:
        cnt["month: " + F[d]["month"]] += 1
        cnt["big: " + (F[d]["big"] or "normal")] += 1
        if F[d]["event"]:
            cnt["event: " + F[d]["event"]] += 1
    res["day_counts"] = dict(sorted(cnt.items()))
    for key, (name, cell_of, src, mn) in versions.items():
        wf = walk_forward(days, src, cell_of, mn or (lambda c: 15))
        m = metrics(wf["taken"])
        tested = [x for x in wf["decisions"]]
        big_taken = [r for r in wf["taken"] if F[r["entry_timestamp_ist"][:10]]["big"]]
        per_cell: dict = defaultdict(list)
        for r in wf["taken"]:
            per_cell[cell_of(r["entry_timestamp_ist"][:10])].append(r)
        res["versions"][key] = {"name": name, "test_from": wf["test_from"], "test_to": wf["test_to"], "days_tested": len(tested),
                                "days_traded": len(wf["taken"]), **m, "on_big_days": metrics(big_taken),
                                "per_cell": {c: {k: v for k, v in metrics(x).items() if k in ("trades", "won_pct", "profit_factor", "net", "max_drawdown")} for c, x in sorted(per_cell.items())},
                                "rules_from_all_data": wf["rules_from_all_data"]}
    # what each structure did, by market type and on big days (all rules, whole period: a description, not a test)
    desc: dict = {}
    for s in STRUCT_TXT:
        src = [r for d in days for r in by_day_s[d].values() if r["strike_policy"] == s]
        g: dict = defaultdict(list)
        for r in src:
            d = r["entry_timestamp_ist"][:10]
            if d not in F:
                continue
            g["all days"].append(r["net_pnl_inr"])
            g["month: " + F[d]["month"]].append(r["net_pnl_inr"])
            g["day: " + (F[d]["event"] or ("news shock open" if F[d]["shock"] else "normal"))].append(r["net_pnl_inr"])
            g[f"DTE {r['dte']}"].append(r["net_pnl_inr"])
        desc[s] = {"what": STRUCT_TXT[s], **{k: {"trades": len(v), "avg": round(sum(v) / len(v)), "won_pct": round(sum(1 for x in v if x > 0) / len(v) * 100, 1),
                                               "profit_factor": round(sum(x for x in v if x > 0) / -sum(x for x in v if x <= 0), 2)} for k, v in sorted(g.items())}}
    res["structures_all_rules_whole_period"] = desc
    # fixed rules, no choosing: the whole period, drawdown per DTE, and each big-day type counted in days (the 180 rules of one day are not
    # 180 independent results)
    fixed = {}
    for cid in REF:
        tr = [by_day_s[d][cid] for d in days if cid in by_day_s[d]]
        days_by: dict = defaultdict(list)
        for r in tr:
            d = r["entry_timestamp_ist"][:10]
            days_by[F[d]["event"] or ("news shock open" if F[d]["shock"] else "normal")].append(r["net_pnl_inr"])
            days_by["month: " + F[d]["month"]].append(r["net_pnl_inr"])
        fixed[cid] = {"what": STRUCT_TXT[cid.split("|")[0]], **metrics(tr),
                      "by_day_type": {k: {"days": len(v), "won_days": sum(1 for x in v if x > 0), "net": round(sum(v))} for k, v in sorted(days_by.items())}}
    res["fixed_rules_whole_period"] = fixed
    # big-day moves: how far NIFTY went from the 09:20 price to the 15:20 exit, against normal days
    mv: dict = defaultdict(list)
    for d in days:
        r0 = first[d]
        mv[F[d]["event"] or ("news shock open" if F[d]["shock"] else "normal")].append(abs(r0["spot_at_exit"] / r0["spot_at_entry"] - 1) * 100) if r0["exit_reason"].startswith("SQUARE") else None
    res["nifty_0920_to_1520_abs_move_pct"] = {k: {"days": len(v), "avg": round(sum(v) / len(v), 2)} for k, v in sorted(mv.items()) if v}
    (OUT / "combo_strategy.json").write_text(json.dumps(res, indent=1, default=str))

    L = ["# Strategy by market type and big days, walk-forward on real NIFTY option prices", "",
         f"{len(days)} days, {days[0]} to {days[-1]}; tested out of sample {res['versions']['month_dte']['test_from']} to {res['versions']['month_dte']['test_to']}. One lot a trade, full costs.", "",
         "| Version | Trades | Won | Profit factor | Avg win / avg loss | Net | Without 5 best each year | Worst drawdown | Lowest account (from Rs 1 L) |",
         "|---|---|---|---|---|---|---|---|---|"]
    for v in res["versions"].values():
        L.append(f"| {v['name']} | {v.get('trades')} | {v.get('won_pct')}% | {v.get('profit_factor')} | {v.get('avg_win_to_avg_loss')} | {v.get('net')} | "
                 f"{v.get('net_without_5_best_each_year')} | {v.get('max_drawdown')} | {v.get('lowest_account_from_1L')} |")
    L += ["", "Worst drawdown by days to expiry (Rs):", "", "| Version | DTE 0 | DTE 1 | DTE 2 | DTE 3 | DTE 4 |", "|---|---|---|---|---|---|"]
    for v in res["versions"].values():
        bd = v.get("by_dte", {})
        L.append(f"| {v['name']} | " + " | ".join(f"{bd[k]['max_drawdown']} ({bd[k]['trades']} tr, net {bd[k]['net']})" if k in bd else "-" for k in "01234") + " |")
    L += ["", "Fixed rules, whole period, worst drawdown by days to expiry (Rs):", "",
          "| Rule | Trades | Won | PF | Net | Without 5 best each year | DTE 0 | DTE 1 | DTE 2 | DTE 3 | DTE 4 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for cid, v in fixed.items():
        bd = v.get("by_dte", {})
        L.append(f"| {cid} | {v['trades']} | {v['won_pct']}% | {v['profit_factor']} | {v['net']} | {v['net_without_5_best_each_year']} | "
                 + " | ".join(f"{bd[k]['max_drawdown']} (net {bd[k]['net']})" if k in bd else "-" for k in "01234") + " |")
    L += ["", "Fixed rules on each kind of day (days won / days, net Rs):", ""]
    for cid, v in fixed.items():
        L.append(f"- {cid}: " + "; ".join(f"{k} {x['won_days']}/{x['days']} {x['net']}" for k, x in v["by_day_type"].items()))
    L += ["", f"Days: {res['day_counts']}", "", "NIFTY 09:20 to 15:20 move (average size): " + json.dumps(res["nifty_0920_to_1520_abs_move_pct"])]
    (OUT / "report_combo.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    for s, v in desc.items():
        print(f"\n{s}: {v['what']}")
        for k, x in v.items():
            if k != "what":
                print(f"   {k:28s} n={x['trades']:6} avg {x['avg']:7} won {x['won_pct']:5}% PF {x['profit_factor']}")


if __name__ == "__main__":
    main()

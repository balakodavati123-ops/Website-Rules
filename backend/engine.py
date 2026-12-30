"""The paper desk, running with no page open: equities, NIFTY F&O, MCX commodities and crypto, as one team.

Each GitHub run loops for LOOP_SECONDS, re-reading real-time Upstox prices every 15 seconds (all ~2,760 NSE
equities, index options, MCX futures) and Kraken for crypto, and lets every desk open, mark and close its own paper
trades by fixed rules. Every trade lands in one shared list (docs/data/all_trades.json) with the reason it was
taken, so the page, the scoreboard and the learning loop all read the same trades. No order is ever placed.
"""
from __future__ import annotations

import json
import math
import os
import sys
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import desks as D        # noqa: E402
import intraday as I     # noqa: E402
import upstox as U       # noqa: E402
import open_fill as OF   # noqa: E402
import ledger as L       # noqa: E402
import account as A      # noqa: E402
import executor as X     # noqa: E402
import sod as SOD        # noqa: E402
import notify as N       # noqa: E402
import daily as DLY      # noqa: E402
import margin as MG         # noqa: E402
import forecast as FC       # noqa: E402
import smart_money as SM    # noqa: E402
import nifty50 as N50       # noqa: E402
import event_agent as EA    # noqa: E402
import decision as DEC       # noqa: E402
import expiry as XP         # noqa: E402
import structures as STRX    # noqa: E402
import epm as EPM           # noqa: E402
import horizons as HZ       # noqa: E402
import thesis as TH         # noqa: E402
import scalp as SC          # noqa: E402
import gateway as GW        # noqa: E402
import indstocks as IND     # noqa: E402
import company as CO        # noqa: E402
import quant as QN          # noqa: E402
import ceo_inbox as CI      # noqa: E402
import coo_phone as CP      # noqa: E402
import trade_call as TC     # noqa: E402
import audit_trail as AT    # noqa: E402
import flow_agent as FA    # noqa: E402
import price_alerts as PA     # noqa: E402
import llm as LLM           # noqa: E402
import lab as LB            # noqa: E402
import ipo as IPO           # noqa: E402
import charts_feed as CF    # noqa: E402
import news_pulse as NP     # noqa: E402
import straddle_lab as SL   # noqa: E402
import ema_vwap_live as EV  # noqa: E402
import fno_view as FV       # noqa: E402
import broker as BR         # noqa: E402
import indmoney as IM       # noqa: E402
import macro as MAC         # noqa: E402
import events as EVT        # noqa: E402
import market_why as MW      # noqa: E402
import day_exit as DX        # noqa: E402
import exit_plan as EXT      # noqa: E402
import jump as JP  # noqa: E402
import swing_desk as SWD     # noqa: E402
import order_books as OB     # noqa: E402
import option_charts as OCH  # noqa: E402
import agent_floor as AF     # noqa: E402
import quantum as QM         # noqa: E402
import qcircuit as QCC       # noqa: E402
import leg_coach as LC       # noqa: E402
import fast_call as FCALL    # noqa: E402
import trend_call as TDC     # noqa: E402
import preopen_q as PREQ     # noqa: E402
import loss_guard as LG      # noqa: E402
import overnight as OVN
import swarm as SW               # noqa: E402      # noqa: E402
import way_out as WO             # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = Path(os.environ.get("DESK_DOCS") or ROOT / "docs" / "data")
IST = D.IST
PUBLISH_EVERY = 15
IDX = {"nifty": "NSE_INDEX|Nifty 50", "banknifty": "NSE_INDEX|Nifty Bank", "vix": "NSE_INDEX|India VIX", "sensex": "BSE_INDEX|SENSEX"}
DAILY_FILES = ["world_markets", "world_news", "events_today", "results_filed", "crypto_quotes", "crypto_candles", "alerts_log", "desk_signals", "signal_ledger", "signal_lessons", "fo_ledger",
               "macro_signals", "strategies_macro", "paper_equity", "approved_strategies"]
NIFTY = IDX["nifty"]
UNDER = {"NIFTY": NIFTY, "BANKNIFTY": IDX["banknifty"]}              # the two indexes with options we trade
VIEW_NAME = {"NIFTY": "Nifty 50", "BANKNIFTY": "Bank Nifty"}
FC_NAMES = {"Nifty 50": IDX["nifty"], "Bank Nifty": IDX["banknifty"], "Sensex": IDX["sensex"]}       # the indexes we forecast


def load(name: str, default):
    f = DOCS / name
    try:
        return json.loads(f.read_text()) if f.exists() else default
    except Exception:
        return default


_RULE = [0.0, None]


def rule_now(now: datetime) -> dict:
    """Your breadth-and-flow rule as every desk sees it this minute (backend/flow_agent.py: session_read), re-read at most every 20 seconds.
    The one trade, the EMA9/VWAP desk, the setup engine and the straddle desk all take their side from this one read."""
    if _RULE[1] is None or time.time() - _RULE[0] >= 20:
        try:
            _RULE[1] = FA.session_read(load("nifty50.json", {}), load("fno_chain.json", {}), now)
        except Exception:
            _RULE[1] = {"fire": False, "direction": "NONE", "strength": "none", "state": "waiting", "missing": ["today's live data"],
                        "why": "Your rule could not be read just now: it does not fire, and no desk buys."}
        _RULE[0] = time.time()
    return _RULE[1]


def save(name: str, obj) -> None:
    (DOCS / name).write_text(json.dumps(obj, indent=1))


def unify_equity(book: dict) -> list[dict]:
    out = []
    for t in book.get("trades", []):
        d = 1 if t["side"] == "LONG" else -1
        pnl = t["pnl_rs"] if t["status"] != "OPEN" else round(d * (t["last"] - t["entry"]) * t["qty"], 2)
        out.append({"id": f"E{str(t['day']).replace('-', '')[2:]}-{t['id']}", "desk": "EQUITY", "strategy": t.get("basis", "price only").replace(" ", "_"), "label": t["label"], "symbol": t.get("symbol"), "side": t["side"],
                    "entry": t["entry"], "last": t["last"], "exit": t.get("exit", ""), "qty": t["qty"], "stop": t.get("stop"), "status": t["status"], "pnl_rs": pnl, "reason": t.get("reason", ""),
                    "why": t.get("why", ""), "day": t["day"], "opened": t["time"], "closed": t.get("closed", ""), "risk_class": "Intraday hunter", "margin_rs": t.get("margin") or round(t["entry"] * t["qty"] * 0.2),
                    "target_px": t.get("target"), "leverage": t.get("leverage"), "setup": t.get("setup")})
    return out


def OF_opens(token: str, led: list[dict]) -> dict:
    want = {r["symbol"] for r in led if r["status"] == "PENDING" and r["market"] == "NSE"}
    keys = {x["trading_symbol"]: x["instrument_key"] for x in U.instruments("NSE") if x.get("segment") == "NSE_EQ" and x.get("instrument_type") == "EQ" and x["trading_symbol"] in want}
    q = U.quotes(list(keys.values()), token)
    return {s: float((q.get(k, {}).get("ohlc") or {}).get("open") or 0) or None for s, k in keys.items()}


FOCUS_OFF = [x.strip() for x in os.environ.get("DESKS_OFF", "COMMODITY,CRYPTO").split(",") if x.strip()]     # buckets that open no new trades
CRYPTO_ON = os.environ.get("CRYPTO_DESK", "").lower() == "on"                 # the crypto desk was closed on 28 Nov 2026: no Kraken prices, trades or charts
HOL = {"day": None, "name": "", "closed": [], "open": {}, "at": 0.0}       # today's exchange holiday, from Upstox (refreshed once a day)
EXCH = {"EQUITY": "NSE", "FNO": "NFO", "COMMODITY": "MCX"}


def sessions(now: datetime) -> dict:
    """Which markets trade now: weekdays in market hours, minus exchange holidays (an exchange open only part of a holiday, as MCX's
    evening session, trades only in that window)."""
    t, wk = D.mins(now.strftime("%H:%M")), now.weekday() < 5
    hol = HOL if HOL["day"] == now.strftime("%Y-%m-%d") else {"closed": [], "open": {}}

    def open_(ex: str, ok: bool) -> bool:
        if ex in hol["open"]:
            return wk and hol["open"][ex][0] <= now.timestamp() <= hol["open"][ex][1]
        return ok and ex not in hol["closed"]
    return {"equity": open_("NSE", wk and D.mins("09:10") <= t <= D.mins("15:40")), "fno": open_("NFO", wk and D.mins("09:15") <= t <= D.mins("15:45")),     # options not expiring today trade to 15:45 (NSE, 7 Dec 2026)
            "mcx": open_("MCX", wk and D.mins("09:00") <= t <= D.mins("23:30")), "crypto": CRYPTO_ON}


def void_holiday_trades(books: list[dict], today: str, now: datetime) -> list[str]:
    """A trade booked today on an exchange that is closed (or outside its holiday window) never had a market: it was priced on the last
    session's frozen quotes. It is voided (status VOID, no profit or loss) so it cannot enter any record."""
    if HOL["day"] != today or not (HOL["closed"] or HOL["open"]):
        return []
    out = []
    for book in books:
        for t in book.get("trades", []):
            ex = EXCH.get(t.get("desk"))
            if t.get("day") != today or t.get("status") == "VOID" or not ex or ":" not in str(t.get("opened")):
                continue
            at = datetime.fromisoformat(f"{today}T{str(t['opened'])[:8]}").replace(tzinfo=IST).timestamp()
            win = HOL["open"].get(ex)
            if ex in HOL["closed"] or (win and not win[0] <= at <= win[1]):
                t.update(status="VOID", pnl_rs=0.0, closed=now.strftime("%H:%M:%S"),
                         why=f"void: {ex} was closed today ({HOL['name'] or 'exchange holiday'}); the trade was priced on the last session's frozen quotes and could never have filled")
                out.append(t["id"])
    return out


def close_stale(eq: dict, xb: dict, today: str) -> None:
    """A trade left open from an earlier day (a run was missed) is closed now at its last known price."""
    now = datetime.now(IST)
    for t in eq.get("trades", []):
        if t["status"] == "OPEN" and t["day"] != today:
            I.close_trade(t, t["last"], "carried over: closed late at the last price")
    for t in xb["trades"]:
        if t["status"] == "OPEN" and t["day"] != today and (t["desk"] in ("FNO", "COMMODITY") and t.get("horizon", "daily") in ("daily", "intraday") or t.get("strategy") == SC.STRATEGY):
            D.finish(t, t["last"], "carried over: closed late at the last price", now, t["pnl_rs"])


def _git(*a, check=True):
    import subprocess
    return subprocess.run(["git", "-c", "user.name=desk-bot", "-c", "user.email=desk-bot@users.noreply.github.com", *a], cwd=ROOT, check=check, capture_output=True, text=True)


CODE = {"sha": None, "at": 0.0, "new": False}
CODE_PATHS = ("backend/", "docs/models/", ".github/workflows/market.yml")


def new_code() -> bool:
    """Every 2 minutes: has the branch got new engine code since this run started? (Data and analyst commits do not count.) The run then
    ends cleanly and the workflow starts a fresh run on the new code, so a fix goes live without cancelling anything."""
    if not os.environ.get("GITHUB_REF_NAME") or time.time() - CODE["at"] < 120:
        return False
    CODE["at"] = time.time()
    try:
        if CODE["sha"] is None:
            CODE["sha"] = _git("rev-parse", "HEAD").stdout.strip()
        if _git("fetch", "-q", "--depth=1", "origin", os.environ["GITHUB_REF_NAME"], check=False).returncode != 0:
            return False
        head = _git("rev-parse", "FETCH_HEAD").stdout.strip()
        if not head or head == CODE["sha"]:
            return False
        changed = _git("diff", "--name-only", CODE["sha"], head, check=False).stdout.split()
        CODE["new"] = any(f.startswith(CODE_PATHS) for f in changed)
        return CODE["new"]
    except Exception:
        return False


def sync_daily() -> None:
    """Bring in what the daily job committed (new signals, world data, results) so a long live run never works from stale files."""
    br = os.environ.get("GITHUB_REF_NAME")
    if not br or not os.environ.get("GITHUB_TOKEN"):
        return
    try:
        _git("fetch", "-q", "--depth=1", "origin", br)
        for f in DAILY_FILES:
            _git("checkout", "FETCH_HEAD", "--", f"docs/data/{f}.json", check=False)
        # the paper ledger has two writers: the daily job adds new orders, this engine fills them at the open. Keep ours, add theirs.
        theirs = _git("show", "FETCH_HEAD:docs/data/paper_ledger.json", check=False)
        lf = DOCS / "paper_ledger.json"
        if theirs.returncode == 0 and lf.exists():
            mine = json.loads(lf.read_text())
            have = {r["id"] for r in mine}
            add = [r for r in json.loads(theirs.stdout) if r["id"] not in have]
            if add:
                lf.write_text(json.dumps(mine + add, indent=1))
    except Exception as e:
        print("sync failed:", str(e)[:150])


def commit_main(paths: list[str], msg: str) -> None:
    if not os.environ.get("GITHUB_REF_NAME") or not os.environ.get("GITHUB_TOKEN"):
        return
    try:
        _git("add", *paths)
        if _git("diff", "--cached", "--quiet", check=False).returncode:
            _git("commit", "-q", "-m", msg)
            for _ in range(3):
                if _git("pull", "-q", "--rebase", "-X", "theirs", check=False).returncode == 0 and _git("push", "-q", check=False).returncode == 0:
                    break
    except Exception as e:
        print("commit failed:", str(e)[:150])


def publish() -> None:
    """Push a snapshot of docs/data to the `data` branch (one fresh commit, force-pushed, so history never grows).
    The live page reads it from raw.githubusercontent.com, so it stays current while a long run is still going."""
    tok, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not (tok and repo):
        return
    import shutil
    import subprocess
    import tempfile
    d = Path(tempfile.mkdtemp())
    try:
        for f in DOCS.glob("*.json"):
            shutil.copy(f, d / f.name)
        git = lambda *a: subprocess.run(["git", "-c", "user.name=desk-bot", "-c", "user.email=desk-bot@users.noreply.github.com", *a], cwd=d, check=True, capture_output=True, text=True)
        git("init", "-q"); git("add", "-A"); git("commit", "-q", "-m", "live data")
        git("push", "-q", "-f", f"https://x-access-token:{tok}@github.com/{repo}.git", "HEAD:refs/heads/data")
    except Exception as e:
        print("publish failed:", str(e)[:200].replace(tok, "***"))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def migrate() -> None:
    """One time: trades opened before the Rs 1,00,000 account existed were sized for other pools. Shrink the open ones
    so the swing and signal books fit their slices; closed trades and their results are untouched."""
    for name, bucket, budget in (("paper_ledger.json", "swing", A.START * A.BUDGET["swing"]), ("signal_ledger.json", "signal", A.START * A.BUDGET["signal"])):
        f = DOCS / name
        if not f.exists():
            continue
        rows = json.loads(f.read_text())
        todo = [r for r in rows if r["status"] == "OPEN" and not r.get("rebased")]
        if not todo:
            continue
        val = lambda r: float(r.get("entry") or 0) * float(r.get("qty") or 0)
        total = sum(val(r) for r in rows if r["status"] == "OPEN")
        k = min(1.0, budget / total) if total else 1.0
        for r in todo:
            q0 = float(r["qty"] or 0)
            q1 = max(1, int(q0 * k)) if q0 else q0
            f_ = q1 / q0 if q0 else 1
            r["qty"] = q1
            for key in ("risk_rs", "unrealized_rs", "unreal_rs"):
                if r.get(key) not in (None, ""):
                    r[key] = round(float(r[key]) * f_, 2)
            if r.get("deploy_rs") not in (None, ""):
                r["deploy_rs"] = round(float(r["deploy_rs"]) * f_, 2)
            r["rebased"] = True
            r["note"] = (r.get("note") or "") + " Resized to fit the Rs 1,00,000 account."
        f.write_text(json.dumps(rows, indent=1))


def run() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    migrate()
    token = os.environ.get("UPSTOX_TOKEN", "").strip()
    end = time.time() + int(os.environ.get("LOOP_SECONDS", "0"))
    eq = load("live_book.json", {"day": "", "trades": [], "seen": {}, "seq": 0})
    xb = load("desk_book.json", D.new_book())
    if not xb.get("rebased"):                  # one time: positions opened before the Rs 1,00,000 account are closed at their last price, and today's desks may trade again within their limits
        nowr, todayr = datetime.now(IST), datetime.now(IST).strftime("%Y-%m-%d")
        for t in xb["trades"]:
            if t["status"] == "OPEN":
                D.finish(t, t["last"], "closed: the account was reset to Rs 1,00,000 and this position was larger than its limit", nowr, t["pnl_rs"])
        xb["seen"] = {k: v for k, v in xb["seen"].items() if not k.startswith(todayr)}
        xb["rebased"] = True
    archive = {t["id"]: t for t in load("trade_archive.json", [])}
    cst = load("company.json", {}).get("state") or CO.new_state()            # the company: tokens, the COO's requests, the CEO's decisions
    for k_, v_ in CO.new_state().items():
        cst.setdefault(k_, v_)
    clock = threading.Lock()
    paused = CO.paused_strategies(cst, {s["strategy"] for s in load("strategy_stats.json", []) if s["verdict"] == "PAUSED"}, {})
    news, status, i = {}, {"desks": CO.Desks()}, 0
    err_since: dict = {}                               # when each desk's data problem began: the COO warns only if it lasts (CO.lasting_errors)
    news_thread = None
    mcx_c: list = []
    filled, snap, series, last_slow = False, {}, load("pnl_series.json", {}), 0.0
    qs: dict = {}
    plan, eod_hist, told = load("intraday_plan.json", {}), load("eod_history.json", []), load("notified.json", {"open": [], "closed": [], "plan": "", "eod": ""})
    intra: dict = load("intraday.json", {"day": "", "s": {}})
    last_intra, key_of = 0.0, {}
    M = MG.Margin(token) if token else None
    ind_token = os.environ.get("INDSTOCKS_TOKEN", "").strip()
    ind = IND.Client(ind_token) if ind_token else None                 # INDstocks: reads only unless the gateway is switched to live on a whitelisted host
    ind_auth = IM.Auth(os.environ)                                      # your INDmoney account: pasted token, or one made daily from your authenticator secret
    imc = IND.Client("")                                                # reads your funds, positions and orders (the token is set each minute, never saved)
    master = IND.Master()
    scalp_bars: dict = {}
    headlines: dict = {}
    names_idx: dict = {}
    hl_at = [0.0]
    bars_at, bars_thread = [0.0], [None]
    ob_bars: dict = {}                                               # the ten heaviest NIFTY stocks and NIFTY: 1-minute bars, refreshed once a minute
    ob_at, ob_thread, ob_min = [0.0], [None], [""]
    ob_lvl = ["NORMAL", 0.0]                                         # the floor's watch level, and when the books were last read
    ob_state = load("order_books.json", {})
    ob_watch: dict = ob_state.get("watch") or {}                     # the expiry gamma watch: paper only
    ob_log: list = (ob_state.get("log") or []) if ob_state.get("day") == datetime.now(IST).strftime("%Y-%m-%d") else []
    chf, chf_at, chf_thread = OCH.Feed(), [0.0, 0.0], [None]             # the Charts page: real 1-minute candles of NIFTY and the options
    qdesk = {"bank": None, "min": "", "thread": None, "paper": load("quantum_paper.json", {}), "told": ""}   # the quantum desk (backend/quantum.py), once a minute
    qmodel = {**TDC.load_model(ROOT / "docs/models/trend_call.json"), "switch": TDC.load_model(ROOT / "docs/models/switch.json")}           # the Quantum desk's BUY call: the 2-hour call (backend/trend_call.py)
    qcalls = {"st": TDC.restore(load("trend_call.json", {}), datetime.now(IST).strftime("%Y-%m-%d"), qmodel), "real": None}
    qpre = {"day": None, "base": None, "R": None, "stage": None, "conf": None, "src": None, "rec": None}   # the quantum desk's pre-open plan (backend/preopen_q.py)
    fcall = {"st": FCALL.restore(load("fast_call.json", {}), datetime.now(IST).strftime("%Y-%m-%d")), "params": None, "at": 0.0, "q_at": 0.0,
          "pub": False}                                                     # the fast call (backend/fast_call.py): a break with the heaviest stocks behind it
    lc = {"at": 0.0, "book": load("positions_coach.json", {}), "rule": None}     # the position coach (backend/leg_coach.py): BUY / SELL / HOLD per leg
    ovn = {"st": load("overnight.json", {}).get("state") or {}, "model": None, "at": 0.0, "gift_at": 0.0, "thread": None}   # overnight watch (backend/overnight.py)
    sw = {"st": load("swarm.json", {}), "rec": load("swarm_record.json", {}), "at": 0.0, "qat": 0.0, "q": {}}   # the swarm (backend/swarm.py)
    lg = {"st": load("loss_guard.json", {})}                           # your daily loss STOP (backend/loss_guard.py): ₹5,000 a day
    wo = {"st": load("way_out.json", {})}                              # the way out for positions held at a loss (backend/way_out.py)

    def hold_alert(title: str) -> bool:
        """After today's STOP every BUY alert is kept off your phone (and listed on the dashboard)."""
        td_ = datetime.now(IST).strftime("%Y-%m-%d")
        if not (LG.stopped(lg["st"], td_) and LG.is_buy(title)):
            return False
        lg["st"].setdefault("held", []).append({"at": datetime.now(IST).strftime("%H:%M"), "title": str(title)[:120]})
        lg["st"]["held"] = lg["st"]["held"][-20:]
        return True
    N.HOLD = hold_alert

    def guard_desk(now, bs_: dict) -> None:
        """Today's P&L in INDmoney against your daily limit: a warning at 70%, one STOP at the limit (alerts only)."""
        au_ = load("audit_trail.json", {})
        d0_ = next((d_ for d_ in au_.get("days") or [] if d_.get("day") == now.strftime("%Y-%m-%d")), {})
        lg["st"], ps_ = LG.step(lg["st"], now, bs_, d0_.get("charges_rs"), float(os.environ.get("DAILY_LOSS_LIMIT") or LG.LIMIT_RS))
        save("loss_guard.json", lg["st"])
        for ti_, bo_, pr_, tg_ in ps_:
            N.push(ti_, bo_, pr_, tg_)
        g_ = lg["st"]
        status["desks"]["loss_guard"] = g_.get("note") or (f"today ₹{g_['pnl']:+,.0f} of a ₹{g_['limit']:,.0f} limit" +
                                                           (f"; STOPPED at {g_['stopped']}, {len(g_.get('held') or [])} BUY alerts held" if g_.get("stopped") else ""))
    gw = GW.Gateway(DOCS / "gateway.json", ind, master, {**os.environ, "EXEC_MODE": os.environ.get("GATEWAY_MODE", "dry")})   # INDmoney route: its own switch; EXEC_MODE is the Upstox order desk
    fc_try = [0.0]
    fc, fc_hist = load("forecast.json", {}), load("forecast_history.json", [])
    sm, parts = load("smart_money.json", {}), load("participants.json", {})
    hist_cache: dict = {}                                            # (index name, day) -> daily candles
    chain_cache: dict = {}                                           # (underlying, expiry) -> (time, rows)
    acct = [A.START]                                                 # account equity, for "per cent of the account" in the written thesis
    world_at = [0.0]                                                 # when world markets were last refreshed from the web
    llm_u = load("llm_usage.json", LLM.new_usage())                  # the Claude analysts and their spending, capped per 5 hours and per day
    ai, ai_lock = LLM.Desk(llm_u), threading.Lock()
    digest, review = [load("news_digest.json", {})], [load("day_review.json", {})]
    ipo_v, ipo_st, lab_v = [load("ipo.json", {})], load("ipo_state.json", {}), [load("lab.json", {})]
    charts_at, charts_thread, fut_key = [0.0], [None], [None]
    ev_ = {"day": None, "key": None}                                  # the EMA9 / VWAP book's futures contract and seed for the day
    try:
        _f = json.loads((Path(__file__).resolve().parents[1] / "quant/results/ema_vwap_filters.json").read_text())
        ev_bt = {k: {p: {m: v[p].get(m) for m in ("trades", "win_rate_pct", "expectancy_inr", "net_pnl_inr", "gross_pnl_inr", "charges_inr")} for p in ("year1", "year2", "all")} | {"per_session": v.get("per_session")}
                 for k, v in _f.items() if not k.startswith("_")}
        ev_bt["_live_rule"] = "slope 3 + 30 min"
        ev_bt["_chosen_on_year1"] = _f.get("_chosen_on_year1")
    except Exception:
        ev_bt = {}
    pulse = load("news_pulse_state.json", NP.new_state())               # the first look at every headline and filing, about once a minute
    for k_, v_ in NP.new_state().items():
        pulse.setdefault(k_, v_)
    pulse_at, pulse_thread, px_now = [0.0], [None], {}
    live_at, orders_lock = [0.0], threading.Lock()                                                    # the order desk (backend/executor.py): your approval on every order
    macro_at, macro_thread = [0.0], [None]                              # world markets, crude, the rupee, breadth, news themes: the live all-factor call
    mac = {"world": None, "daily": None, "model": MAC.load_models(ROOT / "docs" / "models"), "state": load("macro_state.json", {}), "india": {}, "last": {},
           "events": EVT.load(ROOT / "docs" / "models" / "events.json"), "study": EVT.load(ROOT / "docs" / "models" / "event_study.json"),       # big scheduled days
           "why": load("why.json", {}), "why_hist": load("why_history.json", []), "why_jolt": {}, "why_model": MW.load_model(), "why_try": 0.0, "why_nd": {}}   # the daily analyst
    inbox_at, inbox_thread = [0.0], [None]
    pal, pal_lock, pal_q = [load("alerts.json", PA.new_state())], threading.Lock(), {"at": 0.0, "q": {}}   # your price alerts (backend/price_alerts.py)
    try:                                                              # the straddle desk's trained playbook (backend/straddle_lab.py, retrained weekly)
        playbook = json.loads((ROOT / "docs" / "models" / "straddle_playbook.json").read_text())
    except Exception:
        playbook = {}
    sdl = {"day": "", "closes": list(playbook.get("closes") or []), "view": {}}
    if playbook:
        save("straddle.json", {"updated_at": datetime.now(IST).isoformat(timespec="seconds"), "today": {}, "playbook": {k: v for k, v in playbook.items() if k not in ("table", "closes")}})

    def overnight_tick(now) -> None:
        """Once a minute from 15:30 to 09:15 (a thread): NIFTY's likely opening gap from world markets and GIFT Nifty, and what the
        NIFTY options you carry overnight are likely worth at the open (backend/overnight.py). Alerts at 20:30, 06:45, 08:45 and at
        the pre-open auction. Alerts only."""
        hm_ = now.strftime("%H:%M")
        if time.time() - ovn["at"] < 60 or (ovn["thread"] and ovn["thread"].is_alive()):
            return
        ovn["at"] = time.time()

        def _work():
            try:
                st_, td_ = ovn["st"], now.strftime("%Y-%m-%d")
                hol_ = {k_ for k_, v_ in XH.items() if v_}
                if time.time() - ovn["gift_at"] >= (60 if "15:20" <= hm_ <= "15:45" else 300):      # GIFT Nifty on NSE IX
                    ovn["gift_at"] = time.time()
                    try:
                        g_ = OVN.gift_read()
                        if g_:
                            st_["gift"] = {**g_, "read": now.isoformat(timespec="seconds")}
                            r_ = st_.get("gift_ref") or {}
                            off_ = lambda h_: abs(int(h_[:2]) * 60 + int(h_[3:5]) - 930)           # minutes from 15:30
                            if OVN.trading_day(now.date(), hol_) and "15:20" <= hm_ <= "15:45" and (r_.get("day") != td_ or off_(hm_) < off_(r_.get("hm") or "15:45")):
                                st_["gift_ref"] = {"day": td_, "hm": hm_, "px": g_["px"]}       # GIFT at NIFTY's close: the night's moves are measured from it
                            elif OVN.trading_day(now.date(), hol_) and "15:45" < hm_ <= "23:59" and r_.get("day") != td_ and g_.get("close"):
                                st_["gift_ref"] = {"day": td_, "hm": "15:40", "px": g_["close"], "via": "GIFT's own 15:40 close"}     # not read at 15:30: its session close
                    except Exception as e:
                        st_["gift_err"] = str(e)[:80]
                if "09:15" <= hm_ < "15:31":
                    return
                if ovn["model"] is None:
                    ovn["model"] = OVN.load_model(ROOT / "docs/models/overnight_gap.json")
                od_ = OVN.next_open(now, hol_)
                if st_.get("open_day") != od_.isoformat():
                    st_.update(open_day=od_.isoformat(), sent={}, last_pct=None, spot=None, closes={}, legs_at=None)
                if not st_.get("spot") and token and (hm_ >= "15:31" or hm_ < "09:00"):          # NIFTY's last trade, before the pre-open auction moves it
                    lp_ = ((U.quotes([NIFTY], token) or {}).get(NIFTY) or {}).get("last_price")
                    if lp_:
                        st_["spot"] = float(lp_)
                bs_ = load("broker.json", {})
                if bs_.get("ok"):
                    st_["book"] = {"at": bs_.get("at"), "open": [{k_: r_.get(k_) for k_ in ("symbol", "kind", "strike", "expiry", "qty", "avg", "security_id", "ltp")}
                                                                 for r_ in bs_.get("open") or []]}
                book_ = st_.get("book") or {}
                sids_ = [str(r_["security_id"]) for r_ in book_.get("open") or [] if r_.get("symbol") == "NIFTY" and r_.get("security_id") and r_.get("qty")]
                miss_ = [x_ for x_ in sids_ if x_ not in (st_.get("closes") or {})]
                if miss_ and token and (hm_ >= "15:31" or hm_ < "09:00"):                         # each leg's closing price, once
                    qq_ = U.quotes(["NSE_FO|" + x_ for x_ in miss_], token) or {}
                    for k_, v_ in qq_.items():
                        if v_.get("last_price"):
                            st_.setdefault("closes", {})[str(v_.get("instrument_token") or k_).split("|")[-1]] = float(v_["last_price"])
                legs_, skip_ = OVN.legs_from(book_, st_.get("closes") or {}, od_, hol_)
                ma_ = mac.get("last") or {}
                mv_ = {r_["key"]: r_.get("chg_pct") for r_ in ma_.get("factors") or [] if r_.get("key")}
                est_ = OVN.estimate(ovn["model"], mv_, hm_)
                gr_, gl_ = st_.get("gift_ref") or {}, st_.get("gift") or {}
                gift_ = {**gl_, "pct": round((gl_["px"] / gr_["px"] - 1) * 100, 2), "ref_hm": gr_.get("hm")} if gr_.get("px") and gl_.get("px") and gr_.get("day") == (ma_.get("ref") or {}).get("day") else None
                lim_ = float(os.environ.get("DAILY_LOSS_LIMIT") or LG.LIMIT_RS)
                pub_ = {"open_day": od_.isoformat(), "at": now.isoformat(timespec="seconds"), "close_day": (ma_.get("ref") or {}).get("day"), "spot_close": st_.get("spot"),
                        "gift": gift_, "legs_skipped": skip_, "book_at": book_.get("at"), "record": (st_.get("record") or [])[-30:]}
                if est_:
                    pub_["est"] = {k_: v_ for k_, v_ in est_.items() if k_ != "errors"}
                if est_ and "es" not in est_["missing"] and legs_ and st_.get("spot"):         # S&P futures carry most of the estimate: no read without them
                    v_ = OVN.view(legs_, st_["spot"], est_, lim_)
                    pub_["view"] = v_
                    kind_ = OVN.due(st_, now, est_, od_)
                    lp_ = None
                    if not kind_ and od_ == now.date() and "09:08" <= hm_ < "09:15" and "auction" not in st_["sent"] and token:
                        lp_ = ((U.quotes([NIFTY], token) or {}).get(NIFTY) or {}).get("last_price")
                        if lp_ and abs(float(lp_) - st_["spot"]) >= 0.05:
                            kind_ = "auction"
                    if kind_ == "auction":
                        g0_ = round((float(lp_) / st_["spot"] - 1) * 100, 3)
                        ea_ = {**est_, "check": "auction", "pct": g0_, "p10": g0_, "p90": g0_, "errors": [0.0], "edge": True}
                        va_ = OVN.view(legs_, st_["spot"], ea_, lim_)
                        pub_["auction"] = {"pct": g0_, "nifty": float(lp_), "book_rs": va_["likely_rs"], "legs": va_["legs"]}
                        st_["record"] = ((st_.get("record") or []) + [{"day": od_.isoformat(), "model_pct": (st_.get("final") or {}).get("pct"),
                                                                       "gift_pct": (st_.get("final") or {}).get("gift"), "open_pct": g0_,
                                                                       "book_est_rs": (st_.get("final") or {}).get("book"), "book_open_rs": va_["likely_rs"]}])[-60:]
                        ti_, bo_, pr_, tg_ = OVN.words("auction", ea_, va_, legs_, gift_, od_, lim_)
                    elif kind_:
                        ti_, bo_, pr_, tg_ = OVN.words(kind_, est_, v_, legs_, gift_, od_, lim_)
                        st_["last_pct"] = est_["pct"]
                        if kind_ in ("final", "change"):
                            st_["final"] = {"pct": est_["pct"], "gift": (gift_ or {}).get("pct"), "book": v_["likely_rs"]}
                    if kind_:
                        st_["sent"][kind_] = hm_
                        N.push(ti_, bo_, pr_, tg_)
                    pub_["sent"] = st_["sent"]
                    status["desks"]["overnight"] = (f"open {od_.isoformat()}: NIFTY {est_['pct']:+.2f}% likely ({est_['check']} model" + ("" if est_["edge"] else ", too early to call") +
                                                    f"), your {len(legs_)} legs {v_['likely_rs']:+,.0f} at the open" + (f", GIFT {gift_['pct']:+.2f}%" if gift_ else ""))
                else:
                    status["desks"]["overnight"] = "no NIFTY options carried overnight" if not legs_ else "waiting for prices (NIFTY close or world markets)"
                ovn["st"] = st_
                save("overnight.json", {**pub_, "state": st_})
            except Exception as e:
                status["desks"]["overnight"] = f"error: {str(e)[:100]}"
        ovn["thread"] = threading.Thread(target=_work, daemon=True)
        ovn["thread"].start()

    def get_chain(under: str, expiry: str, ttl: float = 10.0):
        hit = chain_cache.get((under, expiry))
        if hit and time.time() - hit[0] < ttl:
            return hit[1]
        rows = U.option_chain(token, UNDER[under], expiry)
        chain_cache[(under, expiry)] = (time.time(), rows)
        return rows

    def lot_of(under: str, expiry: str) -> int:
        U.expiries(token, UNDER[under])
        return U.lot_size(UNDER[under], expiry)

    def world_rows() -> list[dict]:
        live, base = load("world_live.json", {"rows": []})["rows"], load("world_markets.json", [])
        asof = lambda rows: max((r.get("as_of") or "" for r in rows), default="")
        return live if live and asof(live) >= asof(base) else base

    def make_env() -> dict:
        """What every trade's written thesis may quote: today's views, option walls, institutional positions, world tone and headlines."""
        pl = plan if plan.get("day") else {}
        fii = next((p for p in (sm.get("participants") or []) if p["who"] == "FII"), None)
        news_, seen_ = list((pl.get("tone") or {}).get("notes", [])[:3]), set()
        for h in (pl.get("headlines") or []):
            k_ = str(h.get("headline", ""))[:40].lower()
            if h.get("headline") and k_ not in seen_ and len(seen_) < 3:
                seen_.add(k_)
                news_.append(f"{h['headline']} ({h.get('source', '')})")
        if pl.get("results"):
            news_.append(f"{len(pl['results'])} companies filed results or hold board meetings today.")
        views_ = fc.get("views") if fc.get("day") == datetime.now(IST).strftime("%Y-%m-%d") else {}
        return {"view": {u: (views_ or {}).get(n) for u, n in VIEW_NAME.items()}, "chain": {u: (sm.get("chains") or {}).get(u) for u in UNDER}, "tone": pl.get("tone"), "news": news_,
                "world": {r["name"]: r for r in world_rows()},
                "participants": (f"Foreign institutions hold net {fii['fut']:+,} index futures, net {fii['puts']:+,} puts and {fii['calls']:+,} calls (NSE participant data, {sm.get('day')})." if fii else None)}

    def build_forecast(now, qi: dict, opens: bool) -> None:
        """Today's view of Nifty and Bank Nifty with the reasons; rebuilt at the open once the gap is known."""
        nonlocal fc
        today_ = now.date()
        names = FC_NAMES
        for nm, k in names.items():
            if (nm, today_.isoformat()) not in hist_cache:
                hist_cache[(nm, today_.isoformat())] = FC.daily(token, k, today_)
        chains_ = {}
        for u, nm in VIEW_NAME.items():
            exps_ = [e for e in U.expiries(token, UNDER[u]) if e >= today_.isoformat()]
            chains_[nm] = {**SM.chain_stats(get_chain(u, exps_[0], 60)), "expiry": exps_[0]} if exps_ else {}
        vx = qi.get(IDX["vix"]) or {}
        vix_chg = (vx["net_change"] / (vx["last_price"] - vx["net_change"]) * 100) if vx.get("net_change") is not None and vx.get("last_price") else None
        fii = next((p for p in (sm.get("participants") or []) if p["who"] == "FII"), None)
        op = {nm: ((qi.get(k) or {}).get("ohlc") or {}).get("open") for nm, k in names.items()} if opens else {}
        views = FC.build(token, today_, {nm: hist_cache[(nm, today_.isoformat())] for nm in names}, names, plan.get("tone") or {}, vx.get("last_price"), vix_chg, chains_, fii, op,
                         [h["headline"] for h in (plan.get("headlines") or []) if h.get("headline")])
        pre = fc.get("pre") if fc.get("day") == today_.isoformat() else None
        if opens and fc.get("day") == today_.isoformat() and fc.get("stage") == 1:
            pre = {nm: {k: v[k] for k in ("bias", "score", "lo", "hi", "centre")} for nm, v in (fc.get("views") or {}).items()}
        fc = {"day": today_.isoformat(), "built_at": now.strftime("%H:%M"), "stage": 2 if opens else 1, "views": views, "pre": pre, "scored": False,
              "record": {nm: FC.hit_rate(fc_hist, nm) for nm in names}, "world_as_of": (plan.get("tone") or {}).get("as_of")}
        save("forecast.json", fc)
    if token:
        try:
            key_of = {x["trading_symbol"]: x["instrument_key"] for x in U.instruments("NSE") if x.get("segment") == "NSE_EQ" and x.get("instrument_type") == "EQ"}
        except Exception:
            pass
    via_ref = {"rows": load("viability.json", {}).get("reference", []), "day": load("viability.json", {}).get("ref_day", "")}
    world_at[0] = load("world_live.json", {"at": 0}).get("at", 0)

    def refresh_world(at) -> None:
        live = load("world_live.json", {"at": 0, "rows": []})
        every = 1800 if "05:30" <= at.strftime("%H:%M") <= "09:30" else 4 * 3600
        if at.weekday() >= 5 and live.get("rows") or time.time() - live.get("at", 0) < every:
            return
        import importlib.util as iu
        spec = iu.spec_from_file_location("make_world", ROOT / "dashboard" / "make_world.py")
        mod = iu.module_from_spec(spec)
        spec.loader.exec_module(mod)
        rows = mod.markets()
        if sum(r.get("last") is not None for r in rows) >= 8:      # a half-empty download must never replace a good one
            save("world_live.json", {"at": time.time(), "rows": rows})
            world_at[0] = time.time()

    def refresh_smart(at) -> None:
        nonlocal sm, parts
        parts = SM.history(at.date(), parts)
        save("participants.json", parts)
        dg, ch = SM.digest(parts), {}
        for u in UNDER:
            exps_ = [e for e in U.expiries(token, UNDER[u]) if e >= at.strftime("%Y-%m-%d")]
            if exps_:
                rows = get_chain(u, exps_[0], 120)
                ch[u] = {**SM.chain_stats(rows), "expiry": exps_[0], "spot": rows[0].get("underlying_spot_price") if rows else None}
        sm = {"updated_at": at.isoformat(timespec="seconds"), **dg, "chains": ch, "explain": SM.EXPLAIN, "who": SM.WHO, "summary": SM.overall(dg, ch), "flow": SM.flow(parts)}
        save("smart_money.json", sm)

    REF = [("CRUDEOIL", "Crude oil (100 barrels)"), ("CRUDEOILM", "Crude oil mini (10 barrels)"), ("NATURALGAS", "Natural gas (1,250 mmBtu)"), ("NATGASMINI", "Natural gas mini (250 mmBtu)"),
           ("GOLD", "Gold (1 kg)"), ("GOLDM", "Gold mini (100 g)"), ("GOLDPETAL", "Gold petal (1 g)"), ("SILVER", "Silver (30 kg)"), ("SILVERM", "Silver mini (5 kg)"), ("SILVERMIC", "Silver micro (1 kg)")]

    def margin_reference(at) -> None:
        """Once a day: the broker's margin for one lot of each MCX contract, against what this account's commodities limit and cash can carry."""
        if not M or via_ref["day"] == at.strftime("%Y-%m-%d"):
            return
        ins, rows = U.instruments("MCX"), []
        for pre, name in REF:
            c = sorted((x for x in ins if x.get("instrument_type") == "FUT" and x["trading_symbol"].startswith(pre + " FUT")
                        and (datetime.fromtimestamp(x["expiry"] / 1000, IST).date() - at.date()).days >= D.ROLL_DAYS), key=lambda x: x["expiry"])
            if not c:
                continue
            m = M.final([(c[0]["instrument_key"], 1, "SELL")])
            if m:
                rows.append({"name": name, "contract": c[0]["trading_symbol"], "margin": m})
        if rows:
            via_ref.update(rows=rows, day=at.strftime("%Y-%m-%d"))

    def ceo_close(tid: str, at) -> str:
        """The CEO's manual override: close one open trade now at its latest marked price (after charges)."""
        tid = str(tid).strip().split()[0] if str(tid).strip() else ""
        t = next((x for x in xb["trades"] + eq["trades"] if str(x.get("id", "")).lower() == tid.lower()), None)
        if not t:
            return f"I could not find a trade called {tid or '(none given)'} on the desks I run (intraday, scalping, F&O, commodities, crypto)."
        if t["status"] != "OPEN":
            return f"{t['label']} is already closed ({t['status']}: {t.get('why', '')})."
        why, today_ = "closed by the CEO from the dashboard", at.strftime("%Y-%m-%d")
        with clock:
            if any(x is t for x in eq["trades"]):
                I.close_trade(t, float(t.get("last") or t["entry"]), why)
                t["closed"] = at.strftime("%H:%M:%S")
            else:
                D.finish(t, float(t["last"] if t.get("last") is not None else t["entry"]), why, at, float(t.get("pnl_rs") or 0))
            cst.setdefault("ceo_blocks", {})[t["strategy"]] = today_          # no instant re-entry of the same strategy today
            paused.add(t["strategy"])
            pnl_ = float(t.get("pnl_rs") or 0)
            text = (f"Done. {t['label']} is closed at the latest marked price: {'+' if pnl_ > 0 else '−' if pnl_ < 0 else ''}Rs {abs(pnl_):,.0f} after charges"
                    + (f", and its Rs {float(t['margin_rs']):,.0f} of margin is free again" if t.get("margin_rs") else "") + f". The desk will not open another {str(t['strategy']).replace('_', ' ')} today.")
            CO.say(cst, at, f"{CO.COO['name']} (COO)", text, "decision")
        return text

    def ceo_commands(at) -> None:
        """Instructions saved on the branch (docs/ceo/commands.json) by the CEO's own Claude sessions: same commands as the inbox."""
        br = os.environ.get("GITHUB_REF_NAME") or _git("rev-parse", "--abbrev-ref", "HEAD", check=False).stdout.strip()
        if not br or _git("fetch", "-q", "--depth=1", "origin", br, check=False).returncode != 0:
            return
        r = _git("show", "FETCH_HEAD:docs/ceo/commands.json", check=False)
        try:
            cmds = json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else []
        except ValueError:
            cmds = []
        done, set_ = cst.setdefault("done_cmds", []), []
        for c in cmds:
            if not isinstance(c, dict) or not c.get("id") or c["id"] in done:
                continue
            done.append(c["id"])
            cst["done_cmds"] = done[-200:]
            if c.get("kind") == "close":
                ceo_close(c.get("arg", ""), at)
            elif c.get("kind") == "alert":
                set_.append(alert_cmd(c.get("arg", ""), at))
            else:
                with clock:
                    CO.apply(cst, {"kind": c.get("kind", "note"), "arg": c.get("arg", ""), "text": c.get("text", "")}, at)
        if set_:                                         # price alerts saved on the branch: one phone message with every answer
            N.push(f"Price alerts: {len(set_)} instruction{'s' if len(set_) > 1 else ''} done", "\n".join(set_)[:3800], 3, "bell")

    def strategy_approval(kind: str, sid: str, at) -> str:
        """Record the CEO's decision on a researched strategy. Approval means paper trading on the desk; real money needs a separate
        live approval and the execution switch (EXEC_MODE=live with its confirmation phrase)."""
        ap = load("approvals.json", {"strategies": []})
        ap["strategies"] = [x for x in ap["strategies"] if x.get("id") != sid] + [{"id": sid, "decision": "approved" if kind == "approve" else "rejected",
                                                                                   "stage": "paper" if kind == "approve" else None, "at": str(at)}]
        save("approvals.json", ap)
        return (f"Approved for paper trading: {sid}. It trades on paper first; real orders need a separate live approval."
                if kind == "approve" else f"Rejected: {sid}. It will not be traded.")

    def live_approval(kind: str, strategy: str, at) -> str:
        """Allow (or stop) a desk strategy sending orders to your account. Each order still needs its own approval."""
        ap = load("approvals.json", {"strategies": []})
        ap["live"] = [x for x in ap.get("live") or [] if x.get("strategy") != strategy] + [{"strategy": strategy, "decision": "approved" if kind == "approve" else "revoked", "at": str(at)}]
        save("approvals.json", ap)
        return (f"{strategy} may now ask to trade on your account. Every order still needs your approval, fits your wallet, and only goes out when "
                "live trading is switched on (README section 3)." if kind == "approve" else f"{strategy} can no longer send orders to your account.")

    def live_ok() -> set:
        return {x["strategy"] for x in load("approvals.json", {}).get("live") or [] if x.get("decision") == "approved"}

    def push_ticket(title: str, body: str, tid: str, urgent: bool = False) -> None:
        repo_ = os.environ.get("GITHUB_REPOSITORY", "")
        links = None
        if title.startswith("Approve order") and repo_:
            import urllib.parse as up_
            mk = lambda verb: f"https://github.com/{repo_}/issues/new?title=" + up_.quote(f"CEO {verb} ORDER {tid}") + "&body=" + up_.quote(f"{verb.title()} order ticket {tid}. Tap Submit.")
            links = [("Approve", mk("APPROVE")), ("Reject", mk("REJECT"))]
        N.push(title, body, 5 if urgent or links else 4, "rotating_light" if urgent else "moneybag", links)

    def ceo_inbox(at) -> None:
        """Instructions from the CEO (GitHub issues titled CEO ..., owner only): apply them and answer."""
        gt, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
        if not (gt and repo):
            return
        for cmd in CI.poll(gt, repo):
            if not cmd["owner"]:
                CI.reply(gt, repo, cmd["issue"], "Only the CEO (the owner of this repository) can give the company instructions.")
                continue
            if cmd["kind"] == "close":
                text = ceo_close(cmd["arg"], at)
            elif cmd["kind"] == "alert":
                text = alert_cmd(cmd["arg"], at)
            elif cmd["kind"] in ("approve", "reject") and cmd["arg"].upper().startswith("STRATEGY "):
                text = strategy_approval(cmd["kind"], cmd["arg"][9:].strip(), at)
            elif cmd["kind"] in ("approve", "reject") and cmd["arg"].upper().startswith("ORDER "):
                with orders_lock:                                        # your decision on one order ticket: nothing is sent without it
                    text = X.approve(DOCS / "live_orders.json", cmd["arg"][6:].strip(), at, cmd["kind"] == "approve")
                live_at[0] = 0.0                                         # act on it at once
            elif cmd["kind"] in ("approve", "reject") and cmd["arg"].upper().startswith("LIVE "):
                text = live_approval(cmd["kind"], cmd["arg"][5:].strip(), at)
            else:
                with clock:
                    text = CO.apply(cst, cmd, at)
            CI.reply(gt, repo, cmd["issue"], text)
            if cmd["kind"] == "alert" or (cmd["kind"] in ("approve", "reject") and cmd["arg"].upper().startswith(("STRATEGY ", "ORDER ", "LIVE "))):
                N.push((f"Price alert: {cmd['arg']}" if cmd["kind"] == "alert" else f"Done: {cmd['kind'].upper()} {cmd['arg']}")[:90], text, 2, "speech_balloon")   # the rest reach the phone through the COO's feed

    def ai_ask(kind, system, prompt, tier="read", max_tokens=None):
        with ai_lock:
            out = ai.ask(kind, system, prompt, tier, max_tokens)
            save("llm_usage.json", llm_u)
        return out

    def news_ai(at) -> None:
        """Every half hour: Claude Haiku reads the latest Indian and international headlines for the CEO and the desks."""
        gap = 9000 if ai.mode == "plan" else 1800                       # on the Claude plan: about every 2.5 hours, market days only
        if not ai.on or (digest[0].get("at") and time.time() - digest[0]["at"] < gap) or (at.weekday() >= 5 and (ai.mode == "plan" or digest[0].get("day") == at.strftime("%Y-%m-%d"))) \
                or (ai.mode == "plan" and not ("09:00" <= at.strftime("%H:%M") <= "15:30")):
            return
        wire = load("news_wire.json", [])
        heads = list(reversed(wire))[:60]
        with ai_lock:
            d = LLM.news_digest(ai, heads)
            save("llm_usage.json", llm_u)
        if d:
            digest[0] = {**d, "at": time.time(), "day": at.strftime("%Y-%m-%d"), "time": at.strftime("%d %b %H:%M"), "n": len(heads), "model": LLM.MODELS["read"]}
            save("news_digest.json", digest[0])

    def ipo_desk(at) -> None:
        """Every half hour: the IPO desk reads NSE's issues, SEBI's draft prospectuses and the news."""
        if ipo_v[0].get("at") and time.time() - ipo_v[0]["at"] < 1800:
            return
        out = IPO.build(at, ipo_st, llm=None)
        notes = ipo_st.setdefault("notes", {})
        day = at.strftime("%Y-%m-%d")
        if notes.get("day") != day:
            notes.clear()
            notes.update(day=day, n={}, tried=False)
        want = [x for x in out.get("ipos") or [] if x.get("status") in ("open", "upcoming") and x.get("name") not in notes["n"]][:6]
        if want and ai.on and not notes["tried"] and at.weekday() < 5 and at.strftime("%H:%M") >= "10:00":
            notes["tried"] = True                                       # one call a day writes the notes for every open or upcoming issue
            facts = [{k: x.get(k) for k in ("name", "board", "status", "open_date", "close_date", "price_band", "lot_size", "min_invest_rs", "issue_size_cr", "fresh_cr", "ofs_cr", "subscription")}
                     | {"verdict": (x.get("analysis") or {}).get("verdict"), "reasons": (x.get("analysis") or {}).get("reasons"), "risks": (x.get("analysis") or {}).get("risks"),
                        "headlines": [n_.get("title") for n_ in x.get("news") or []][:3]} for x in want]
            res = LLM.parse_json(ai_ask("ipo", IPO_SYSTEM, json.dumps(facts, default=str), "write"))
            if isinstance(res, dict):
                notes["n"].update({k: str(v)[:900] for k, v in (res.get("notes") or res).items() if isinstance(v, str)})
        notes["n"].update({k: v for k, v in ((ai_files[0].get("ipo_notes") or {}).get("notes") or {}).items() if k not in notes["n"]})
        for x in out.get("ipos") or []:
            if x.get("name") in notes["n"]:
                x["thesis"] = notes["n"][x["name"]]
                (x.get("analysis") or {})["method"] = "rules+claude"
        ipo_v[0] = {**out, "at": time.time()}
        save("ipo.json", ipo_v[0])
        save("ipo_state.json", ipo_st)

    ai_files = [{}]                                                  # the scheduled Claude analyst's latest round (docs/ai on the branch)

    def ai_sync(at) -> None:
        """Pick up what the scheduled Claude analyst (running in the CEO's own Claude account) saved on the branch: brief, IPO notes, review."""
        br = os.environ.get("GITHUB_REF_NAME") or _git("rev-parse", "--abbrev-ref", "HEAD", check=False).stdout.strip()
        if not br or _git("fetch", "-q", "--depth=1", "origin", br, check=False).returncode != 0:
            return
        got = {}
        for f in ("brief", "ipo_notes", "review", "signal_checks", "strategist"):
            r = _git("show", f"FETCH_HEAD:docs/ai/{f}.json", check=False)
            if r.returncode == 0 and r.stdout.strip():
                try:
                    got[f] = json.loads(r.stdout)
                except ValueError:
                    pass
        ai_files[0] = got
        b = got.get("brief") or {}
        if b.get("brief") and b.get("at", 0) > digest[0].get("at", 0):
            digest[0] = b
            save("news_digest.json", b)
        rv = got.get("review") or {}
        if rv.get("text") and rv.get("day") != review[0].get("day"):
            review[0] = {"day": rv["day"], "time": rv.get("time"), "text": rv["text"], "model": rv.get("model")}
            save("day_review.json", review[0])
        notes = (got.get("ipo_notes") or {})
        if notes.get("notes") and ipo_v[0].get("ipos"):
            for x in ipo_v[0]["ipos"]:
                if x.get("name") in notes["notes"] and not x.get("thesis"):
                    x["thesis"] = notes["notes"][x["name"]]
                    (x.get("analysis") or {})["method"] = "rules+claude"
            save("ipo.json", ipo_v[0])

    def ai_state() -> dict:
        b = (ai_files[0].get("brief") or {})
        if ai.on:
            return ai.status()
        if b.get("at"):
            return {"on": True, "mode": "scheduled", "last": b.get("time"), "next": "every hour from 09:20 to 16:20 IST on weekdays", "models": {"analyst": "Claude (your plan, scheduled)"}}
        return ai.status()

    IPO_SYSTEM = ("You are the IPO analyst of an Indian paper-trading desk. For each issue given, write a plain-English note of at most 110 words from the facts given only: "
                  "what the company raises money for if stated, what the demand so far says, the main risk, and whether one minimum lot is worth a small bet. Never invent numbers or promise returns. "
                  "Reply with one JSON object: {\"notes\": {\"<exact issue name>\": \"note\"}}.")

    def review_day(at) -> None:
        """After the close: Claude Opus writes the COO's review of the day from the real numbers."""
        today = at.strftime("%Y-%m-%d")
        if not ai.on or at.weekday() >= 5 or at.strftime("%H:%M") < "15:50" or review[0].get("day") == today:
            return
        allt = nonlocal_state.get("tick") or []
        td = [t for t in allt if t["day"] == today]
        teams_ = {}
        for t in td:
            k = CO.team_of(t) or "other"
            r = teams_.setdefault(k, {"trades": 0, "pnl_rs": 0.0, "wins": 0})
            r["trades"] += 1
            r["pnl_rs"] = round(r["pnl_rs"] + float(t.get("pnl_rs") or 0), 2)
            r["wins"] += t["status"] == "WIN"
        facts = {"day": today, "nifty_chg_pct": ((snap.get("indices") or {}).get("Nifty 50") or {}).get("chg_pct"), "teams": teams_,
                 "trades": [{k: t.get(k) for k in ("label", "strategy", "status", "pnl_rs", "why")} for t in td[:60]],
                 "lab": [{k: r.get(k) for k in ("strategy", "stage", "closed", "net_rs", "win_rate")} | {"failed": [c["name"] for c in r.get("checks", []) if c.get("ok") is False]} for r in (lab_v[0].get("strategies") or [])[:25]],
                 "forecast": (fc or {}).get("result"), "coo_notes": [n_["text"] for n_ in (load("company.json", {}).get("coo") or {}).get("notes", [])][:8]}
        with ai_lock:
            text = LLM.day_review(ai, facts)
            save("llm_usage.json", llm_u)
        if text:
            review[0] = {"day": today, "time": at.strftime("%d %b %H:%M"), "text": text, "model": LLM.MODELS["review"]}
            save("day_review.json", review[0])
            with clock:
                CO.say(cst, at, f"{CO.COO['name']} (COO)", "Today's review is written: see the Strategy lab page.", "review")

    def ai_checks(today: str) -> dict:
        c = ai_files[0].get("signal_checks") or {}
        return c.get("checks") or {} if c.get("day") == today else {}

    def swarm_tick(now, hhmm: str, today: str, rows_now: list, q_idx: dict) -> None:
        """About 93 agents, one per order book (50 stocks, the NIFTY future, 21 strikes x call and put), vote on NIFTY's next move every
        15 seconds; one row a minute is scored against NIFTY 15 minutes later (backend/swarm.py). A reading only: no alerts, no orders."""
        if not ("09:15" <= hhmm <= "15:30") or time.time() - sw["at"] < 15:
            return
        sw["at"] = time.time()
        if not fut_key[0]:
            futs_ = [x for x in U.instruments("NSE") if x.get("segment") == "NSE_FO" and x.get("instrument_type") == "FUT" and x.get("name") == "NIFTY" and x.get("expiry", 0) / 1000 > time.time()]
            fut_key[0] = min(futs_, key=lambda x: x["expiry"])["instrument_key"] if futs_ else None
        ch_ = load("fno_chain.json", {})
        crow_ = ch_.get("rows") or [] if ch_.get("day") == today else []
        keys_ = [o_["key"] for r_ in crow_ for o_ in (r_.get("ce") or {}, r_.get("pe") or {}) if o_.get("key")] + ([fut_key[0]] if fut_key[0] else [])
        if keys_ and time.time() - sw["qat"] >= 30:                      # one call for the future and every option's five-level book
            sw["qat"] = time.time()
            try:
                sw["q"] = U.quotes(keys_, token)
            except Exception as e:
                status["desks"]["swarm"] = f"option books not read: {str(e)[:60]}"
        nifty_ = (q_idx.get(IDX["nifty"]) or {}).get("last_price")
        ag_ = SW.agents_from(rows_now, sw["q"].get(fut_key[0]) if fut_key[0] else None, crow_, sw["q"], nifty_)
        sw["st"], sw["rec"] = SW.step(sw["st"], sw["rec"], now, ag_, nifty_)
        sw["st"]["card"] = SW.card(sw["rec"])
        save("swarm.json", sw["st"])
        save("swarm_record.json", sw["rec"])
        c_ = sw["st"]["card"]["swarm"]
        status["desks"]["swarm"] = (f"{sw['st'].get('n_agents', 0)} agents: {sw['st'].get('side') or '-'} ({sw['st'].get('consensus')}); "
                                    f"scored {c_['calls']} calls since {sw['st']['card'].get('since')}" + (f", {c_['hit_pct']}% right" if c_["hit_pct"] is not None else ""))

    def order_books_tick(now, hhmm: str, today: str, rows_now: list, q_idx: dict) -> None:
        """The ten heaviest NIFTY stocks: their order books and trades, read once a minute; on expiry day the paper gamma watch (backend/order_books.py)."""
        if not (ob_thread[0] and ob_thread[0].is_alive()) and time.time() - ob_at[0] >= 60:
            ob_at[0] = time.time()

            def _ob_bars():
                fresh_ = (datetime.now(IST) - timedelta(minutes=3)).strftime("%H:%M")
                for sy in sorted(OB.SYMS) + ["NIFTY"]:
                    sb_ = scalp_bars.get(sy)
                    if sb_ and sb_[-1][0] >= fresh_:                          # the scalping desk fetched it this minute: no second call
                        ob_bars[sy] = sb_
                        continue
                    k_ = IDX["nifty"] if sy == "NIFTY" else key_of.get(sy)
                    if k_:
                        try:
                            ob_bars[sy] = U.intraday(token, k_, 1)[:-1]          # finished minutes only
                        except Exception:
                            pass
            ob_thread[0] = threading.Thread(target=_ob_bars, daemon=True)
            ob_thread[0].start()
        if not ("09:15" <= hhmm <= "15:30"):
            return
        new_min = ob_min[0] != hhmm                                     # once a minute; every 15 seconds on close-watch days
        if not new_min and not (ob_lvl[0] == "CLOSE WATCH" and time.time() - ob_lvl[1] >= 15):
            return
        ob_min[0], ob_lvl[1] = hhmm, time.time()
        if ob_log and ob_log[0].get("day", today) != today:
            ob_log.clear()
        books = {r["symbol"]: [r.get("vwap"), r.get("buy_qty"), r.get("sell_qty"), r.get("bid5"), r.get("ask5")] for r in rows_now if r["symbol"] in OB.SYMS}
        nq = q_idx.get(IDX["nifty"]) or {}
        nifty = nq.get("last_price")
        nb = ob_bars.get("NIFTY") or []
        n15 = (nifty / nb[-15][4] - 1) * 100 if nifty and len(nb) >= 15 and nb[-15][4] else None
        R = OB.read(qs, books, ob_bars, n15)
        np_ = nifty - nq["net_change"] if nifty and nq.get("net_change") is not None else None
        A50 = OB.read50(rows_now, np_)                                 # all 50 order books: context, recorded every minute
        if new_min and (not ob_log or ob_log[-1]["t"] != hhmm):
            ob_log.append({"day": today, **OB.log_row(hhmm, R, nifty), **({"b50": A50.get("book"), "t50": A50.get("top5"), "bw50": A50.get("buy_w")} if A50.get("book") is not None else {})})
        chain = load("fno_chain.json", {})
        if chain.get("day") != today:
            chain = {"expiry": chain.get("expiry")}
        cpx = {o["key"]: (o.get("bid"), o.get("ask")) for r in chain.get("rows") or [] for o in (r.get("ce") or {}, r.get("pe") or {}) if o.get("key")}

        def price(key):
            if key in cpx and cpx[key][0]:
                return cpx[key]
            try:
                d_ = (U.quotes([key], token).get(key) or {}).get("depth") or {}
                b_, a_ = (d_.get("buy") or [{}])[0].get("price"), (d_.get("sell") or [{}])[0].get("price")
                return (float(b_) if b_ else None), (float(a_) if a_ else None)
            except Exception:
                return None, None
        if new_min:
            OB.watch_step(ob_watch, now, R, chain, price, int(chain.get("lot") or 65), nifty)
        floor = None
        try:                                                             # the floor: one agent per job, each read handed to the desk
            vq_ = q_idx.get(IDX["vix"]) or {}
            vix_chg = (vq_["net_change"] / (vq_["last_price"] - vq_["net_change"]) * 100) if vq_.get("last_price") and vq_.get("net_change") is not None and vq_["last_price"] != vq_["net_change"] else None
            evs_ = EVT.build(now, mac["events"], {}, [], {}, None)
            floor = AF.build(now, R, OB.HEAVY, ob_bars, chain, evs_, load("news_pulse.json", {}), load("macro.json", {}), rule_now(now),
                             load("broker.json", {}), load("audit_trail.json", {}), vix_chg, any(s_.get("do") == "BUY" for s_ in ((load("trade_call.json", {}).get("plan") or {}).get("steps") or [])))
            ob_lvl[0] = floor["level"]["level"]
        except Exception as e:
            status["desks"]["floor"] = f"error: {str(e)[:100]}"
        out = {"at": now.strftime("%H:%M:%S"), "day": today, "now": R, "all50": A50, "floor": floor, "log": ob_log, "watch": ob_watch, "summary": OB.summary(ob_watch),
               "heavyweights": [[s_, w_] for s_, w_ in OB.HEAVY], "status": "LIVE: Upstox full quotes and 1-minute candles",
               "note": "Paper only. The order-book numbers are recorded, not used: whether they add anything is unknown until enough expiry days are logged."}
        (DOCS / "order_books.json").write_text(json.dumps(out, separators=(",", ":")))
        if new_min:
            (DOCS / f"order_books_{today}.json").write_text(json.dumps({"day": today, "log": ob_log, "tickets": ob_watch.get("tickets")}, separators=(",", ":")))
        status["desks"]["order_books"] = f"{R.get('verdict')} · {R.get('n')} of 10 heavyweights read · {ob_lvl[0].lower()}" + (" · expiry watch on" if ob_watch.get("expiry_today") else "")

    def charts_tick(now) -> None:
        """Every 15 seconds, off the price loop: the last finished minute of NIFTY, the near-the-money strikes and your options (one call),
        and the earlier minutes of a few instruments not seen yet (backend/option_charts.py)."""
        if not token or now.weekday() >= 5 or (chf_thread[0] and chf_thread[0].is_alive()) or time.time() - chf_at[0] < OCH.POLL_S:
            return
        chf_at[0] = time.time()

        def _work():
            try:
                today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
                keys = chf.want(today, load("fno_chain.json", {}), OCH.yours_from(load("audit_trail.json", {}), load("broker.json", {})))
                if "09:15" <= hm <= "15:31":
                    chf.add_quotes(U.ohlc_1m(keys, token))
                frm, to = (now - timedelta(days=8)).strftime("%Y-%m-%d"), (now - timedelta(days=1)).strftime("%Y-%m-%d")
                for k in chf.to_fill()[:4]:
                    try:
                        past = U.minutes_between(token, k, frm, to)
                        tod = U.intraday(token, k, 1)[:-1] if hm >= "09:16" else []
                        chf.fill(k, past, tod)
                    except Exception:
                        chf.filled.add(k)                             # not retried today: the live minutes still arrive from the quotes
                    time.sleep(1.0)
                full = time.time() - chf_at[1] >= 60                      # the near-the-money strikes are rewritten once a minute
                if full:
                    chf_at[1] = time.time()
                only = None if full else {k for k, m in chf.meta.items() if m["src"] != "chain"}
                for name, obj in chf.files(now, only).items():
                    (DOCS / name).write_text(json.dumps(obj, separators=(",", ":")))
                status["desks"]["option_charts"] = f"{len(chf.c)} instruments charted, {sum(len(v) for v in chf.c.values())} candles"
                status["desks"]["upstox_load"] = f"{U.LOAD['last'][0]} calls in the last full minute, {U.LOAD['last'][1]} refused (too many requests)"
            except Exception as e:                                        # never stops the desks
                status["desks"]["option_charts"] = f"error: {str(e)[:100]}"
        chf_thread[0] = threading.Thread(target=_work, daemon=True)
        chf_thread[0].start()

    def preopen_rec(mode: str) -> str:
        """The pre-open plan's tested record, for its alerts."""
        if qpre["rec"] is None:
            try:
                qpre["rec"] = json.loads((ROOT / "docs/models/quantum_preopen_record.json").read_text())
            except (OSError, ValueError):
                qpre["rec"] = {}
        r_ = qpre["rec"].get(mode) or {}
        b_ = r_.get("buy_signal") or {}
        if not b_.get("n"):
            return "Record: not tested yet"
        per_ = qpre["rec"].get("period") or ["?", "?"]
        return (f"Tested {str(per_[0])[:4]}-{str(per_[1])[:4]} ({'open known' if mode == 'auction' else 'open not known'}): its BUY days "
                f"{'+' if b_['avg_rs'] >= 0 else '-'}₹{abs(b_['avg_rs']):,.0f} a day, {b_['win_pct']:.0f}% won ({b_['n']} days)")

    def preopen_tick(now, hhmm: str, today: str) -> None:
        """Before the open (backend/preopen_q.py): at 08:45 from world markets, at 09:09 from NSE's pre-open auction price, the call or put
        to buy at 09:20 with its target, stop and exit time, or no trade. Pushed to the phone; confirmed or called off at 09:20 (quantum_tick)."""
        if qpre["day"] != today:
            pub_ = load("quantum_preopen.json", {})
            same_ = pub_.get("day") == today
            qpre.update(day=today, base=None, R=pub_.get("plan") if same_ else None, stage=pub_.get("stage") if same_ else None,
                        conf=pub_.get("confirm") if same_ else None, src=pub_.get("source") if same_ else None)
        stage = "early" if hhmm < "09:09" else "auction"
        if qpre["stage"] in (stage, "auction") or (HOL["day"] == today and "NFO" in HOL["closed"]):
            return
        if qpre["base"] is None:
            d0, d1 = now.date() - timedelta(days=15), now.date() - timedelta(days=1)
            cl_ = [(r[0][:10], r[4]) for r in SL.fetch(U._get, token, NIFTY, "days/1", d0, d1, 30) if r[0][:10] < today]
            vx_ = [r[4] for r in SL.fetch(U._get, token, IDX["vix"], "days/1", d0, d1, 30) if r[0][:10] < today]
            exps = [e for e in U.expiries(token, NIFTY) if e >= today]
            if len(cl_) < 2 or not vx_ or not exps:
                return
            ex_ = exps[1] if exps[0] == today and len(exps) > 1 else exps[0]          # never an option that expires today
            qpre["base"] = {"pc": cl_[-1][1], "pm": math.log(cl_[-1][1] / cl_[-2][1]), "vix": vx_[-1], "exp": ex_, "lot": U.lot_size(NIFTY, ex_)}
        b_ = qpre["base"]
        if stage == "early":
            po_ = (mac.get("last") or {}).get("pre_open") or {}
            if po_.get("pct") is None:
                return
            open_, src_, mode_ = b_["pc"] * (1 + float(po_["pct"]) / 100), "world markets", "no_gap"
        else:
            lp_ = ((U.quotes([NIFTY], token) or {}).get(NIFTY) or {}).get("last_price")
            if lp_ and abs(float(lp_) - b_["pc"]) >= 0.05:
                open_, src_, mode_ = float(lp_), "NSE pre-open auction", "auction"
            elif hhmm < "09:14":
                return                                                    # the auction price is not in yet: look again
            elif qpre["R"]:
                qpre["stage"] = "auction"                                 # no auction price: the 08:45 plan stands
                return
            else:
                po_ = (mac.get("last") or {}).get("pre_open") or {}
                open_, src_, mode_ = b_["pc"] * (1 + float(po_.get("pct") or 0) / 100), "world markets", "no_gap"
        if qdesk["bank"] is None:
            qdesk["bank"] = QM.load_bank()
        R_ = PREQ.plan(qdesk["bank"], today, b_["pc"], open_, b_["vix"], b_["pm"], b_["exp"], b_["lot"])
        preopen_rec(mode_)
        R_ = PREQ.gate(R_, qpre["rec"], mode_)                            # a BUY only if its kind made money in the test
        rows_ = get_chain("NIFTY", b_["exp"], 60)                         # each option's instrument, for the 09:20 price
        kmap_ = {(float(r["strike_price"]), k_.upper()[:2]): ((r.get(side_) or {}).get("instrument_key"))
                 for r in rows_ or [] for side_, k_ in (("call_options", "CE"), ("put_options", "PE"))}
        for p_ in R_["plans"]:
            for g_ in p_["legs"]:
                g_["key"] = kmap_.get((float(g_["strike"]), g_["kind"]))
        qpre.update(R=R_, stage=stage, src=src_, conf=None)
        ti_, bo_ = PREQ.words(R_, src_)
        buy_ = R_["verdict"] == "BUY"
        bo_ += "\n" + preopen_rec(mode_) + ("\nAt 09:20 I confirm it at the live price, or call it off." if buy_ else "") + "\nAlert only: you place the order."
        save("quantum_preopen.json", {"day": today, "stage": stage, "source": src_, "mode": mode_, "at": hhmm, "plan": R_, "confirm": None, "record": preopen_rec(mode_)})
        if N.enabled():
            N.push(ti_, bo_, (5 if stage == "auction" else 4) if buy_ else 3, "atom_symbol")

    dx = {"st": load("day_exit.json", {})}                              # the day exit: options you bought today (backend/day_exit.py)
    swd = {"st": load("swing_state.json", {})}                          # the swing desk, on paper (backend/swing_desk.py)
    jmp = {"st": swd["st"].get("jump"), "model": JP.load_model(ROOT / "docs/models/jump.json")}   # the jump alert (backend/jump.py), kept in swing_state.json
    dx_model = DX.load_model(ROOT / "docs/models/day_exit.json")

    def turn_now(today: str) -> float | None:
        """How far NIFTY has to come back for a turn today, in points."""
        if sdl.get("day") != today:                                     # just restarted, the latest closes are not read yet: keep today's number
            old_ = (swd["st"].get("now") or {}).get("turn") if swd["st"].get("day") == today else None
            if old_:
                return old_
        cl_ = [r_[1] for r_ in sdl.get("closes") or [] if r_[0] < today]
        return DX.turn_points(TDC.day_vol(cl_), cl_[-1]) if cl_ else None

    def day_exit_pass(now, today: str, legs_: list, spot) -> None:
        """The options you bought today, on the prices just read: STOP / LOCK / TURN / TIME. Pairs, carried options and the open calls of the desks
        that send their own SELL are left to their own plans."""
        skip_ = {k_ for p_ in lc["book"].get("pairs") or [] if p_.get("status") != "DONE" and p_.get("day") == today for k_ in (p_["ce"], p_["pe"])}
        new_ = {l_["key"] for l_ in legs_ if l_.get("today") is True}    # your orders say it was bought today, whatever a desk remembers
        if lc["book"].get("day") == today:
            skip_ |= set(lc["book"].get("carried") or []) - new_
        else:                                                           # the coach has not read today yet: what it last saw is carried
            skip_ |= {l_["key"] for l_ in lc["book"].get("legs") or []} - new_
        for c_, on_ in ((TDC.running(qcalls["st"]), lambda c: not c.get("paper")), ((fcall["st"] or {}).get("active"), lambda c: not FCALL.lock_why(fcall["params"], c.get("expiry") == today))):
            if c_ and on_(c_):
                skip_.add(f"NIFTY|{c_['expiry']}|{c_['strike']}|{c_['kind']}")
        shape_ = lambda: (dx["st"].get("day"), {k_: p_.get("open") for k_, p_ in (dx["st"].get("pos") or {}).items()})        # noqa: E731
        was_ = shape_()
        dx["st"], ps_ = DX.step(dx["st"], now, legs_, spot, turn_now(today), skip_)
        for ti_, bo_, pr_, tg_ in ps_:
            N.push(ti_, bo_, pr_, tg_)
        op_ = [p_ for p_ in dx["st"]["pos"].values() if p_.get("open")]
        if op_ or ps_ or was_ != shape_():                              # a sale is saved too, or tomorrow would take it for a carried option
            save("day_exit.json", dx["st"])
        status["desks"]["day_exit"] = "; ".join(f"{p_['name']} {'SELL ' + p_['sell']['why'] if p_['sell'] else 'hold, sells at ₹' + str(p_['level'])}" for p_ in op_) or \
            f"nothing bought today is open; a turn is {dx['st'].get('turn')} NIFTY points"

    def swing_tick(now, today: str, mb_: list, L_: dict, ex_: str | None, quote, side_: int) -> None:
        swd["st"] = SWD.step(SWD.restore(swd["st"], today), now, mb_, turn_now(today), L_, ex_, quote, (lot_of("NIFTY", ex_) if ex_ else 0) or 65, QM.charges)
        held_ = [l_ for l_ in lc["book"].get("legs") or [] if l_.get("qty")] if lc["book"].get("day") == today else []
        jmp["st"], ps_ = JP.step(jmp["st"], now, mb_, JP.vol_points(turn_now(today)), side_, L_, ex_, quote, (lot_of("NIFTY", ex_) if ex_ else 0) or 65, QM.charges, held_, jmp["model"])
        for ti_, bo_, pr_, tg_ in ps_:
            if not LG.stopped(lg["st"], today) or "against your" in bo_:       # after today's STOP only a jump that hits an option you hold
                N.push(ti_, bo_, pr_, tg_)
        save("swing_state.json", {**swd["st"], "jump": jmp["st"]})
        save("swing_desk.json", {**SWD.public(swd["st"], dx_model, dx["st"]), "jump": JP.public(jmp["st"], jmp["model"])})
        n_ = swd["st"].get("now") or {}
        status["desks"]["swing"] = (f"{'UP' if n_.get('side') == 1 else 'DOWN' if n_.get('side') == -1 else 'no swing yet'}" + (f" from {n_['from']}, turns at {n_['flip']}" if n_.get("side") else "") +
                                    f"; {len(swd['st']['trades'])} paper trades closed today" + (f", {swd['st']['active']['name']} open" if swd['st'].get('active') else "") if n_ else "waiting for NIFTY's minutes")

    def trend_tick(now, today: str, bars: list, prev: float | None, rule_: dict, quote) -> None:
        """Once a minute, in the quantum thread: the 2-hour call (backend/trend_call.py), read from NIFTY's minutes and the nearest option chain
        that does not expire today. BUY and SELL alerts for the tested kind, the rest on paper. Never an order."""
        if qcalls["st"].get("day") != today:
            qcalls["st"] = TDC.restore(qcalls["st"], today, qmodel)
        ex_ = next((e_ for e_ in U.expiries(token, NIFTY) if e_ > today), None)
        L_ = TDC.legs_of(get_chain("NIFTY", ex_, 20)) if ex_ else {}
        mb_ = TDC.minutes(bars)
        cl_ = [r_[1] for r_ in sdl.get("closes") or [] if r_[0] < today]
        fresh_ = len(mb_) >= now.hour * 60 + now.minute - 559              # NIFTY's minutes at most 4 minutes old
        rd_ = TDC.read(qcalls["st"], len(mb_) - 1, mb_, L_, prev, TDC.day_vol(cl_)) if fresh_ else None
        side_ = FA.side_of(rule_.get("direction")) if rule_.get("fire") else 0
        mine_ = [l_ for l_ in lc["book"].get("legs") or [] if l_.get("qty")] if lc["book"].get("day") == today else []
        qcalls["st"], ps_ = TDC.step(qcalls["st"], now, rd_, L_, ex_, side_, quote, (lot_of("NIFTY", ex_) if ex_ else 0) or 65, qmodel, QM.charges, mine_, LG.stopped(lg["st"], today))
        for ti_, bo_, pr_, tg_ in ps_:
            N.push(ti_, bo_, pr_, tg_)
        save("trend_call.json", qcalls["st"])
        save("quantum_calls.json", TDC.public(qcalls["st"], qmodel))
        if ps_:
            fcall["pub"] = True
        if fresh_:
            try:
                swing_tick(now, today, mb_, L_, ex_, quote, side_)
            except Exception as e:
                status["desks"]["swing"] = f"error: {type(e).__name__}: {str(e)[:100]}"
        a_, f_, w_ = qcalls["st"].get("active"), qcalls["st"].get("fired") or {}, qcalls["st"].get("switch") or {}
        status["desks"]["switch"] = (f"your rule turned {'UP' if w_['side'] > 0 else 'DOWN'} at {w_['at']}: " + (f"{'paper ' if w_['call']['paper'] else ''}{w_['call']['name']} ₹{w_['call']['entry']} → ₹{w_['call'].get('exit') or w_['call'].get('now')} {w_['call']['status']}" if w_.get("call") else w_.get("why_paper") or "")
                                     if w_ else f"your rule fired first {'UP' if qcalls['st']['rule_first']['side'] > 0 else 'DOWN'} at {qcalls['st']['rule_first']['at']}; watching for a turn" if qcalls["st"].get("rule_first") else "your rule has not fired today")
        status["desks"]["two_hour_call"] = ((f"{'paper ' if a_['paper'] else ''}{a_['side']} {a_['name']} from {a_['at']}, bought ₹{a_['entry']}, now ₹{a_.get('now')}" if a_ else
                                             f"fired {f_['at']}, {len(qcalls['st']['calls'])} trades done, reads {rd_['score']:+.2f}" if f_ and rd_ else f"fired {f_['at']}" if f_ else f"reading {rd_['score']:+.2f} (fires at ±{TDC.FIRE:.2f}, {TDC.WINDOW[0]}-{TDC.WINDOW[1]})" if rd_ else "waiting for data") +
                                            (f"; missing {', '.join(rd_['missing'])}" if rd_ and rd_["missing"] else ""))

    def quantum_tick(now, hhmm: str, today: str, q_idx: dict) -> None:
        """Once a minute 09:20-15:41 (new plans to 15:25, or 15:10 on expiry day; trades out by 15:40, or 15:15 on the option's expiry day), off the price loop: every past day that looks like today so far, played forward, and the option plan
        that does best across them (backend/quantum.py), its chance of profit read again by a simulated quantum circuit (backend/qcircuit.py),
        and a plan for each NIFTY option you hold. Writes quantum.json. Paper only: it suggests, it never orders."""
        if not ("09:20" <= hhmm <= "15:41") or qdesk["min"] == hhmm or (qdesk["thread"] and qdesk["thread"].is_alive()):
            return
        qdesk["min"] = hhmm
        bars = list(ob_bars.get("NIFTY") or [])
        nq_, vq_ = dict(q_idx.get(IDX["nifty"]) or {}), dict(q_idx.get(IDX["vix"]) or {})

        def _work():
            try:
                spot = nq_.get("last_price")
                prev = spot - nq_["net_change"] if spot and nq_.get("net_change") is not None else None
                vprev = next((r[2] for r in reversed(sdl.get("closes") or []) if r[0] < today and r[2]), None)
                if not vprev and vq_.get("last_price") and vq_.get("net_change") is not None:
                    vprev = vq_["last_price"] - vq_["net_change"]
                chain = load("fno_chain.json", {})
                if chain.get("day") != today:
                    chain = {}
                cpx = {o["key"]: (o.get("bid"), o.get("ask")) for r in chain.get("rows") or [] for o in (r.get("ce") or {}, r.get("pe") or {}) if o.get("key")}

                def quote(keys):                                                  # bid and ask: the chain first, else one quote call
                    got = {k: cpx[k] for k in keys if k in cpx and cpx[k][0] and cpx[k][1]}
                    rest = [k for k in keys if k not in got]
                    if rest:
                        for k, v in (U.quotes(rest, token) or {}).items():
                            d_ = v.get("depth") or {}
                            got[k] = ((d_.get("buy") or [{}])[0].get("price"), (d_.get("sell") or [{}])[0].get("price"))
                        for k in rest:                                            # Upstox may answer under another spelling of the key
                            if k not in got:
                                v = next((x for kk, x in got.items() if kk.split("|")[-1] == k.split("|")[-1]), None)
                                if v:
                                    got[k] = v
                    return got
                rlq_ = rule_now(now)
                done_ = (now - timedelta(minutes=1)).strftime("%H:%M")            # the last finished minute
                if token and (not bars or bars[-1][0] < done_) and hhmm <= "15:31":
                    try:                                                        # NIFTY's minutes, fresh: the call is read on the minute, not two or three late
                        bars[:] = U.intraday(token, IDX["nifty"], 1)[:-1] or bars
                    except Exception:
                        pass
                try:                                                            # the BUY call first: a fault in the picture below never stops it
                    trend_tick(now, today, bars, prev, rlq_, quote)
                except Exception as e:
                    status["desks"]["two_hour_call"] = f"error: {type(e).__name__}: {str(e)[:100]}"
                if qdesk["bank"] is None:
                    qdesk["bank"] = QM.load_bank()
                held = []
                lvl = {l_["key"]: {"up": l_.get("level_up"), "down": l_.get("level_down")} for l_ in (lc["book"].get("legs") or []) if lc["book"].get("day") == today}
                for r_ in load("broker.json", {}).get("open") or []:                 # your NIFTY options in INDmoney: hold with a plan, or sell
                    if r_.get("symbol") != "NIFTY" or r_.get("kind") not in ("CE", "PE") or not r_.get("security_id") or not r_.get("expiry"):
                        continue
                    k_ = "NSE_FO|" + str(r_["security_id"])
                    b_, a_ = cpx.get(k_, (None, None))
                    if not (b_ and a_):
                        d_ = ((U.quotes([k_], token).get(k_) or {}).get("depth") or {})
                        b_, a_ = (d_.get("buy") or [{}])[0].get("price"), (d_.get("sell") or [{}])[0].get("price")
                    if b_ and a_:
                        lv_ = lvl.get(f"NIFTY|{r_['expiry']}|{int(float(r_.get('strike') or 0))}|{r_['kind']}") or {}
                        held.append({"name": f"{float(r_.get('strike') or 0):.0f} {r_['kind']}", "strike": float(r_.get("strike") or 0), "kind": r_["kind"],
                                     "bid": float(b_), "ask": float(a_), "expiry": r_["expiry"], "paid": r_.get("avg"), "levels": lv_})
                out = QM.snapshot(qdesk["bank"], today, bars, spot, vq_.get("last_price"), vprev, prev, (nq_.get("ohlc") or {}).get("open"), chain, held,
                                  QCC.p_profit if os.environ.get("QUANTUM_CIRCUIT") == "1" else None)   # Qiskit in this thread crashed the engine (15 Dec)

                hm_ = int(hhmm[:2]) * 60 + int(hhmm[3:]) - 556                   # the last finished minute
                QM.paper_step(qdesk["paper"], today, hm_, out, spot, quote, int(chain.get("lot") or 65))
                save("quantum_paper.json", qdesk["paper"])
                out["paper"] = {"ticket": qdesk["paper"].get("ticket"), "record": QM.paper_summary(qdesk["paper"]), "last": (qdesk["paper"].get("record") or [])[-10:]}
                if qcalls.get("real") is None:                                  # its record on REAL option prices (quant/run_quantum_real.py)
                    try:
                        qcalls["real"] = json.loads((ROOT / "docs/models/quantum_real_record.json").read_text())
                    except (OSError, ValueError):
                        qcalls["real"] = {}
                lk_ = QM.lock_why(qcalls["real"])
                if lk_ and out.get("ok"):                                       # the look-alike days draw the range; the BUY is the 2-hour call's (trend_tick)
                    if out.get("verdict") == "BUY":
                        out["best"] = f"Model says {out['plans'][0]['name']}, but BUY calls are off: {lk_}."
                    out.update(locked=lk_, verdict="WAIT")
                (DOCS / "quantum.json").write_text(json.dumps(out, separators=(",", ":"), default=str))
                rsq_ = FA.side_of(rlq_.get("direction") if rlq_.get("fire") else rlq_.get("lean"))
                if qpre["day"] == today and qpre["R"] and qpre["conf"] is None and spot:     # 09:20: was the pre-open map right? It never buys:
                    _, qpre["conf"] = PREQ.confirm(qpre["R"], spot, rsq_)                      # its tested BUY days lost (PREQ.gate)
                    pub0_ = load("quantum_preopen.json", {})
                    if pub0_.get("day") == today:
                        save("quantum_preopen.json", {**pub0_, "confirm": qpre["conf"], "confirm_at": hhmm})
                c_ = out.get("circuit") or {}
                status["desks"]["quantum"] = (f"{out['verdict']} · {out['best'][:80]} · {out['days_used']} past days" + (f" · circuit {c_['p']:.0%} vs count {c_['exact']:.0%}" if c_ else "")) if out.get("ok") else out.get("why")
            except Exception as e:                                        # never stops the desks
                status["desks"]["quantum"] = f"error: {str(e)[:100]}"
        qdesk["thread"] = threading.Thread(target=_work, daemon=True)
        qdesk["thread"].start()

    def fast_tick(now, hhmm: str, today: str, q_idx: dict, rows_now: list) -> None:
        """Every pass (about 5 seconds): NIFTY breaking its range with the heaviest stocks behind it gives one clear phone alert with the trade,
        then one SELL alert at its target, stop or time (backend/fast_call.py). Paper-tracked; alerts only."""
        if not ("09:15" <= hhmm <= "15:20"):
            return
        if fcall["params"] is None:
            fcall["params"] = FCALL.load_params(ROOT / "docs/models/fast_call.json")
        nifty_ = (q_idx.get(IDX["nifty"]) or {}).get("last_price")
        rs_ = {r_["symbol"]: r_ for r_ in rows_now if r_.get("symbol") in OB.SYMS}
        stocks_ = {s_: (r_.get("price"), r_.get("volume")) for s_, r_ in rs_.items()}
        books_ = {s_: (r_.get("bid5"), r_.get("ask5")) for s_, r_ in rs_.items()}
        chain_ = load("fno_chain.json", {})
        if chain_.get("day") != today:
            chain_ = {}
        exp_today = chain_.get("expiry") == today
        rl_ = rule_now(now)
        sd_ = FA.side_of(rl_.get("direction") if rl_.get("fire") else rl_.get("lean"))
        rd_ = "CALL" if sd_ > 0 else "PUT" if sd_ < 0 else "NONE"

        def q_(key):
            if time.time() - fcall["q_at"] < 8:
                return None, None, None
            fcall["q_at"] = time.time()
            try:
                v_ = U.quotes([key], token).get(key) or {}
            except Exception:
                return None, None, None
            d_ = v_.get("depth") or {}
            return (d_.get("buy") or [{}])[0].get("price"), (d_.get("sell") or [{}])[0].get("price"), v_.get("last_price")
        fcall["st"], pushes_ = FCALL.tick(fcall["st"], now, nifty_, stocks_, OB.HEAVY, ob_bars, chain_, rd_, fcall["params"], exp_today, q_, books_)
        if not FCALL.lock_why(fcall["params"], exp_today):               # paper only while its tested record is a loss
            for ti_, bo_, pr_, tg_ in pushes_:
                N.push(ti_, bo_, pr_, tg_)
        if pushes_ or time.time() - fcall["at"] >= 10:
            pub_ = FCALL.public(fcall["st"], fcall["params"], exp_today)
            save("fast_call.json", pub_)
            fcall["at"] = time.time()
            fcall["pub"] = fcall["pub"] or bool(pushes_)
            a_, sn_ = pub_["active"], pub_.get("seen") or {}
            status["desks"]["fast_call"] = (f"OPEN {a_['side']}: {a_['name']} bought ₹{a_['entry']} at {a_['at']}, target ₹{a_['target']}, stop ₹{a_['stop']}"
                                            if a_ else f"{len(pub_['calls'])} calls today, paper ₹{pub_['today_rs']:+,.0f}" +
                                            (f"; last break {sn_.get('side')} at {sn_.get('at')}: {'called' if sn_.get('fired') else sn_.get('why')}" if sn_ else ""))

    def coach_tick(now, hhmm: str, today: str, q_idx: dict) -> None:
        """Every 15 seconds while the market is open: a BUY / SELL / HOLD for each NIFTY option you hold, a straddle or strangle run as one
        trade (backend/leg_coach.py), pushed to your phone when it changes. Alerts only: never an order."""
        if not token or not ("09:15" <= hhmm <= "15:31") or time.time() - lc["at"] < 15:
            return
        lc["at"] = time.time()
        bs_ = load("broker.json", {})
        if not bs_.get("ok"):
            return
        op_, _ = LC.legs_from(bs_)
        if not op_ and wo["st"].get("on"):                              # sold: the way-out watch ends
            wo["st"], _ = WO.step(wo["st"], now, [], None)
            save("way_out.json", wo["st"])
        if not op_ and any(p_.get("open") for p_ in (dx["st"].get("pos") or {}).values()):
            day_exit_pass(now, today, [], None)                         # all sold: the day exit closes its book
        if not op_ and not lc["book"].get("legs") and not any(p_.get("status") != "DONE" for p_ in lc["book"].get("pairs") or []):
            return                                                      # all sold: one more pass empties the list
        if lc["rule"] is None:
            lc["rule"] = LC.load_rule(ROOT / "docs/models/leg_rule.json")
        ks_ = ["NSE_FO|" + str(l_["sid"]) for l_ in op_ if l_.get("sid")]
        qq_ = U.quotes(ks_, token) if ks_ else {}
        quotes = {}
        for l_ in op_:
            v_ = qq_.get("NSE_FO|" + str(l_.get("sid"))) or {}
            d_ = v_.get("depth") or {}
            quotes[l_["key"]] = ((d_.get("buy") or [{}])[0].get("price"), (d_.get("sell") or [{}])[0].get("price"), v_.get("last_price"))
        qj_ = load("quantum.json", {})
        eye_ = LC.eye(load("order_books.json", {}), qj_, load("fno_chain.json", {}), (q_idx.get(IDX["nifty"]) or {}).get("last_price"), today)
        try:
            day_exit_pass(now, today, [{**{x_: l_[x_] for x_ in ("key", "name", "kind", "qty", "avg", "today", "bought")}, "px": quotes[l_["key"]][0] or quotes[l_["key"]][2]} for l_ in op_],
                          (q_idx.get(IDX["nifty"]) or {}).get("last_price"))
        except Exception as e_:
            status["desks"]["day_exit"] = f"error: {type(e_).__name__}: {str(e_)[:80]}"
        adv_ = {p_["key"]: p_.get("advice") for p_ in DX.overlay(load("exit_plan.json", {}), dx["st"], today).get("positions") or []}
        qa_ = TDC.running(qcalls["st"])
        if qa_ and not qa_.get("paper"):                                # a paper-only call sends no SELL: your own plan speaks
            adv_[f"NIFTY|{qa_['expiry']}|{qa_['strike']}|{qa_['kind']}"] = {"action": "HOLD", "why": "quantum call: " + (f"SELL at ₹{qa_['target']:.2f} (target) or " if qa_.get("target") else "SELL ") + (f"₹{qa_['stop']:.2f} (stop), " if qa_.get("stop") else "") + f"by {qa_['until']}"}
        fa_ = (fcall["st"] or {}).get("active")
        if fa_ and not FCALL.lock_why(fcall["params"], fa_.get("expiry") == now.strftime("%Y-%m-%d")):
            adv_[f"NIFTY|{fa_['expiry']}|{fa_['strike']}|{fa_['kind']}"] = {"action": "HOLD", "why": f"fast call: SELL at ₹{fa_['target']:.2f} (target) or ₹{fa_['stop']:.2f} (stop), by {fa_['until']}"}
        tc_, wrong_ = load("trade_call.json", {}), {}                   # the one trade says SELL for a leg against your rule or the 2-hour call: say it here too
        if tc_.get("day") == today and (now - datetime.fromisoformat(tc_["at"])).total_seconds() < 300:
            wrong_ = {f"NIFTY|{s_['expiry']}|{int(s_['strike'])}|{s_['kind']}": s_["why"] for s_ in (tc_.get("plan") or {}).get("steps") or []
                      if s_.get("do") == "SELL" and not s_.get("on_stop") and not s_.get("on_coach") and s_.get("expiry")}
        book_, pushes_ = LC.step(now, bs_, quotes, lc["book"], lc["rule"], eye_, qj_, adv_, wrong_)
        fl_ = [{"key": l_["key"], "name": l_["name"], "qty": l_["qty"], "avg": l_["avg"], "px": (quotes.get(l_["key"]) or (None, None, None))[0] or
                (quotes.get(l_["key"]) or (None, None, None))[2]} for l_ in op_]
        lg["st"], lp_ = LG.fast(lg["st"], now, fl_)                    # your recovery on live prices: BACK NEAR COST / LOCK IT
        try:                                                            # the way out for positions held at a loss (backend/way_out.py)
            wl_ = [{"key": l_["key"], "name": l_["name"], "qty": l_["qty"], "avg": l_["avg"], "bid": (quotes.get(l_["key"]) or (None,) * 3)[0],
                    "ask": (quotes.get(l_["key"]) or (None,) * 3)[1], "ltp": (quotes.get(l_["key"]) or (None,) * 3)[2]} for l_ in op_]
            wo["st"], wp_ = WO.step(wo["st"], now, wl_, (q_idx.get(IDX["nifty"]) or {}).get("last_price"), {d_ for d_, c_ in XH.items() if c_})
            save("way_out.json", wo["st"])
            lp_ = lp_ + wp_
            w_ = wo["st"]
            status["desks"]["way_out"] = (f"watching {len(w_.get('legs') or [])} legs, ₹{w_['pnl']:+,.0f} after charges, final call {w_.get('final_day')} 14:30"
                                          if w_.get("on") else f"off (book ₹{w_.get('pnl') or 0:+,.0f}; starts at -₹{WO.DEEP_RS:,.0f})")
        except Exception as e_:
            status["desks"]["way_out"] = f"error: {type(e_).__name__}: {str(e_)[:80]}"
        if lp_ or lg["st"].get("fast"):
            save("loss_guard.json", lg["st"])
        pushes_ += lp_
        ch_ = LC.churn(bs_, now, book_.setdefault("sent", {}))
        if ch_:
            pushes_.append(ch_)
        lc["book"] = book_
        save("positions_coach.json", book_)
        for ti_, bo_, pr_, tg_ in pushes_:
            N.push(ti_, bo_, pr_, tg_)
        status["desks"]["coach"] = f"{len(book_.get('legs') or [])} legs, {sum(p_.get('status') != 'DONE' for p_ in book_.get('pairs') or [])} pairs: " + \
            ", ".join(f"{l_['action']} {l_['name']}" for l_ in book_.get("legs") or []) + f"; {len(pushes_)} alerts at {hhmm}"

    def pulse_scan(now) -> None:
        """Every headline and NSE filing, scored for emotion and matched to one company; handed to the intraday hunters."""
        try:
            today = now.strftime("%Y-%m-%d")
            if not names_idx and U._cache.get("NSE"):
                names_idx.update(I.name_index(U.instruments("NSE")))
            fil = []
            try:
                sys.path.insert(0, str(ROOT))
                from trading_team.spike_watch import fetch_feed, trigger_of
                for a in fetch_feed():
                    lab = trigger_of({"desc": a["desc"], "text": a["text"]})
                    tn = "negative" if lab in I.NEG else "positive" if lab in I.POS else None
                    if tn:
                        fil.append({"symbol": a["symbol"], "desc": a["desc"][:140], "ts": a["time"].timestamp(), "tone": tn, "link": a.get("file", "")})
            except Exception:
                pass
            new = NP.scan(pulse, names_idx, now, filings=fil)                # network reads: never inside the clock lock
            tr_ = {t["symbol"] for t in list(eq.get("trades") or []) if t.get("setup") == "news"}
            NP.track(pulse, dict(px_now), tr_, dict((eq.get("diag") or {}).get("skipped") or {}), ai_checks(today))
            sig = list(reversed(pulse["signals"]))
            hour = [x for x in sig if now.timestamp() - x["ts"] <= 3600]
            lags = sorted(x["lag_s"] for x in sig[:40] if x.get("lag_s") is not None and x["lag_s"] >= 0)
            save("news_pulse.json", {"updated_at": now.isoformat(timespec="seconds"), "scans": pulse["scans"], "feeds": pulse["feeds"], "signals": sig[:80],
                                     "stats": {"last_hour": len(hour), "positive": sum(x["tone"] == "positive" for x in hour), "negative": sum(x["tone"] == "negative" for x in hour),
                                               "today": len(sig), "median_lag_min": round(lags[len(lags) // 2] / 60, 1) if lags else None, "new_this_scan": len(new)}})
            save("news_pulse_state.json", {**pulse, "seen": dict(list(pulse["seen"].items())[-4000:])})
            status["desks"]["news_pulse"] = f"{len(new)} new signal(s); {len(hour)} in the last hour from {sum(1 for f_ in pulse['feeds'].values() if f_.get('ok'))} feeds"
        except Exception as e:
            status["desks"]["news_pulse"] = f"error: {str(e)[:100]}"

    rs_cache = {"m": 0.0, "v": {}}

    def research_summary() -> dict:
        """The strategy lab's last backtest run (docs/data/research.json, rebuilt after every close), without the big tables."""
        f = DOCS / "research.json"
        try:
            m = f.stat().st_mtime
            if m != rs_cache["m"]:
                r = json.loads(f.read_text())
                rs_cache.update(m=m, v={k: r.get(k) for k in ("generatedAt", "agents", "targets", "families")} | {"swing": {k: v for k, v in (r.get("swing") or {}).items() if k != "top"}})
        except Exception:
            pass
        return rs_cache["v"]

    def why_desk(now, out: dict) -> None:
        """The daily analyst (backend/market_why.py): 08:50 before-the-open note, jolt alerts in market hours, 15:40 why NIFTY moved."""
        today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
        if now.weekday() >= 5 or (HOL["day"] == today and "NSE" in HOL["closed"]):
            return
        w, model = mac["why"], mac["why_model"]
        if (w.get("brief") or {}).get("day") != today and "08:50" <= hm < "15:40":
            nd = mac["why_nd"]
            if nd.get("day") != today and token:
                nd.update(day=today, rows=hist_cache.get(("Nifty 50", today)) or FC.daily(token, NIFTY, now.date()))
            sm_ = load("smart_money.json", {})
            fii_ = next((p_ for p_ in sm_.get("participants") or [] if p_.get("who") == "FII"), {})
            closes_ = (mac["daily"] or {}).get("closes") or {}
            vx_ = closes_.get("^INDIAVIX") or {}
            vk_ = sorted(k_ for k_ in vx_ if k_ < today)
            vix_ = vx_[vk_[-1]] if vk_ else (out.get("vix") or {}).get("prev")
            fv_ = ((fc.get("views") or {}).get("Nifty 50")) if fc.get("day") == today else None
            br_ = MW.brief(now, closes_, nd.get("rows") or [], fii_.get("series_fut"), vix_, model, out.get("events"), fv_,
                           ((mac.get("dec") or {}).get("expiry") or {}).get("next_expiry"))
            w.clear()
            w.update({"day": today, "brief": br_, "review": None, "jolts": [], "stats": MW.ledger_stats(mac["why_hist"], model)})
            save("why.json", w)
            if hm <= "09:30":
                N.push(*MW.brief_text(br_), 3, "crystal_ball")
        q_ = mac["india"].get("nifty") or {}
        if "09:15" <= hm <= "15:30" and q_.get("last"):
            nf_ = MW.news_items(today, load("news_wire.json", []), load("news_feed.json", []))
            bk_ = mac["india"].get("banknifty") or out.get("banknifty") or {}
            a_ = MW.jolt(mac["why_jolt"], now, q_["last"], q_.get("prev"), nf_, (out.get("india") or {}).get("heavy"), out.get("factors"),
                         ((bk_["last"] / bk_["prev"] - 1) * 100) if bk_.get("last") and bk_.get("prev") else None)
            if a_:
                w.setdefault("jolts", []).append(a_)
                save("why.json", w)
                N.push(*MW.jolt_text(a_), 4, "zap")
        if hm >= "15:40" and hm <= "18:00" and (w.get("review") or {}).get("day") != today and token and time.time() - mac["why_try"] > 120:
            mac["why_try"] = time.time()
            bars_ = [b_ for b_ in U.intraday(token, NIFTY, 1) if "09:15" <= b_[0] <= "15:29"]
            if len(bars_) >= 300:
                nf_ = MW.news_items(today, load("news_wire.json", []), load("news_feed.json", []))
                br_ = w.get("brief") if (w.get("brief") or {}).get("day") == today else None
                rv_ = MW.review(now, bars_, (mac["india"].get("nifty") or {}).get("prev"), br_, out, load("nifty50.json", {}), load("smart_money.json", {}),
                                nf_, fc.get("result") if fc.get("day") == today else None, w.get("jolts"), model)
                mac["why_hist"] = MW.ledger_add(mac["why_hist"], br_, rv_)
                save("why_history.json", mac["why_hist"])
                w.update({"day": today, "review": rv_, "stats": MW.ledger_stats(mac["why_hist"], model)})
                save("why.json", w)
                N.push(*MW.review_text(rv_), 3, "mag")

    def macro_scan(now) -> None:
        """What is moving NIFTY and Sensex now (backend/macro.py): world prices about every two minutes, the call and reasons every minute."""
        try:
            wk, hm = now.weekday() < 5, now.strftime("%H:%M")
            busy = wk and "06:00" <= hm <= "16:00"
            w = mac["world"]
            if not w or time.time() - w["at"] >= (110 if busy else 900):
                w2 = MAC.fetch_world()
                if len(w2["series"]) >= 8 or not w:                      # a half-empty download never replaces a good one
                    mac["world"] = w2
            d = mac["daily"]
            if not d or time.time() - d["at"] >= (1800 if wk and "05:00" <= hm <= "09:15" else 3 * 3600):
                d2 = MAC.fetch_daily()
                if len(d2["closes"]) >= 6 or not d:
                    mac["daily"] = d2
            model, intr = mac["model"]
            ind_ = dict(mac["india"])
            nf_ = load("news_feed.json", [])
            out = MAC.build(now, mac["world"], mac["daily"], ind_, nf_, model, intr, mac["state"])
            try:                                                             # big scheduled days: countdown, result headlines, reaction
                evs = EVT.build(now, mac["events"], mac["state"].setdefault("events", {}), nf_, ind_, mac["study"])
                out["events"] = evs
                out["call"] = EVT.adjust_call(out.get("call"), mac["events"], now)
                td_ = [e for e in evs if e["status"] in ("today", "just out") or (e["status"] == "out" and e["hits_day"] == now.date().isoformat())]
                soon_ = [e for e in evs if e["status"] == "upcoming" and (datetime.fromisoformat(e["at"]).date() - now.date()).days <= 3]
                extra = [f"Big day today: {e['title']} ({e['when_text']}). Expected: {e['expected'].split('. ')[0]}." for e in td_[:2]] + \
                        [f"Coming up {e['when_text']}: {e['title']}." for e in soon_[:2]]
                out["reasons"] = (out.get("reasons") or [])[:1] + extra + (out.get("reasons") or [])[1:]
                if 6 <= now.hour <= 23:
                    for ti_, bo_ in EVT.alerts(evs, mac["events"], mac["state"]["events"], now)[:3]:
                        N.push(ti_, bo_, 4, "calendar")
            except Exception as e:
                status["desks"]["events"] = f"error: {str(e)[:100]}"
            mac["last"] = out
            save("macro.json", out)
            try:                                                             # the 50 stocks inside NIFTY: heatmap, sectors, drivers, news, futures volume
                if "prof" not in mac:
                    pf_ = ROOT / "docs/models/volume_profile.json"
                    mac["prof"] = json.loads(pf_.read_text()).get("share", {}) if pf_.exists() else {}
                n50_ = N50.build(now, ind_.get("qs") or {}, (ind_.get("nifty") or {}).get("prev"), load("news_wire.json", []) + load("news_feed.json", []),
                                 out.get("factors") or [], out.get("themes") or [], ev_.get("bars") if ev_.get("day") == now.strftime("%Y-%m-%d") else None, mac["prof"])
                if n50_.get("stocks"):
                    for x_ in n50_["stocks"]:                                # keys for the dashboard's own live feed (docs/live.js): every stock ticks
                        x_["key"], x_["w0"] = key_of.get(x_["sym"]), N50.WEIGHT.get(x_["sym"])
                    n50_["nifty_prev"], n50_["fut_key"] = (ind_.get("nifty") or {}).get("prev"), fut_key[0]
                    save("nifty50.json", n50_)
            except Exception as e:
                status["desks"]["nifty50"] = f"error: {str(e)[:100]}"
            try:                                                             # the daily analyst: why NIFTY moves, before and after
                why_desk(now, out)
                status["desks"]["why"] = f"brief {((mac['why'].get('brief') or {}).get('at')) or '-'}, {len(mac['why'].get('jolts') or [])} jolts, review {((mac['why'].get('review') or {}).get('at')) or '-'}"
            except Exception as e:
                status["desks"]["why"] = f"error: {str(e)[:100]}"
            try:                                                             # event agent: headline -> playbook -> price confirmation -> instant alert
                if "ev_state" not in mac:
                    mac["ev_state"] = load("event_signals.json", {})
                for sg_ in EA.step(now, load("news_feed.json", []) + load("news_wire.json", []), ind_.get("qs") or {}, mac["ev_state"]):
                    ti_, bo_ = EA.text(sg_)
                    N.push(ti_, bo_, 5, "rotating_light")
                save("event_signals.json", mac["ev_state"])
            except Exception as e:
                status["desks"]["event_agent"] = f"error: {str(e)[:100]}"
            try:                                                             # decision engine: 1,000-path session map, layered setups, JSON payloads
                if "dec" not in mac:
                    mac["dec"] = load("decisions.json", {})
                td_, qn_, ch_ = now.strftime("%Y-%m-%d"), (mac["india"].get("nifty") or {}), load("fno_chain.json", {})
                live_ch_ = ch_ if ch_.get("day") == td_ else {}
                ctx_ = {"S": qn_.get("last"), "prev": qn_.get("prev"), "hi": qn_.get("high"), "lo": qn_.get("low"), "iv": (live_ch_.get("epm") or {}).get("atm_iv") or (ch_.get("epm") or {}).get("atm_iv"),
                        "bars": ev_.get("bars") if ev_.get("day") == td_ else [], "quote": ev_.get("q") if ev_.get("day") == td_ else None,
                        "call": out.get("call"), "caution": out.get("caution"), "tone": out.get("news_tone"), "implied": (out.get("implied") or {}).get("nifty_pts"),
                        "event_today": any(e_.get("status") == "today" for e_ in (out.get("events") or [])), "ev_signals": (mac.get("ev_state") or {}).get("signals"),
                        "chain": live_ch_, "lot": ch_.get("lot") or 65, "rule": rule_now(now) if FA.RULE_LEADS else None}
                bp_ = nonlocal_state.get("ind_bp")                               # capital: your live INDmoney F&O buying power, else DESK_CAPITAL, else 25,000
                ctx_["capital"], ctx_["capital_source"] = ((float(bp_), "INDmoney buying power") if bp_ else
                                                           (float(os.environ.get("DESK_CAPITAL") or 25000.0), "DESK_CAPITAL" if os.environ.get("DESK_CAPITAL") else "default"))
                if "val" not in mac or time.time() - mac["val"][0] > 3600:              # the 4-check gate, refreshed hourly from the lab's results
                    bo_ = ROOT / "quant/results/breakout.json"
                    mac["val"] = (time.time(), STRX.validation(load("research.json", {}), json.loads(bo_.read_text()) if bo_.exists() else {}))
                ctx_["validation"] = mac["val"][1]
                for p_ in DEC.step(now, ctx_, mac["dec"]):
                    ss_ = p_.get("strategy_structure") or {}
                    ss_ = ss_ if isinstance(ss_, dict) else {"name": ss_}
                    ti_ = (f"{p_['type'].upper()} {p_.get('directional_bias', '')}: {ss_.get('name', '')} x{p_.get('recommended_lots', 0)} lot - debit Rs {p_.get('total_net_debit_rs', '')}, "
                           f"target {(p_.get('expected_target_exit') or {}).get('structure_value', '')}, stop {(p_.get('downside_stop_loss') or {}).get('structure_value', '')} [{ss_.get('status', 'PAPER ONLY')}]"
                           if p_["type"] in ("setup", "breakout") else f"PROFIT ZONE: {ss_.get('name', '')} - stop moved to cost {p_.get('stop_moved_to', '')}" if p_["type"] == "profit_zone"
                           else f"PRE-MARKET {p_.get('directional_bias')}: gap {p_.get('expected_gap_pts')} pts" + (" (EXTREME)" if p_.get("extreme_gap") else ""))
                    N.push(ti_[:200], json.dumps(p_, separators=(",", ":"))[:3800], 5 if p_["type"] != "premarket" else 4, "dart")
                xc_ = XP.day_card(now.date(), qn_.get("last"), None, chain_expiry=live_ch_.get("expiry"))     # NSE expiry-day rules for the page
                mac["dec"]["expiry"] = xc_
                if xc_["expiry_today"] and wk and "09:05" <= hm <= "09:30" and mac.get("xp_pushed") != td_:
                    mac["xp_pushed"] = td_
                    N.push("EXPIRY DAY: NIFTY " + ("monthly" if xc_["monthly"] else "weekly") + " options expire at 15:30", "\n".join(xc_["rules"]), 3, "hourglass")
                save("decisions.json", mac["dec"])
            except Exception as e:
                status["desks"]["decision"] = f"error: {str(e)[:100]}"
            new_ = MAC.pop_new(mac["state"])
            if wk and "07:00" <= hm <= "15:45":                          # big moves reach the phone in and around market hours only
                for a_ in new_[:4]:
                    if FA.RULE_LEADS and str(a_["title"]).startswith("Live call"):
                        continue                                         # one voice on the phone: only your rule calls a direction (the live call stays on the page as context)
                    urgent_ = str(a_["title"]).startswith(("CAUTION", "WATCH", "Live call"))
                    N.push(a_["title"], a_["body"], 5 if urgent_ else 3, "warning" if urgent_ else "globe_with_meridians")
            save("macro_state.json", mac["state"])
            c_ = out.get("call") or {}
            status["desks"]["macro"] = (f"{len((mac['world'] or {}).get('series') or {})} world prices, world markets imply {(out.get('implied') or {}).get('nifty_pts')} NIFTY points; "
                                        f"call {c_.get('direction', 'none')} ({c_.get('basis', 'outside market hours')})")
        except Exception as e:
            import traceback
            traceback.print_exc()
            status["desks"]["macro"] = f"error: {str(e)[:100]}"

    def build_charts(now) -> None:
        """candles.json: one live chart per desk with the strategies' lines, the trade's marks and the order book."""
        try:
            today, allt, out = now.strftime("%Y-%m-%d"), nonlocal_state.get("tick") or [], []
            if token:
                if not fut_key[0]:
                    futs = [x for x in U.instruments("NSE") if x.get("segment") == "NSE_FO" and x.get("instrument_type") == "FUT" and x.get("name") == "NIFTY" and x.get("expiry", 0) / 1000 > time.time()]
                    fut_key[0] = min(futs, key=lambda x: x["expiry"])["instrument_key"] if futs else None
                t = CF.focus(allt, "FNO", today, lambda x: x.get("horizon", "daily") == "daily") or CF.focus(allt, "FNO", today)
                c = CF.upstox_candles(U._get, token, IDX["nifty"], now)
                c = CF.keep_newer(c, next((x.get("candles") for x in load("candles.json", {}).get("charts") or [] if x.get("id") == "fno"), None))
                q = U.quotes([fut_key[0]], token) if fut_key[0] else {}
                mk, chosen, lv = CF.fno_marks(t, c, now)
                out.append(CF.chart("fno", "F&O", "NIFTY", "NIFTY 50" + (f" · {t['label']}" if t else ""), "1m", c, CF.depth_upstox(q.get(fut_key[0])),
                                    [x for x in CF.strategies(c, None) if x["id"] in ("vwap", "or_high", "or_low")] + chosen, mk, lv))
                t = CF.focus(allt, "COMMODITY", today)
                cc = next((x for x in mcx_c if t and x["key"] == t.get("key")), None) or next((x for x in mcx_c if "rude" in x["label"]), mcx_c[0] if mcx_c else None)
                if cc:
                    c = CF.upstox_candles(U._get, token, cc["key"], now)
                    q = U.quotes([cc["key"]], token)
                    out.append(CF.chart("comm", "Commodities", cc["symbol"], cc["label"] + (f" · {t['label']}" if t else ""), "1m", c, CF.depth_upstox(q.get(cc["key"])), CF.strategies(c, t), CF.trade_marks(t, c, now, None), []))
                t = CF.focus(allt, "EQUITY", today, lambda x: x.get("opened") not in ("swing", "signal") and (x.get("setup") or str(x.get("strategy")).startswith("scalp")))
                found = (eq.get("diag") or {}).get("found") or {}
                sym = t["symbol"] if t else next((v[0] for k_ in ("news", "gap", "momentum", "vwap") for v in [found.get(k_) or []] if v), "RELIANCE")
                kmap = key_of or {x["trading_symbol"]: x["instrument_key"] for x in U.instruments("NSE") if x.get("segment") == "NSE_EQ" and x.get("instrument_type") == "EQ"}
                if kmap.get(sym):
                    c = CF.from_hhmm(scalp_bars[sym], today) if len(scalp_bars.get(sym) or []) > 30 and t and t.get("day") == today else CF.upstox_candles(U._get, token, kmap[sym], now)
                    q = U.quotes([kmap[sym]], token)
                    out.append(CF.chart("eq", "Equities", sym, (t["label"] if t else f"{sym} · top candidate now"), "1m", c, CF.depth_upstox(q.get(kmap[sym])), CF.strategies(c, t), CF.trade_marks(t, c, now), []))
            if CRYPTO_ON:                                   # the crypto desk is closed: no Kraken chart
                t = CF.focus(allt, "CRYPTO", today)
                coin = t["symbol"] if t and t.get("symbol") in D.PAIRS else "BTC"
                j = D._get_json(f"https://api.kraken.com/0/public/OHLC?pair={D.PAIRS[coin]}USD&interval=5")
                rows = next(v for k_, v in j["result"].items() if k_ != "last")[-150:]
                c = [[int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[6])] for r in rows]
                dj = next(iter(D._get_json(f"https://api.kraken.com/0/public/Depth?pair={D.PAIRS[coin]}USD&count=5")["result"].values()))
                dep = {"bids": [[float(b[0]), float(b[1])] for b in dj["bids"]], "asks": [[float(a[0]), float(a[1])] for a in dj["asks"]]}
                dep.update(buy_qty=sum(b[1] for b in dep["bids"]), sell_qty=sum(a[1] for a in dep["asks"]))
                out.append(CF.chart("crypto", "Crypto", coin, f"{coin} / USD (Kraken)" + (f" · {t['label']}" if t else ""), "5m", c, dep, CF.strategies(c, t), CF.trade_marks(t, c, now, None), []))
            save("candles.json", {"updated_at": now.isoformat(timespec="seconds"), "charts": out})
            status["desks"]["charts"] = f"{len(out)} live charts"
        except Exception as e:
            status["desks"]["charts"] = f"error: {str(e)[:100]}"

    def sources_status(now) -> dict:
        """Where the company's data comes from, and whether each pipe is flowing right now."""
        d, ok = status["desks"], lambda good, detail, bad=False: {"status": "error" if bad else "ok" if good else "idle", "detail": detail}
        feed = load("news_feed.json", [])
        b = gw.st.get("broker") or {}
        age = (time.time() - world_at[0]) / 60 if world_at[0] else None
        return {"upstox": ok("real time" in str(d.get("equity", "")) or "real time" in str(d.get("commodities", "")), str(d.get("equity") or d.get("commodities") or "market closed: quotes resume at 09:00")[:70], "error" in str(d.get("equity", ""))),
                "nse": ok(bool(sm.get("day")) or bool(news), f"{len(news)} filings lean one way today; participant positions for {sm.get('day', '—')}"),
                "indmoney": {"status": "ok" if b.get("ok") else "off", "detail": f"connected: intraday funds Rs {b.get('funds') or 0:,.0f}" if b.get("ok") else "not connected here: the gateway reads it only where INDSTOCKS_TOKEN is set"},
                "kraken": ok("Kraken" in str(d.get("crypto", "")), str(d.get("crypto", ""))[:70], "error" in str(d.get("crypto", ""))),
                "yahoo": ok(age is not None and age < 6 * 60, f"world markets refreshed {age:.0f} min ago" if age is not None else "world markets not refreshed yet"),
                "news": ok(bool(feed) or bool(pulse.get("signals")), f"news pulse: {sum(1 for f_ in pulse['feeds'].values() if f_.get('ok'))} feeds read every minute in market hours, {len(pulse.get('signals') or [])} signals today; {len(headlines)} with the hunters now"),
                "claude": (({"status": "warn" if ai.status().get("resting_until") else "ok", "detail": f"your Claude plan: {ai.status()['calls_5h']} of {ai.status()['cap_calls_5h']} calls in the last 5 hours, {ai.status()['calls_day']} of {ai.status()['cap_calls_day']} today"
                             + ("; resting after the plan's limit" if ai.status().get("resting_until") else "")} if ai.mode == "plan" else
                            {"status": "ok", "detail": f"API: ${ai.status()['usd_5h']:.3f} of ${ai.status()['cap_5h']:.2f} in 5 hours"}) if ai.on else
                           {"status": "ok", "detail": f"scheduled Claude analyst (your plan): last round {ai_state().get('last')}, next on the hour's :20 from 09:20 to 16:20 IST on weekdays"} if ai_state().get("mode") == "scheduled" else
                           {"status": "off", "detail": "not connected yet: the desks run on their written rules"}),
                "github": {"status": "ok" if os.environ.get("GITHUB_TOKEN") else "off", "detail": "listening for your instructions every 5 minutes" if os.environ.get("GITHUB_TOKEN") else "not available on this machine"}}

    def company_view(now, allt, stats) -> None:
        """The god's-eye view of the company: every team's three agents and what they are doing, the COO's notes and requests, the bonus board."""
        qn, rec_ = {}, {}
        for t in allt:
            if t["status"] == "OPEN" or t["day"] == now.strftime("%Y-%m-%d"):
                if t["desk"] in ("EQUITY", "COMMODITY", "CRYPTO") and t.get("stop") and t.get("entry"):
                    tm = CO.team_of(t)
                    if tm not in rec_:
                        rec_[tm] = QN.team_numbers([x for x in allt if CO.team_of(x) == tm])
                    hit = rec_[tm].get("hit_rate") if rec_[tm].get("n", 0) >= 20 else None
                    q_ = float(t.get("qty") or 0) if t["desk"] != "CRYPTO" else 1.0
                    mult = float(t.get("mult") or 1)
                    cost = GW.round_trip_cost(float(t["entry"]), float(t.get("target_px") or t["entry"]), int(q_ * mult), "BUY") if t["desk"] == "EQUITY" else 0.0
                    sig = QN.sigma_bars([b[4] for b in scalp_bars.get(t.get("symbol"), [])[-60:]], SC.R["hold_min"]) if str(t["strategy"]).startswith("scalp") else None
                    qn[t["id"]] = QN.trade_numbers(float(t["entry"]), float(t["stop"]), float(t.get("target_px") or 0) or None, q_ * mult if t["desk"] != "CRYPTO" else float(t["qty"]) / float(t["entry"]), cost, sig, hit)
        nf = ((snap.get("indices") or {}).get("Nifty 50") or {}).get("chg_pct")
        lab = LB.build(allt, stats, cst, CO.team_of, gw.st)
        lab["review"], lab["ai"] = review[0], ai_state()
        lab_v[0] = lab
        save("lab.json", lab)
        with clock:
            view = CO.build(cst, now, allt, stats, {"plan": plan, "fc": fc, "sm": sm, "gw": gw.st, "via": load("viability.json", {}),
                                                   "desks": CO.lasting_errors(status["desks"], err_since, time.time(), now.weekday() < 5 and "09:15" <= now.strftime("%H:%M") <= "15:30"), "world": make_env()["world"],
                                                   "nifty_chg": nf, "equity": acct[0], "scalp_n": len(scalp_bars), "scalp_params": {**SC.R, **((cst["variants"].get("scalp") or {}).get("params") or {})},
                                                   "sessions": status.get("sessions"), "quant_notes": qn, "headlines": headlines, "intraday_diag": eq.get("diag"), "mcx": snap.get("mcx"),
                                                   "crypto": snap.get("crypto"), "fno_snap": snap.get("fno"), "news_n": len(load("news_feed.json", [])), "sources": sources_status(now),
                                                   "lab": lab, "news_digest": digest[0], "pulse": pulse.get("signals") or [], "macro": mac["last"], "research": research_summary()})
            phone_ = []
            for r in view["coo"]["requests"]:
                if r["status"] == "pending" and r["id"] not in cst["said"].get("pushed", []):
                    cst["said"]["pushed"] = (cst["said"].get("pushed", []) + [r["id"]])[-50:]
                    phone_.append(CP.request(r, os.environ.get("GITHUB_REPOSITORY")))      # with Approve / Reject buttons
            if N.enabled():                                  # everything else the COO posts, and his warnings once a day: no need to watch Desk TV
                phone_ += CP.messages(cst, now) + CP.warnings(cst, now, view["coo"].get("notes"))
            save("company.json", {**view, "quant": qn, "state": cst})
        for p_ in phone_[:8]:                                # sent outside the lock; a burst is capped (the rest stay on Desk TV)
            N.push(*p_)

    def load_master() -> None:
        if ind and not len(master):
            txt = ind.instruments("equity")
            if txt:
                master.by.update(IND.Master(txt).by)

    def compose():
        live_open = [t for t in unify_equity(eq) + xb["trades"] if t["status"] == "OPEN"]
        books = L.swing(load("paper_ledger.json", [])) + L.weekly_fno(load("fo_ledger.json", [])) + L.signals(load("signal_ledger.json", []))
        allt = list(archive.values()) + live_open + books
        allt.sort(key=lambda t: (t["day"], t["opened"]), reverse=True)
        env_ = make_env()
        for i_, t in enumerate(allt):
            if not t.get("thesis") and t["desk"] == "EQUITY" and (t["status"] == "OPEN" or t["day"] == datetime.now(IST).strftime("%Y-%m-%d") or t.get("opened") in ("swing", "signal")):
                allt[i_] = {**t, "thesis": TH.for_trade(t, env_, acct[0])}
        if key_of:
            for t in allt:
                if t["desk"] == "EQUITY" and t.get("symbol") and not t.get("instrument_key"):
                    t["instrument_key"] = key_of.get(t["symbol"])
        return allt, books

    def persist() -> None:
        save("live_book.json", eq)
        xb["trades"] = [t for t in xb["trades"] if t["status"] == "OPEN" or t["id"] not in archive]
        save("desk_book.json", xb)
        allt, books = compose()
        save("trade_archive.json", sorted((t for t in archive.values()), key=lambda t: (t["day"], t["opened"]))[-4000:])
        th_ = {t["id"]: t["thesis"] for t in allt[:600] if t.get("thesis")}
        save("theses.json", th_)
        save("all_trades.json", [{k: v for k, v in t.items() if k != "thesis"} | ({"has_thesis": True} if t.get("thesis") else {}) for t in allt[:4000]])
        stats = D.learn(list(archive.values()) + [t for t in books if t["status"] in ("WIN", "LOSS")])
        save("strategy_stats.json", stats)
        hm_l, wk_l = datetime.now(IST).strftime("%H:%M"), datetime.now(IST).weekday() < 5
        if time.time() - live_at[0] >= (10 if wk_l and "09:00" <= hm_l <= "15:45" else 300):
            live_at[0] = time.time()
            try:                                       # the order desk: tickets you approve, sized from your wallet; off unless EXEC_MODE is set
                with orders_lock:
                    los = X.step(allt, stats, live_ok(), DOCS / "live_orders.json", datetime.now(IST),
                                 {"margin": (lambda legs: M.final(legs)) if M else None, "key_of": lambda s_: key_of.get(s_), "push": push_ticket})
                status["desks"]["orders"] = f"{los['mode']}: {los['summary']['awaiting']} waiting for you, {los['summary']['open']} at the broker; {los.get('note', '')}"
            except Exception as e:
                import traceback
                traceback.print_exc()
                status["desks"]["orders"] = f"error: {str(e)[:100]}"
        try:                                           # the gateway to the broker: dry-run unless EXEC_MODE=live and every live condition holds
            ok_ = set(lab_v[0].get("approved") or [])           # only strategies the lab approved may reach the broker
            stage_ = {r["strategy"]: r["stage"] for r in lab_v[0].get("strategies") or []}
            gws = gw.process(allt, [s_ if s_["strategy"] in ok_ else {**s_, "verdict": f"LAB {stage_.get(s_['strategy'], 'BUILT')}"} for s_ in stats], datetime.now(IST), {k: v[0] for k, v in qs.items()})
            status["desks"]["gateway"] = f"{gws.get('mode')} · {sum(1 for x in gws['intents'].values() if x['status'] != 'REJECTED')} intents, {sum(1 for x in gws['intents'].values() if x['status'] == 'REJECTED')} refused"
        except Exception as e:
            status["desks"]["gateway"] = f"error: {str(e)[:100]}"
        status["open"] = sum(t["status"] == "OPEN" for t in allt)
        save("live_status.json", status)
        nf = (snap.get("indices") or {}).get("Nifty 50", {}).get("last")
        series.update(L.day_series(series, datetime.now(IST).strftime("%Y-%m-%d"), datetime.now(IST).strftime("%H:%M:%S"), allt, nf))
        save("pnl_series.json", series)
        save("prices.json", {"updated_at": status.get("updated_at"), **snap})
        if qs:
            save("quotes.json", {"updated_at": status.get("updated_at"), "q": qs})
        nonlocal_state["tick"] = allt
        with clock:                                    # the strategies that may open trades now: the record's pauses, the CEO's decisions
            fresh = CO.paused_strategies(cst, {s["strategy"] for s in stats if s["verdict"] == "PAUSED"}, {})
            fresh |= {k_ for k_, d_ in (cst.get("ceo_blocks") or {}).items() if d_ == datetime.now(IST).strftime("%Y-%m-%d")}
            paused.clear()
            paused.update(fresh)
        summ = A.summary(allt)
        acct[0] = summ["equity"]
        save("account.json", {"updated_at": status.get("updated_at"), **summ})
        try:
            company_view(datetime.now(IST), allt, stats)
        except Exception as e:
            import traceback
            traceback.print_exc()
            status["desks"]["company"] = f"error: {str(e)[:100]}"
        if M:
            today_s = datetime.now(IST).strftime("%Y-%m-%d")
            save("viability.json", {"updated_at": status.get("updated_at"), "skipped": sorted((v for v in M.log.values() if v["day"] == today_s), key=lambda v: v["at"], reverse=True)[:30],
                                    "reference": via_ref["rows"], "ref_day": via_ref["day"],
                                    "limits": {k: v["budget"] for k, v in summ["buckets"].items()}})

    XH: dict = {}                                                       # date -> NSE F&O closed that day (Upstox holiday calendar)

    def exit_desk(now, bs_: dict) -> None:
        """Exit plans and alerts for the NIFTY options you hold in INDmoney (backend/exit_plan.py). Alerts only; never an order."""
        if "exit_model" not in mac:
            mac["exit_model"] = EXT.load_model(ROOT / "docs/models/exit_model.json")
        rows_, book_ = EXT.long_options(bs_), load("exit_plan.json", {})
        if not rows_ and not book_.get("positions"):
            return
        d_, last_ = now.date(), max([r_["expiry"] for r_ in rows_], default=now.strftime("%Y-%m-%d"))
        while token and d_.isoformat() <= last_:                       # sessions to expiry need the holidays in between
            if d_.weekday() < 5 and d_.isoformat() not in XH:
                try:
                    h_ = U.holiday(token, d_.isoformat())
                    XH[d_.isoformat()] = bool({"NFO", "NSE"} & set(h_.get("closed") or []))
                except Exception:
                    break                                               # unknown: counted as a trading day, asked again next minute
            d_ += timedelta(days=1)
        if "event_study" not in mac:
            mac["event_study"] = EXT.load_model(ROOT / "docs/models/event_study.json")
        ind_, out_, dec_, why_ = mac.get("india") or {}, mac.get("last") or {}, mac.get("dec") or {}, mac.get("why") or {}
        td_ = now.strftime("%Y-%m-%d")
        mkt_ = {"nifty": ind_.get("nifty"), "vix": ind_.get("vix") or out_.get("vix"), "call": out_.get("call"), "events": out_.get("events"),
                "caution": out_.get("caution"), "lean": (why_.get("brief") or {}).get("lean_day") if why_.get("day") == td_ else None,
                "setups": [p_ for p_ in dec_.get("payloads") or [] if p_.get("type") in ("setup", "breakout")] if dec_.get("day") == td_ else []}
        spot_ = (ind_.get("nifty") or {}).get("last")
        if (lg["st"] or {}).get("day") == td_ and lg["st"].get("left") is not None:
            mkt_["loss_left"] = lg["st"]["left"]                       # what is left of today's loss limit, for each new plan's max loss
        quiet_ = {k_ for p_ in lc["book"].get("pairs") or [] if p_.get("status") != "DONE" and p_.get("day") == td_ for k_ in (p_["ce"], p_["pe"])}
        qa_ = TDC.running(qcalls["st"])
        if qa_ and not qa_.get("paper"):                                # a paper-only call sends no SELL: your own plan speaks
            quiet_.add(f"NIFTY|{qa_['expiry']}|{qa_['strike']}|{qa_['kind']}")
        fa_ = (fcall["st"] or {}).get("active")
        if fa_ and not FCALL.lock_why(fcall["params"], fa_.get("expiry") == now.strftime("%Y-%m-%d")):
            quiet_.add(f"NIFTY|{fa_['expiry']}|{fa_['strike']}|{fa_['kind']}")
        try:                                                            # NIFTY as read on the last pass of this loop, seconds ago
            day_exit_pass(now, td_, [{**{x_: l_[x_] for x_ in ("key", "name", "kind", "qty", "avg", "today", "bought")}, "px": l_["ltp"]} for l_ in LC.legs_from(bs_)[0]],
                          spot_ if ind_.get("day") == td_ else None)
        except Exception as e_:                                          # the exit plan still runs
            status["desks"]["day_exit"] = f"error: {type(e_).__name__}: {str(e_)[:80]}"
        book_, pushes_ = EXT.step(now, bs_, spot_, mac["exit_model"], book_, {k_ for k_, v_ in XH.items() if v_}, mkt_, mac["event_study"], quiet_, dx["st"])
        save("exit_plan.json", book_)
        for ti_, bo_, pr_, tg_ in pushes_:
            N.push(ti_, bo_, pr_, tg_)
        op_ = [p_ for p_ in book_.get("positions") or [] if p_.get("open", True)]
        status["desks"]["exit"] = (f"{len(op_)} open positions: " + ", ".join(f"{(p_.get('advice') or {}).get('action', '?')} {(p_.get('flip') or {}).get('state', '?')}"
                                                                          for p_ in op_) + f"; {len(pushes_)} alerts at {now.strftime('%H:%M')}")

    tc_v, tc_hist = [load("trade_call.json", {})], [None]

    def trade_desk(now) -> None:
        """The one trade call for Desk TV (backend/trade_call.py): every agent's view weighted by its measured record, one plan for your
        INDmoney account, the predicted open and close and a realistic path. A suggestion only: never an order."""
        if tc_hist[0] is None:
            try:
                tc_hist[0] = TC.load_hist(os.environ.get("NIFTY_DB_DIR", "/tmp/nifty_db")) or {}
            except Exception:
                tc_hist[0] = {}
        td_ = now.strftime("%Y-%m-%d")
        cd_ = next((c for c in load("candles.json", {}).get("charts") or [] if c.get("id") == "fno"), {})
        px_, op_ = {}, None
        for k_ in cd_.get("candles") or []:
            d_ = datetime.fromtimestamp(k_[0], IST)
            m_ = d_.hour * 60 + d_.minute
            if d_.strftime("%Y-%m-%d") == td_ and 555 <= m_ <= 929:
                px_[m_] = float(k_[4])
                if m_ == 555:
                    op_ = float(k_[1])
        prev_ = tc_v[0]
        st_ = prev_.get("state") or {}
        mo_ = mac.get("last") or load("macro.json", {})
        ch_ = load("fno_chain.json", {})
        n5_ = load("nifty50.json", {})
        _RULE[0] = 0.0                                      # your rule: the 50 stocks and the option flow (backend/flow_agent.py), read fresh for the one trade
        fl_ = rule_now(now)
        out_ = TC.build(now, mo_, load("fno_view.json", {}), load("decisions.json", {}), load("forecast.json", {}), ai_files[0].get("strategist"),
                        ch_, load("broker.json", {}), DX.overlay(load("exit_plan.json", {}), dx["st"], td_), px_, tc_hist[0] or None, st_, flow=fl_, ema=load("ema_vwap.json", {}),
                        trend=TDC.view(qcalls["st"], now, qmodel), day_open=op_ or (mac["india"].get("nifty") or {}).get("open"),
                        quiet={l_.get("key") for l_ in wo["st"].get("legs") or []} if wo["st"].get("on") else set(),
                        straddle=LC.both_open(lc["book"], td_))
        nf_ = (mo_ or {}).get("nifty") or {}
        if now.strftime("%H:%M") >= "15:31" and px_ and mo_.get("day") == td_:
            row_ = TC.score(st_, td_, nf_.get("prev"), op_, nf_.get("last"))
            if row_:
                out_["record"] = TC.record_summary(st_)
        save("trade_call.json", out_)
        tc_v[0] = out_
        a_ = TC.alert(prev_, out_)
        if a_ and N.enabled():
            N.push(*a_)
        status["desks"]["trade_call"] = (f"{out_['plan']['action']} · your rule: {(fl_ or {}).get('direction', 'NONE')} · {out_['view']['right_in_100']} in 100 from "
                                         f"{out_['view']['proven']} proven agents · {now.strftime('%H:%M')}")

    at_closes = [None]

    def audit_desk(now, bs) -> None:
        """Your INDmoney audit trail (backend/audit_trail.py): every recorded order matched buy-to-sell, expiries settled at NIFTY's close,
        each day's P&L after estimated charges. Reads only."""
        if at_closes[0] is None:
            try:
                at_closes[0] = AT.closes_from_db(os.environ.get("NIFTY_DB_DIR", "/tmp/nifty_db"))
            except Exception:
                at_closes[0] = {}
        cl_, mo_, td_ = dict(at_closes[0]), mac.get("last") or {}, now.strftime("%Y-%m-%d")
        nf_ = mo_.get("nifty") or {}
        if now.strftime("%H:%M") >= "15:31" and mo_.get("day") == td_ and mo_.get("session") != "open" and nf_.get("last"):
            cl_.setdefault(td_, float(nf_["last"]))                     # today's expiries settle at today's close
        out_ = AT.build(load("real_trades.json", []), bs, load("exit_plan.json", {}), cl_, now)
        save("audit_trail.json", out_)
        t_ = out_["totals"]
        status["desks"]["audit"] = f"{out_['orders']} INDmoney orders over {t_['days']} days; {t_['green_days']} green, {t_['red_days']} red"

    def pa_resolve(strike, kind, expiry=None):
        """A NIFTY option contract for a price alert: its Upstox key, expiry and last price (the nearest weekly expiry unless one is given)."""
        if not token:
            return None
        td_ = datetime.now(IST).strftime("%Y-%m-%d")
        exps_ = [e for e in U.expiries(token, NIFTY) if e >= td_]
        ex_ = expiry or (exps_[0] if exps_ else None)
        if not ex_ or ex_ not in exps_:
            return None
        rows_ = (nonlocal_state.get("chains") or {}).get(ex_) or get_chain("NIFTY", ex_, 60)
        r_ = next((r for r in rows_ if abs(float(r.get("strike_price") or 0) - float(strike)) < 0.01), None)
        sd_ = (r_ or {}).get("call_options" if kind == "CE" else "put_options") or {}
        if not sd_.get("instrument_key"):
            return None
        return {"key": sd_["instrument_key"], "expiry": ex_, "ltp": (sd_.get("market_data") or {}).get("ltp")}

    def alert_cmd(arg: str, at) -> str:
        """CEO ALERT ...: set, cancel or list your price alerts. Alerts only; nothing is ordered."""
        with pal_lock:
            text = PA.apply(pal[0], PA.parse(arg), at, (mac["india"].get("nifty") or {}).get("last"), pa_resolve)
            save("alerts.json", pal[0])
        pal_q["at"] = 0.0                                                # price a new option alert at once
        return text

    def alerts_tick(now, q_idx: dict) -> None:
        """Every price loop in F&O hours: your NIFTY and option level alerts, and new day highs and lows (backend/price_alerts.py)."""
        nq_ = PA.quote(q_idx.get(NIFTY) or {})
        if not nq_:
            return
        st_ = pal[0]
        names_ = {}
        desk_ = {l_["key"]: l_ for l_ in lc["book"].get("legs") or []} if lc["book"].get("day") == now.strftime("%Y-%m-%d") else {}
        for r_ in load("broker.json", {}).get("open") or []:          # the NIFTY options you hold in INDmoney (security_id is the NSE token)
            try:
                held_ = float(r_.get("qty") or 0) != 0
            except (TypeError, ValueError):
                held_ = False
            if r_.get("symbol") == "NIFTY" and r_.get("kind") in ("CE", "PE") and r_.get("security_id") and held_:
                d_ = desk_.get(f"NIFTY|{r_.get('expiry')}|{int(float(r_.get('strike') or 0))}|{r_['kind']}") or {}
                names_["NSE_FO|" + str(r_["security_id"])] = {"name": PA.opt_name(r_.get("strike") or 0, r_["kind"], r_.get("expiry")), "src": "position", "expiry": r_.get("expiry"),
                                                              "desk": d_.get("action"), "desk_why": str(d_.get("why") or "")[:90]}
        for w_ in st_["watch"]:
            names_.setdefault(w_["key"], {"name": w_["name"], "src": "watch", "expiry": w_.get("expiry")})
        if st_["settings"].get("atm") and now.strftime("%H:%M") >= "09:20":
            if (st_.get("day") or "") != now.strftime("%Y-%m-%d"):
                PA.new_day(st_, now.strftime("%Y-%m-%d"))
            try:
                a_ = PA.atm_pick(st_, nq_["last"], pa_resolve)
            except Exception:
                a_ = None
            if a_:
                for k_, kd_ in ((a_["ce"], "CE"), (a_["pe"], "PE")):
                    names_.setdefault(k_, {"name": PA.opt_name(a_["strike"], kd_, a_["expiry"]), "src": "atm", "expiry": a_["expiry"]})
        keys_ = list(dict.fromkeys(list(names_) + [a_["key"] for a_ in st_["levels"] if a_["status"] == "active" and a_.get("key") not in (None, "NIFTY")]))
        if keys_ and time.time() - pal_q["at"] >= 8:                    # option quotes every 8 seconds or so: one call for all of them
            pal_q["at"] = time.time()
            try:
                pal_q["q"] = {k_: PA.quote(v_) for k_, v_ in U.quotes(keys_, token).items()}
            except Exception as e:
                status["desks"]["alerts"] = f"option quotes failed: {str(e)[:60]}"
        qs_ = {"NIFTY": nq_, **{k_: v_ for k_, v_ in pal_q["q"].items() if k_ in keys_ and v_}}
        with pal_lock:
            pushes_ = PA.step(st_, now, qs_, names_)
            save("alerts.json", st_)
        for ti_, bo_, pr_, tg_ in pushes_:
            N.push(ti_, bo_, pr_, tg_)
        act_ = sum(1 for a_ in st_["levels"] if a_["status"] == "active")
        status["desks"]["alerts"] = f"{act_} level alerts, {len(st_['watch'])} watched options, {len(names_)} options tracked; {st_.get('sent_today', 0)} sent today"

    nonlocal_state: dict = {}
    last_pub = 0.0
    while True:
        now = datetime.now(IST)
        if token and HOL["day"] != now.strftime("%Y-%m-%d") and time.time() - HOL["at"] > 300:
            HOL["at"] = time.time()
            try:
                HOL.update(U.holiday(token, now.strftime("%Y-%m-%d")), day=now.strftime("%Y-%m-%d"))
            except Exception as e:                                    # unknown: fall back to weekdays and market hours, try again in 5 minutes
                status["desks"]["holiday"] = f"holiday check failed: {str(e)[:80]}"
        today, hhmm, ses = now.strftime("%Y-%m-%d"), now.strftime("%H:%M"), sessions(now)
        if time.time() - nonlocal_state.get("broker_at", 0) >= 60 and (ind_auth.auto or ind_auth.manual):     # your INDmoney account, once a minute
            nonlocal_state["broker_at"] = time.time()
            try:
                tok_ = ind_auth.ensure(now)
                if tok_:
                    imc.token = tok_

                    def ltp_of(r_):                                   # live option prices from the NIFTY chains the F&O desk already reads
                        rows_ = (nonlocal_state.get("chains") or {}).get(r_.get("expiry")) or []
                        side_ = "call_options" if r_.get("kind") == "CE" else "put_options"
                        x_ = next((x for x in rows_ if r_.get("strike") and abs(float(x["strike_price"]) - float(r_["strike"])) < 0.01), None)
                        return ((x_ or {}).get(side_) or {}).get("market_data", {}).get("ltp") if x_ and r_.get("symbol") == "NIFTY" else None
                    bs_ = IM.snapshot(imc, now, ltp_of)
                    if bs_.get("code") in (401, 403):
                        ind_auth.expired()
                    bs_["token_status"] = ind_auth.status
                    if bs_.get("ok"):
                        nonlocal_state["ind_bp"] = bs_.get("buying_power")
                        save("real_trades.json", IM.ledger_add(load("real_trades.json", []), bs_, today))
                else:
                    bs_ = {"ok": False, "broker": "INDmoney", "at": now.isoformat(timespec="seconds"), "reason": ind_auth.status}
                save("broker.json", bs_)
                try:
                    audit_desk(now, bs_)
                except Exception as e:
                    status["desks"]["audit"] = f"error: {str(e)[:100]}"
                try:
                    guard_desk(now, bs_)
                except Exception as e:
                    status["desks"]["loss_guard"] = f"error: {str(e)[:100]}"
                status["desks"]["broker"] = ("INDmoney connected, F&O buying power " + str(bs_.get("buying_power"))) if bs_.get("ok") else f"INDmoney not connected: {bs_.get('reason')}"
                if bs_.get("ok"):
                    try:                                                # exit plans for the options you hold: alerts only
                        exit_desk(now, bs_)
                    except Exception as e:
                        status["desks"]["exit"] = f"error: {str(e)[:100]}"
            except Exception as e:
                status["desks"]["broker"] = f"error: {str(e)[:80]}"
        elif time.time() - nonlocal_state.get("broker_at", 0) >= 60:          # no INDmoney: the Upstox account, read-only
            nonlocal_state["broker_at"] = time.time()
            try:
                bs_ = BR.snapshot(os.environ.get("UPSTOX_EXEC_TOKEN", "").strip(), now.isoformat(timespec="seconds"))
                save("broker.json", bs_)
                status["desks"]["broker"] = "connected" if bs_.get("ok") else f"not connected: {bs_.get('reason')}"
            except Exception as e:
                status["desks"]["broker"] = f"error: {str(e)[:80]}"
        if HOL["day"] == today and (HOL["closed"] or HOL["open"]):
            status["desks"]["holiday"] = f"{HOL['name']}: closed {', '.join(HOL['closed'])}" + (f"; open in a window: {', '.join(HOL['open'])}" if HOL["open"] else "")
            gone = void_holiday_trades([xb, eq], today, now)
            if gone:
                print("voided (exchange closed today):", gone)
            if not ses["fno"] and HOL["day"] == today and "NFO" in HOL["closed"] and not nonlocal_state.get("ev_hol") == today:
                nonlocal_state["ev_hol"] = today
                all_ = xb["trades"] + [t for t in archive.values() if t["id"] not in {x["id"] for x in xb["trades"]}]
                save("ema_vwap.json", {"updated_at": now.isoformat(timespec="seconds"), "today": {"note": f"No F&O trading today: NSE is closed for {HOL['name']}."},
                                       "books": {"ema_vwap": EV.record(all_, EV.STRATEGY), "straddle": EV.record(all_, "long_straddle")}, "backtest": ev_bt})
        it0, T = time.time(), {}
        close_stale(eq, xb, today)
        rm = A.rooms(nonlocal_state.get("tick") or compose()[0])
        for tm_ in cst["paused_teams"]:                 # a team the CEO paused gets no money for new trades
            b_ = next((t["bucket"] for t in CO.TEAMS if t["id"] == tm_), None)
            if b_ in rm:
                rm[b_] = [0.0]
        own_ = D.paper_room(xb["trades"], float(os.environ.get("PAPER_FNO_CAPITAL") or D.PAPER_FNO_CAPITAL))
        rm["FNO"] = A.Room(own_, [own_])                # the paper F&O desk trades its own paper money (CEO, 14 Dec 2026), not your INDmoney buying power
        for b_ in FOCUS_OFF:                            # the CEO's focus is Equity and F&O: no new commodity or crypto trades
            if b_ in rm:
                rm[b_] = [0.0]
        for t in unify_equity(eq) + xb["trades"]:       # keep every closed trade before the day's book resets
            if t["status"] != "OPEN":
                archive[t["id"]] = t
        info = status["desks"]
        q_idx, ctx, rows_now = {}, {}, []
        if token and (ses["fno"] or ses["mcx"] or ses["equity"]):
            try:
                q_idx = U.quotes(list(IDX.values()), token)
                info["indices"] = f"{len(q_idx)} indices, real time"          # a good read clears an earlier error
            except Exception as e:
                info["indices"] = f"error: {e}"
        if token and ses["equity"]:
            try:
                rows = rows_now = U.equity_rows(token)
                qs.clear()
                qs.update({r["symbol"]: [round(r["price"], 2), round(r["chg_pct"], 2), r["day_high"], r["day_low"], int(r["volume"])] for r in rows})
                if rows:
                    if time.time() - hl_at[0] >= 60:                     # headlines that name a listed company, refreshed each minute
                        hl_at[0] = time.time()
                        if not names_idx and U._cache.get("NSE"):
                            names_idx.update(I.name_index(U.instruments("NSE")))
                        headlines.clear()
                        headlines.update(I.headline_names(load("news_feed.json", []), names_idx, now) if names_idx else {})
                        doubted_ = {k_ for k_, v_ in ai_checks(today).items() if v_.get("verdict") == "doubt"}
                        for k_ in doubted_:
                            headlines.pop(k_, None)
                        headlines.update(NP.for_hunters(pulse, now, doubted_))
                    px_now.update({r_["symbol"]: r_["price"] for r_ in rows})
                    I.step(eq, today, hhmm, rows, news, rm["intraday"], cst["effort"].get("intraday", 1), headlines)
                info["equity"] = f"{len(rows)} stocks, real time"
            except Exception as e:
                info["equity"] = f"error: {e}"
        elif ses["equity"]:
            info["equity"] = "no token: Yahoo fallback runs in intraday.py"
        for nm_, k_ in (("nifty", IDX["nifty"]), ("sensex", IDX["sensex"]), ("banknifty", IDX["banknifty"]), ("vix", IDX["vix"])):     # India, real time, for the macro read
            qq_ = q_idx.get(k_) or {}
            if qq_.get("last_price") and qq_.get("net_change") is not None:
                mac["india"][nm_] = {"last": qq_["last_price"], "prev": qq_["last_price"] - qq_["net_change"], "open": (qq_.get("ohlc") or {}).get("open"),
                                     "high": (qq_.get("ohlc") or {}).get("high"), "low": (qq_.get("ohlc") or {}).get("low")}
                mac["india"]["day"] = today
        if token and ses["fno"] and q_idx:
            try:
                alerts_tick(now, q_idx)
            except Exception as e:                                       # a fault in your alerts must never stop the desks
                status["desks"]["alerts"] = f"error: {str(e)[:80]}"
        if rows_now:
            mac["india"]["qs"] = dict(qs)
        if token and ses["equity"] and rows_now:                         # the heavyweights' order books: buyers or sellers in control? (and the expiry watch, paper only)
            try:
                order_books_tick(now, hhmm, today, rows_now, q_idx)
            except Exception as e:                                       # never stops the desks
                info["order_books"] = f"error: {str(e)[:100]}"
        if token and ses["equity"] and rows_now:                         # the swarm: every order book votes, every vote is scored 15 minutes later
            try:
                swarm_tick(now, hhmm, today, rows_now, q_idx)
            except Exception as e:                                       # never stops the desks
                status["desks"]["swarm"] = f"error: {str(e)[:100]}"
        T["equity"] = round(time.time() - it0, 1)
        if token and ses["equity"] and rows_now:                         # the scalping desk: 1-minute bars for the most liquid names, fetched once a minute off the price loop
            try:
                if not (bars_thread[0] and bars_thread[0].is_alive()) and time.time() - bars_at[0] >= 60:
                    bars_at[0] = time.time()

                    def _bars(syms=SC.universe(rows_now, 25 + 10 * cst["effort"].get("scalp", 1)) + [t["symbol"] for t in xb["trades"] if t.get("strategy") == SC.STRATEGY and t["status"] == "OPEN"]):
                        for sy in dict.fromkeys(syms):
                            if sy in key_of:
                                try:
                                    scalp_bars[sy] = U.intraday(token, key_of[sy], 1)[:-1]       # drop the minute still forming
                                except Exception:
                                    pass
                    bars_thread[0] = threading.Thread(target=_bars, daemon=True)
                    bars_thread[0].start()
                rowd = {r["symbol"]: r for r in rows_now}
                var_ = cst["variants"].get("scalp") or {}
                SC.step(xb, now, {"effort": cst["effort"].get("scalp", 1), "rows": rowd, "bars": {k: v for k, v in scalp_bars.items() if k in rowd}, "room": rm["scalp"], "acct": acct[0], "paused": (var_.get("name") or SC.STRATEGY) in paused,
                                  "name": var_.get("name"), "params": var_.get("params"), "sigma": lambda s_: QN.sigma_bars([b[4] for b in scalp_bars.get(s_, [])[-60:]], SC.R["hold_min"]),
                                  "tick": lambda s_: (master.get(s_) or {}).get("tick", 0.05), "leverage": lambda s_: (master.get(s_) or {}).get("leverage", 5.0), "news": make_env()["news"]})
                info["scalp"] = f"{len(scalp_bars)} names scanned, bars refreshed {int(time.time() - bars_at[0])} s ago"
            except Exception as e:
                import traceback
                traceback.print_exc()
                info["scalp"] = f"error: {str(e)[:100]}"
        if token and ses["equity"] and hhmm >= "09:16" and not filled:
            try:                                   # pending paper orders fill at today's real open, not a day late
                lf = DOCS / "paper_ledger.json"
                if lf.exists():
                    led = json.loads(lf.read_text())
                    n = OF.fill_pending(led, DLY.RULES, OF_opens(token, led), now.date(), (q_idx.get("NSE_INDEX|India VIX") or {}).get("last_price"))
                    if n:
                        lf.write_text(json.dumps(led, indent=1))
                    info["paper_orders"] = f"{n} pending orders filled or expired at today's open"
                filled = True
            except Exception as e:
                info["paper_orders"] = f"error: {e}"
        T["fill"] = round(time.time() - it0, 1)
        if token and ses["mcx"]:
            try:
                mcx_c = mcx_c or D.mcx_contracts(U.instruments("MCX"), now.date())
                qm_ = U.quotes([c["key"] for c in mcx_c], token)
                D.mcx_step(xb, now, qm_, mcx_c, paused, rm["COMMODITY"], {"margin": M, "env": make_env(), "acct": acct[0]})
                cr_ = next((c for c in mcx_c if c["symbol"].startswith("CRUDEOIL")), None)
                qc_ = (qm_.get(cr_["key"]) or {}) if cr_ else {}
                if qc_.get("last_price") and qc_.get("net_change") is not None:          # live crude for the macro read (Yahoo's can stall)
                    mac["india"]["mcx_crude"] = {"last": qc_["last_price"], "prev": qc_["last_price"] - qc_["net_change"], "symbol": cr_["symbol"]}
                info["commodities"] = f"{len(mcx_c)} MCX futures, real time"
            except Exception as e:
                info["commodities"] = f"error: {e}"
        T["mcx"] = round(time.time() - it0, 1)
        if token and ses["fno"]:
            try:
                n = q_idx.get(NIFTY, {})
                spot = n.get("last_price")
                exps = [e for e in U.expiries(token, NIFTY) if e >= today]
                open_exp = {t["expiry"] for t in xb["trades"] if t["desk"] == "FNO" and t["status"] == "OPEN" and t.get("underlying", "NIFTY") == "NIFTY" and t.get("horizon", "daily") == "daily"}
                rule_ = playbook.get("rule") or {}
                sx_ = exps[1] if rule_.get("expiry") == "next week" and len(exps) > 1 else exps[0]
                bx_ = exps[1] if exps[0] == today and len(exps) > 1 else exps[0]    # lesson from the masters study: never buy options that expire today
                if bx_ != exps[0]:
                    sx_ = bx_
                chains = {e: get_chain("NIFTY", e, 5) for e in sorted(open_exp | {exps[0], sx_}) if e >= today or e in open_exp}
                nonlocal_state["chains"] = chains
                prev_n = (spot - n["net_change"]) if spot and n.get("net_change") is not None else None
                env = make_env()
                vixq = (q_idx.get(IDX["vix"]) or {}).get("last_price")
                ctx = {"spot": spot, "prev": prev_n, "chains": chains, "expiry": exps[0], "lot": U.lot_size(NIFTY, exps[0]), "room": rm["FNO"], "margin": M, "env": env, "vix": vixq,
                       "iv": D.atm_iv(chains.get(exps[0]) or [], spot), "acct": acct[0], "rule_leads": FA.RULE_LEADS,
                       "real_bp": nonlocal_state.get("ind_bp"), "epm": (load("fno_chain.json", {}) or {}).get("epm")}
                ctx["straddle"] = {"ok": False, "why": "no trained playbook yet"}
                vin_ = {"feats": {}, "cond": None, "news": None}               # what the desk sees, for the F&O tab's plain-words view
                if playbook and spot and vixq:
                    if sdl["day"] != today:                           # once a day: the closes since training, so today's features are current
                        try:
                            recent = SL.fetch(U._get, token, NIFTY, "days/1", now.date() - timedelta(days=20), now.date() - timedelta(days=1), 30)
                            recv = SL.fetch(U._get, token, IDX["vix"], "days/1", now.date() - timedelta(days=20), now.date() - timedelta(days=1), 30)
                            vmap = {r[0][:10]: r[4] for r in recv}
                            have = {r[0] for r in sdl["closes"]}
                            sdl["closes"] += [[r[0][:10], r[4], vmap[r[0][:10]]] for r in recent if r[0][:10] not in have and r[0][:10] in vmap and r[0][:10] < today]
                            sdl["closes"].sort()
                        except Exception:
                            pass
                        sdl["day"] = today
                    if sdl["closes"]:
                        open_ = (n.get("ohlc") or {}).get("open") or spot
                        mv_ = spot / sdl["closes"][-1][1] - 1
                        k_ = round(spot / 50) * 50
                        if rule_.get("strike_code") in ("with", "against") and abs(mv_) >= 0.003:
                            k_ += (-50 if mv_ > 0 else 50) * (1 if rule_["strike_code"] == "with" else -1)
                        f_ = SL.live_features(playbook, sdl["closes"], vixq, open_, (date.fromisoformat(sx_) - now.date()).days)
                        v_ = SL.today_view(playbook, f_)
                        sdl["view"] = {**v_, "strike": k_, "expiry": sx_, "entry": rule_.get("entry"), "target": rule_.get("target"), "stop": rule_.get("stop"), "rule": rule_,
                                       "train": {k: (playbook.get("train") or {}).get(k) for k in ("n", "avg_rs", "win_rate", "pf")},
                                       "test": {k: (playbook.get("test") or {}).get(k) for k in ("n", "avg_rs", "win_rate", "pf")}, "at": now.strftime("%H:%M")}
                        ctx["straddle"] = sdl["view"]
                    if os.environ.get("STRADDLE_MODE", "ceo") == "ceo":     # the CEO's rule: a near-expiry straddle on movement days, quant strike, trailing stop
                        cr_ = playbook.get("ceo_rule") or {}
                        fv0 = (sdl.get("view") or {}).get("features") or {}
                        hour_ = [x for x in pulse.get("signals") or [] if now.timestamp() - float(x.get("ts") or 0) <= 3600 and abs(float(x.get("score") or 0)) >= 4]
                        macro_ = [x["headline"][:90] for x in load("news_feed.json", []) if str(x.get("time", "")).startswith(now.strftime("%d %b")) and x.get("category") in ("RBI-POLICY", "CRASH/SHOCK", "GEOPOLITICS")][-3:]
                        nd_ = digest[0] if digest[0].get("day") == today else {}
                        news_ = {"strong": len(hour_), "net": sum(1 if x["tone"] == "positive" else -1 for x in hour_), "macro": macro_, "mood": nd_.get("mood"),
                                 "fc": ((fc.get("views") or {}).get("Nifty 50") or {}).get("score") if fc.get("day") == today else None}
                        oh_ = n.get("ohlc") or {}
                        pc_ = (sdl["closes"][-1][1] if sdl["closes"] else None) or prev_n
                        morn_ = {"range_pct": round((float(oh_["high"]) - float(oh_["low"])) / pc_ * 100, 2), "move_open_pct": round((spot / float(oh_["open"]) - 1) * 100, 2),
                                 "move_prev_pct": round((spot / pc_ - 1) * 100, 2)} \
                            if oh_.get("high") and oh_.get("low") and oh_.get("open") and pc_ else {}
                        cond = D.straddle_conditions({**fv0, **morn_, "vix_now": round(vixq, 2)}, news_) if fv0 else {"go": False, "lean": 0, "reasons": ["today's VIX and gap are not known yet"], "go_signals": [], "skip_signals": []}
                        cond["news"] = news_
                        vin_ = {"feats": {**fv0, **morn_}, "cond": cond, "news": news_}
                        ent_, ent_why = EVT.entry_time(mac["events"], now)                  # an RBI decision at 10:00 moves the entry to 10:15
                        ctx["straddle"] = {"ok": True, "mode": "ceo", "quant": True, "trail": False, "expiry": bx_, "entry": ent_, "stop": 0.35, "target": 0.5, "conditions": cond,
                                           "rule": {"entry": f"{ent_}, " + (ent_why if ent_why else "after watching the first 45 minutes"), "expiry": "this week", "strike": "chosen by the quant", "filter": "movement days: VIX rising, a big gap or strong news (the CEO's rule)"},
                                           "trained": sdl.get("view"), "backtest_note": cr_.get("note", "")}
                        sh_ = xb.get("straddle_sheet") or {}
                        mine_ = [t for t in xb["trades"] + list(archive.values()) if t.get("desk") == "FNO" and t.get("strategy") == "long_straddle" and t.get("status") in ("WIN", "LOSS")]
                        save("straddle.json", {"updated_at": now.isoformat(timespec="seconds"), "today": {**(sdl.get("view") or {}), "mode": "ceo"}, "conditions": cond, "sheet": sh_ if sh_.get("day") == today else {},
                                               "live": {"n": len(mine_), "wins": sum(t["status"] == "WIN" for t in mine_), "total_rs": round(sum(float(t.get("pnl_rs") or 0) for t in mine_)),
                                                        "trades": [{k: t.get(k) for k in ("id", "day", "label", "status", "pnl_rs", "why")} for t in sorted(mine_, key=lambda t: t["day"])[-12:]]},
                                               "playbook": {k: v for k, v in playbook.items() if k not in ("table", "closes")}})
                    elif sdl.get("view"):
                        save("straddle.json", {"updated_at": now.isoformat(timespec="seconds"), "today": sdl["view"],
                                               "playbook": {k: v for k, v in playbook.items() if k not in ("table", "closes")}})
                # weekly and monthly structures claim margin first: they are held for days, the daily ones are flat by 15:15 and take what is left
                uq, fv_ = {}, ((fc.get("views") or {}) if fc.get("day") == today else {})
                for u_, k_ in UNDER.items():
                    qq_ = q_idx.get(k_) or {}
                    if qq_.get("last_price"):
                        uq[u_] = {"spot": qq_["last_price"], "prev": (qq_["last_price"] - qq_["net_change"]) if qq_.get("net_change") is not None else None, "exps": [e for e in U.expiries(token, k_) if e >= today]}
                try:
                    HZ.hold_step(xb, now, {"u": uq, "chain": lambda u_, e_: get_chain(u_, e_), "lot": lot_of, "margin": M, "room": rm["FNO"], "env": env, "acct": acct[0], "vix": vixq,
                                       "view": {u_: {"score": (fv_.get(VIEW_NAME[u_]) or {}).get("score", 0.0), "rv": (fv_.get(VIEW_NAME[u_]) or {}).get("rv")} for u_ in UNDER}}, paused)
                except Exception as e:                       # a fault in the held structures must never stop the daily desk
                    import traceback
                    traceback.print_exc()
                    info["fno_hold"] = f"error: {str(e)[:100]}"
                D.fno_step(xb, now, ctx, paused)
                try:                                          # the daily paper straddle: if its hour passed with no trade, say why on the phone (once a day)
                    se_ = (ctx.get("straddle") or {}).get("entry") or "10:00"
                    end_ = (datetime.strptime(se_, "%H:%M") + timedelta(minutes=61)).strftime("%H:%M")
                    if hhmm >= end_ and hhmm <= "15:30" and xb.get("straddle_told") != today:
                        xb["straddle_told"] = today
                        got_ = any(t.get("strategy") == "long_straddle" and t.get("day") == today for t in xb["trades"] + list(archive.values()))
                        w_ = xb.get("straddle_why") or {}
                        if not got_ and N.enabled():
                            why_ = f"{w_['why']} (last checked {w_['at']})" if w_.get("day") == today else f"the desk was not running between {se_} and {end_}"
                            N.push("Paper straddle: not bought today", f"{why_[:1].upper() + why_[1:]}.\nIt tries again on the next trading day at {se_}.", 4, "warning")
                except Exception as e:
                    info["straddle_note"] = f"error: {str(e)[:80]}"
                try:                                          # the EMA9 / VWAP book: the CEO's crossover strategy, kept apart from the straddle
                    if ev_["day"] != today:
                        futs = [x for x in U.instruments("NSE") if x.get("segment") == "NSE_FO" and x.get("instrument_type") == "FUT" and x.get("name") == "NIFTY" and x.get("expiry", 0) / 1000 > time.time()]
                        f0 = min(futs, key=lambda x: x["expiry"]) if futs else {}
                        ev_.update(day=today, key=f0.get("instrument_key"), name=f0.get("trading_symbol"), ema0=None, seed_at=0.0, bars=[], at=0.0)
                    if ev_["key"]:
                        if ev_["ema0"] is None and time.time() - ev_["seed_at"] > 300:
                            ev_["seed_at"] = time.time()
                            ev_["ema0"] = EV.seed_ema(U._get, token, ev_["key"], today)
                        if time.time() - ev_["at"] >= 20:
                            ev_["bars"], ev_["at"] = U.intraday(token, ev_["key"], 1), time.time()
                        ev_["q"] = U.quotes([ev_["key"]], token).get(ev_["key"])
                        EV.tick(xb, now, ev_["q"])                                          # live-quote bars, used when Upstox serves no candles
                        mlast_ = mac["last"] if (mac["last"] or {}).get("day") == today else {}
                        view_ = EV.step(xb, now, {"bars1": ev_["bars"], "ema0": ev_["ema0"], "chains": chains, "expiry": bx_, "lot": ctx["lot"], "spot": spot, "room": rm["FNO"],
                                                  "caution": (mlast_.get("caution") or {}).get("level"), "call": (mlast_.get("call") or {}).get("direction"),
                                                  "rule": rule_now(now) if FA.RULE_LEADS else None, "near_expiry": exps[0],
                                                  "vix": vixq, "fut": ev_["name"]}, paused)
                        all_ = xb["trades"] + [t for t in archive.values() if t["id"] not in {x["id"] for x in xb["trades"]}]
                        save("ema_vwap.json", {"updated_at": now.isoformat(timespec="seconds"), "today": view_, "paused": EV.STRATEGY in paused,
                                               "books": {"ema_vwap": EV.record(all_, EV.STRATEGY), "straddle": EV.record(all_, "long_straddle")}, "backtest": ev_bt})
                        info["ema_vwap"] = f"{view_.get('candles')} candles of {ev_['name']} from {view_.get('source')}, EMA9 {'seeded' if view_.get('seeded') else 'warming up' if view_.get('warmup') else 'not seeded'}"
                except Exception as e:                        # a fault here must never stop the straddle desk
                    import traceback
                    traceback.print_exc()
                    info["ema_vwap"] = f"error: {str(e)[:100]}"
                try:                                          # the F&O tab: today's call in plain words, and the live option chain with depth
                    sh0 = xb.get("straddle_sheet") or {}
                    st0 = next((t for t in reversed(xb["trades"]) if t["desk"] == "FNO" and t.get("strategy") == "long_straddle" and t.get("day") == today), None)
                    if spot:
                        pc0 = (sdl["closes"][-1][1] if sdl.get("closes") else None) or prev_n
                        save("fno_view.json", FV.view(now, spot, pc0, n.get("ohlc") or {}, vixq, vin_["feats"], vin_["cond"], sh0 if sh0.get("day") == today and st0 else None, vin_["news"],
                                                      {k: st0.get(k) for k in ("id", "label", "status", "pnl_rs", "opened", "closed", "why")} if st0 else None,
                                                      mac["last"] if (mac["last"] or {}).get("day") == today else None))
                    rows0 = chains.get(exps[0]) or []
                    if rows0 and spot:
                        cs_ = FV.chain_snapshot(rows0, spot, exps[0], ctx["lot"], now, U.quotes(FV.depth_keys(rows0, spot), token))
                        cs_["trades"] = FV.trade_epm(xb["trades"], chains, spot, now)          # each open option trade at NIFTY's expected move up, down or flat
                        try:                                                    # IV rank: today's ATM IV against the last 250 sessions
                            if "ivh" not in mac:
                                hf_ = ROOT / "docs/models/iv_history.json"
                                mac["ivh"] = json.loads(hf_.read_text()).get("iv", {}) if hf_.exists() else {}
                            ivl_ = load("iv_live.json", {})
                            iv0_ = (cs_.get("epm") or {}).get("atm_iv")
                            if iv0_ and "10:00" <= hhmm <= "10:15" and today not in ivl_ and exps[0] != today:
                                ivl_[today] = iv0_                              # the desk's own 10:00 reading (expiry days skipped: same-day IV is not comparable)
                                save("iv_live.json", ivl_)
                            cs_["iv_rank"] = EPM.iv_rank(iv0_, {**mac["ivh"], **ivl_}, today) if exps[0] != today else {}
                        except Exception:
                            cs_["iv_rank"] = {}
                        save("fno_chain.json", cs_)
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    info["fno_view"] = f"error: {str(e)[:100]}"
                rows_ = chains.get(exps[0]) or []
                if rows_ and spot:
                    atm = min((r["strike_price"] for r in rows_), key=lambda k: abs(k - spot))
                    st_ = D._buy(D._px(rows_, atm, "CE")) + D._buy(D._px(rows_, atm, "PE"))
                    snap["fno"] = {"spot": spot, "expiry": exps[0], "lot": ctx["lot"], "atm": atm, "straddle": round(st_, 1), "vix": vixq}
                info["fno"] = f"NIFTY {spot} , expiry {exps[0]}, {len(chains)} chain(s), real time"
            except Exception as e:
                import traceback
                traceback.print_exc()
                info["fno"] = f"error: {e}"
        T["fno"] = round(time.time() - it0, 1)
        try:
            if not CRYPTO_ON:
                raise StopIteration
            ticks = D.kraken_ticks()
            D.crypto_step(xb, now, ticks, paused, rm["CRYPTO"], {"env": make_env(), "acct": acct[0]})
            snap["crypto"] = [{"name": k, "last": v["last"], "chg_pct": (v["last"] / v["open"] - 1) * 100, "high": v["high"], "low": v["low"], "unit": "$"} for k, v in ticks.items()]
            info["crypto"] = "6 coins from Kraken, real time"
        except StopIteration:
            info["crypto"] = "closed (the crypto desk was shut on 28 Nov 2026)"
        except Exception as e:
            info["crypto"] = f"error: {e}"
        T["crypto"] = round(time.time() - it0, 1)
        if q_idx:
            names = {IDX["nifty"]: "Nifty 50", IDX["banknifty"]: "Bank Nifty", IDX["vix"]: "India VIX", IDX["sensex"]: "Sensex"}
            snap["indices"] = {names[k]: {"name": names[k], "last": v.get("last_price"), "chg_pct": (v["net_change"] / (v["last_price"] - v["net_change"]) * 100) if v.get("net_change") is not None and v.get("last_price") else None,
                                          "high": (v.get("ohlc") or {}).get("high"), "low": (v.get("ohlc") or {}).get("low")} for k, v in q_idx.items() if k in names}
        if ses["mcx"] and mcx_c:
            try:
                qm = U.quotes([c["key"] for c in mcx_c], token)
                snap["mcx"] = [{"key": c["key"], "name": c["label"], "last": qm[c["key"]]["last_price"], "chg_pct": qm[c["key"]]["net_change"] / (qm[c["key"]]["last_price"] - qm[c["key"]]["net_change"]) * 100, "high": (qm[c["key"]].get("ohlc") or {}).get("high"), "low": (qm[c["key"]].get("ohlc") or {}).get("low"), "unit": "₹"} for c in mcx_c if c["key"] in qm and qm[c["key"]].get("last_price")]
            except Exception:
                pass
        if ses["equity"] and rows_now:
            liq = [r for r in rows_now if r["price"] * r["volume"] >= 1e8 and r["price"] >= 20]
            top = lambda lst: [{"symbol": r["symbol"], "price": r["price"], "chg_pct": round(r["chg_pct"], 2), "turnover_cr": round(r["price"] * r["volume"] / 1e7, 1)} for r in lst[:8]]
            snap["movers"] = {"gainers": top(sorted(liq, key=lambda r: -r["chg_pct"])), "losers": top(sorted(liq, key=lambda r: r["chg_pct"])), "active": top(sorted(liq, key=lambda r: -r["price"] * r["volume"])), "count": len(rows_now)}
        T["snapshots"] = round(time.time() - it0, 1)
        if token and now.weekday() < 5:
            try:
                if hhmm >= "08:45" and (plan.get("day") != today or (plan.get("world_at", 0) < world_at[0] and hhmm < "09:30")):                      # start of day: tone, news, the names to watch and their trigger levels
                    qi = q_idx or U.quotes(list(IDX.values()), token)
                    nf, vx = qi.get(NIFTY) or {}, qi.get(IDX["vix"]) or {}
                    results, events = load("results_filed.json", []), load("events_today.json", [])
                    syms = set(news) | {r.get("symbol") for r in results} | {e.get("symbol") for e in events if str(e.get("date", ""))[:10] == today}
                    keys = {sy: key_of[sy] for sy in syms if sy in key_of}
                    qq = U.quotes(list(keys.values()), token) if keys else {}
                    quotes = {sy: (qq[k]["last_price"], qq[k].get("net_change") or 0) for sy, k in keys.items() if k in qq and qq[k].get("last_price")}
                    prev_n = (nf.get("last_price") or 0) - (nf.get("net_change") or 0)
                    plan = SOD.build_plan(None, today, hhmm, world_rows(), events, results, load("news_feed.json", []), news, quotes, vx.get("last_price"),
                                          {"last": nf.get("last_price"), "chg_pct": round(nf["net_change"] / prev_n * 100, 2) if nf.get("net_change") is not None and prev_n else None})
                    plan["world_at"] = world_at[0]
                    save("intraday_plan.json", plan)
                    if told.get("plan") != today:
                        N.push("Day plan", f"Tone {plan['tone']['label']}. {len(plan['watch'])} names to watch. " + " ".join(plan["tone"]["notes"][:2]), 3, "sunrise")
                        told["plan"] = today
                if plan.get("day") == today and time.time() - fc_try[0] > 120 and (fc.get("day") != today or fc.get("plan_world_at") != plan.get("world_at") or any(n not in (fc.get("views") or {}) for n in FC_NAMES)):          # today's forecast for the indexes
                    fc_try[0] = time.time()
                    qi_ = q_idx or U.quotes(list(IDX.values()), token)
                    build_forecast(now, qi_, fc.get("day") == today and fc.get("stage") == 2)
                    fc["plan_world_at"] = plan.get("world_at")
                    save("forecast.json", fc)
                    info["forecast"] = f"built at {hhmm}"
                if fc.get("day") == today and fc.get("stage") == 1 and hhmm >= "09:16" and q_idx.get(NIFTY) and ((q_idx[NIFTY].get("ohlc") or {}).get("open")) and time.time() - fc_try[0] > 60:   # the open is known: add the gap
                    fc_try[0] = time.time()
                    build_forecast(now, q_idx, True)
                    fc["plan_world_at"] = plan.get("world_at")
                    save("forecast.json", fc)
                if fc.get("day") == today and not fc.get("scored") and hhmm >= "15:45" and q_idx.get(NIFTY):   # score the forecast against what the indexes did
                    rows_sc = []
                    for nm, k in FC_NAMES.items():
                        qv, vw = q_idx.get(k) or {}, (fc.get("views") or {}).get(nm)
                        if vw and qv.get("last_price"):
                            oh = qv.get("ohlc") or {}
                            rows_sc.append(FC.score_day({**vw, "day": today}, oh.get("open"), oh.get("high") or qv["last_price"], oh.get("low") or qv["last_price"], qv["last_price"]))
                    if rows_sc:
                        fc_hist[:] = FC.record(fc_hist, rows_sc, today)[-240:]
                        save("forecast_history.json", fc_hist)
                        fc["scored"], fc["result"] = True, rows_sc
                        fc["record"] = {nm: FC.hit_rate(fc_hist, nm) for nm in FC_NAMES}
                        save("forecast.json", fc)
                if plan.get("day") == today and plan.get("stage", 0) < 2 and hhmm >= "09:12" and rows_now:    # at the open: who is gapping
                    plan = SOD.add_gaps(plan, rows_now, hhmm)
                    save("intraday_plan.json", plan)
                if hhmm >= "15:45" and (not eod_hist or eod_hist[-1]["day"] != today):                          # end of day report
                    allt_, _b = compose()
                    e = SOD.build_eod(allt_, today, plan if plan.get("day") == today else None, A.summary(allt_)["equity"])
                    save("eod.json", e)
                    eod_hist = [x for x in eod_hist if x["day"] != today] + [{k: e[k] for k in ("day", "trades", "closed", "wins", "win_rate", "pnl", "equity")}]
                    save("eod_history.json", eod_hist[-60:])
                    N.push("End of day", e["notes"][0] if e["notes"] else "No trades today.", 3, "chart_with_upwards_trend")
                # alerts: every trade the desks open or close today; for options, one alert for each buy and each sell
                al_ = told.setdefault("stats", {})
                if al_.get("day") != today:
                    al_.update({"day": today, "sent": 0, "failed": 0, "held": 0})
                N.flush()                                                   # a SELL or SWITCH that did not go out is tried again
                def _al(ti, bo, pr, tag):
                    if not N.enabled():
                        return False
                    r_ = N.send(ti, bo, pr, tag, again=False)              # not told = tried again on the next pass
                    if r_ == "held":                                      # your daily STOP keeps every BUY back until tomorrow: done, not a failure
                        al_["held"] = al_.get("held", 0) + 1
                        return True
                    ok_ = r_ == "sent"
                    al_["sent" if ok_ else "failed"] += 1
                    if ok_:
                        al_["last"] = f"{hhmm} {ti}"[:120]
                    return ok_
                for t in unify_equity(eq) + xb["trades"]:
                    if t["desk"] not in ("EQUITY", "FNO") or t["day"] != today:
                        continue
                    fno_ = t["desk"] == "FNO"
                    if t["status"] == "OPEN" and t["id"] not in told["open"]:
                        ti, bo = N.option_buy(t) if fno_ else N.ticket(t)
                        if _al(ti, bo, 4, "chart_with_upwards_trend" if fno_ else "arrow_up" if t["side"] == "LONG" else "arrow_down"):
                            told["open"].append(t["id"])
                    elif t["status"] in ("WIN", "LOSS") and t["id"] not in told["closed"]:
                        recent_ = str(t.get("closed") or "99")[:5] >= (now - timedelta(minutes=30)).strftime("%H:%M")
                        if t["id"] not in told["open"]:
                            if not (fno_ and recent_):          # an old trade (or a restart): do not replay it
                                told["closed"].append(t["id"])
                                continue
                            ti, bo = N.option_buy(t)            # opened and closed between two checks: the buy first
                            if _al(ti, bo, 4, "chart_with_upwards_trend"):
                                told["open"].append(t["id"])
                        if fno_:
                            ti, bo = N.option_sell(t)
                        else:
                            ti, bo = f"EXIT: {t['label']}", f"Closed at {t.get('exit')} ({t.get('why')}). Result {t['pnl_rs']:+,.0f} rupees. Close your position if you took the trade."
                        if _al(ti, bo, 4, ("moneybag" if t["status"] == "WIN" else "stop_sign")):
                            told["closed"].append(t["id"])
                status["alerts"] = {"on": N.enabled(), "sent_today": al_.get("sent", 0), "failed_today": al_.get("failed", 0), "held_today": al_.get("held", 0), "waiting": len(N.QUEUE), "lost": N.STATS.get("lost", 0), "error": N.STATS.get("error"), "last": al_.get("last", "")}
                save("notified.json", {**told, "open": told["open"][-300:], "closed": told["closed"][-300:]})
            except Exception as e:
                info["plan"] = f"error: {str(e)[:100]}"
        T["plan"] = round(time.time() - it0, 1)
        # one shared list of trades
        trades = unify_equity(eq) + xb["trades"]
        for t in trades:
            if t["status"] != "OPEN":
                archive[t["id"]] = t
        status.update(updated_at=now.isoformat(timespec="seconds"), updated_hm=now.strftime("%d %b %H:%M:%S"), loops=i + 1, sessions=ses,
                      note="Real-time Upstox prices for equities, NIFTY options and MCX; Kraken for crypto. Paper trades only." if token else "No Upstox token: delayed fallback prices.")
        if time.time() - last_slow >= 300:
            last_slow = time.time()
            sync_daily()
            migrate()
            if not (news_thread and news_thread.is_alive()):        # the slow fetches (news, world markets, NSE files) can take a while from a cloud address: never hold up the price loop for them
                def _slow(at=now):
                    for name_, fn_ in (("news", lambda: (lambda n2: (news.clear(), news.update(n2)) if n2 else None)(I.filings_news())), ("news_feed", lambda: I.update_news_feed(at)), ("ai_sync", lambda: ai_sync(at)), ("news_ai", lambda: news_ai(at)), ("review", lambda: review_day(at)),
                                       ("world", lambda: refresh_world(at)), ("smart_money", lambda: token and refresh_smart(at)), ("margin_reference", lambda: margin_reference(at)), ("indstocks_master", lambda: load_master()), ("noop", lambda: None)):
                        try:
                            fn_()
                        except Exception as e:
                            info[name_] = f"error: {str(e)[:80]}"
                news_thread = threading.Thread(target=_slow, daemon=True)
                news_thread.start()
        if token and time.time() - last_intra >= 60 and nonlocal_state.get("tick"):
            last_intra = time.time()
            try:                                   # today's 5-minute candles for every stock we hold or traded today, for the page's charts
                if intra.get("day") != today:
                    intra = {"day": today, "s": {}}
                key_of = key_of or {x["trading_symbol"]: x["instrument_key"] for x in U.instruments("NSE") if x.get("segment") == "NSE_EQ" and x.get("instrument_type") == "EQ"}
                want = sorted({t["symbol"] for t in nonlocal_state["tick"] if t["desk"] == "EQUITY" and t.get("symbol") and (t["status"] == "OPEN" or t["day"] == today)})[:45]
                for sy in want:
                    if sy in key_of:
                        intra["s"][sy] = U.intraday(token, key_of[sy], 5)
                extra = {"Nifty 50": IDX["nifty"], "Bank Nifty": IDX["banknifty"], "India VIX": IDX["vix"], "Sensex": IDX["sensex"], **{c["label"]: c["key"] for c in mcx_c}}     # the instruments in the strip at the top get charts too
                for nm, k in extra.items():
                    try:
                        intra["s"][nm] = U.intraday(token, k, 5)
                    except Exception:
                        pass
                for coin in (D.PAIRS if CRYPTO_ON else []):
                    try:
                        intra["s"][coin] = D.kraken_ohlc(coin, 5, 288)
                    except Exception:
                        pass
                save("intraday.json", intra)
            except Exception as e:
                info["intraday"] = f"error: {str(e)[:80]}"
        hm_ = now.strftime("%H:%M")
        if time.time() - nonlocal_state.get("tc_at", 0) >= (30 if now.weekday() < 5 and "08:30" <= hm_ <= "15:40" else 300):
            nonlocal_state["tc_at"] = time.time()
            try:                                                                # the one trade call on Desk TV
                trade_desk(now)
            except Exception as e:
                import traceback
                traceback.print_exc()
                status["desks"]["trade_call"] = f"error: {str(e)[:100]}"
        inbox_every = 20 if now.weekday() < 5 and "08:30" <= hm_ <= "15:45" else 60      # your decisions from the dashboard: read every 20 seconds in market hours
        if (load("live_orders.json", {}).get("summary") or {}).get("awaiting"):
            inbox_every = 15                                                    # an order waits for your approval: look every 15 seconds
        if time.time() - inbox_at[0] >= inbox_every and not (inbox_thread[0] and inbox_thread[0].is_alive()):
            inbox_at[0] = time.time()

            def _inbox(at=now):
                bad_ = None
                for fn_ in (ceo_inbox, ceo_commands):
                    try:
                        fn_(at)
                    except Exception as e:
                        bad_ = f"error: {str(e)[:80]}"
                status["desks"]["ceo_inbox"] = bad_ or f"read at {datetime.now(IST).strftime('%H:%M')}"     # a good read clears an earlier error
            inbox_thread[0] = threading.Thread(target=_inbox, daemon=True)
            inbox_thread[0].start()
        every_ = 60 if now.weekday() < 5 and "08:30" <= hm_ <= "15:35" else 600     # once a minute in market hours, every 10 minutes otherwise
        if time.time() - pulse_at[0] >= every_ and not (pulse_thread[0] and pulse_thread[0].is_alive()):
            pulse_at[0] = time.time()
            pulse_thread[0] = threading.Thread(target=pulse_scan, args=(now,), daemon=True)
            pulse_thread[0].start()
        if time.time() - macro_at[0] >= 60 and not (macro_thread[0] and macro_thread[0].is_alive()):
            macro_at[0] = time.time()
            macro_thread[0] = threading.Thread(target=macro_scan, args=(now,), daemon=True)
            macro_thread[0].start()
        if time.time() - charts_at[0] >= 60 and not (charts_thread[0] and charts_thread[0].is_alive()):
            charts_at[0] = time.time()
            charts_thread[0] = threading.Thread(target=build_charts, args=(now,), daemon=True)
            charts_thread[0].start()
        T["slow_and_intraday"] = round(time.time() - it0, 1)
        i += 1
        persist()
        T["persist"] = round(time.time() - it0, 1)
        if i == 1:
            status["first_iteration"] = T
            save("live_status.json", status)
        try:
            charts_tick(now)
        except Exception as e:
            status["desks"]["charts"] = f"error: {str(e)[:100]}"
        if token and now.weekday() < 5 and "08:40" <= hhmm < "09:15":
            try:
                preopen_tick(now, hhmm, today)
            except Exception as e:
                status["desks"]["preopen"] = f"error: {str(e)[:100]}"
        try:
            overnight_tick(now)
        except Exception as e:
            status["desks"]["overnight"] = f"error: {str(e)[:100]}"
        if token and ses["fno"] and q_idx:
            try:
                fast_tick(now, hhmm, today, q_idx, rows_now)
            except Exception as e:
                status["desks"]["fast_call"] = f"error: {str(e)[:100]}"
            try:
                quantum_tick(now, hhmm, today, q_idx)
            except Exception as e:
                status["desks"]["quantum"] = f"error: {str(e)[:100]}"
            try:
                coach_tick(now, hhmm, today, q_idx)
            except Exception as e:
                status["desks"]["coach"] = f"error: {str(e)[:100]}"
        if time.time() - last_pub >= PUBLISH_EVERY or fcall["pub"]:
            publish()
            last_pub = time.time()
            fcall["pub"] = False
        if time.time() + 5 >= end:
            break
        if new_code():
            print("new engine code on the branch: ending this run so a fresh one starts on it")
            break
        time.sleep(5)
    persist()
    publish()
    print(status["updated_hm"], status["desks"], "open", status["open"], "closed", len(archive))


if __name__ == "__main__":
    run()
    sys.exit(75 if CODE["new"] else 0)          # 75: new code, the workflow starts the next run at once

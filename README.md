# Balaji's Trading Desk

An algorithmic trading desk for **NSE Equity and NIFTY F&O**, run by AI agents on GitHub. It researches strategies, trades them on paper, shows everything on one dashboard, and sends real orders only after you approve.

**Dashboard:** https://balakodavati123-ops.github.io/Website-Rules/ (tabs open directly by link, for example `#bt` for Backtest and `#audit` for Audit).

---

## 1. The dashboard

**At the top**
- **Index cards:** NIFTY 50, Bank Nifty, Sensex and India VIX.
- **Ticker:** index moves, Brent crude, USD/INR, the dollar index, S&P 500 futures, the US 10-year yield, gold and the latest market headlines run continuously. Hover over it to pause. For crude, the rupee, the dollar and US yields, red means the move is bad for Indian shares.
- **Status chips:** whether prices are live, and whether each market is open.
- **⚡ Live prices on this device:** paste a read-only Upstox token to get tick-by-tick prices in your own browser. The token stays on your device.

Your main index is **NIFTY**. The desk is your brain; you are its hands: it reads the market, shows the move and its size, and you place the trade on INDmoney.

| Tab | What it shows |
|---|---|
| **Desk TV** (front page) | **The one trade**: the only options suggestion on the dashboard (section 4f): what to buy, sell, hold or wait for on your INDmoney account, the predicted open and close, the agents' votes and their records. The company's P&L today with its line through the day and a tile per desk. The **NIFTY heartbeat**: the predicted path to 15:30 (or through the next session), drawn from the past sessions most like today, redrawn many times a second. How it works is described under the table. **Attention**: world moves, alerts and headlines that can move Indian markets. **Big days ahead** (section 4c). **COO desk**: decisions waiting for you, with Approve / Reject. A breaking-news crawl. **⛶ Full screen** turns it into a wall screen. Below it, the live office floor. |
| **Overview** | **INDmoney · your account**: F&O buying power, today's P/L (booked and open), positions and charges, read from INDmoney every minute (setup in section 2). **Your next move**: one line from the one trade on Desk TV (it no longer makes its own suggestion), plus any caution or big-day card. **Open positions · INDmoney**: your real positions with Upstox prices and each one's EPM target and stop. **NIFTY right now · all factors**. **Orders today · INDmoney**. |
| **NIFTY Today** | **Big money**: what FIIs did with NIFTY futures each day (30 sessions), today's lean, what our test found, and NIFTY in every December since 2015. **The golden words**: the one trade's line from Desk TV (the live call is shown as context, not as a separate call), then the expected range, the resistance and support from option open interest, the put-call ratio, what world markets point to, India VIX, and any big day. The NIFTY chart with those levels drawn on it, the factors and the F&O desk's view. The paper desks' open trades and history moved to Audit. |
| **NIFTY 50** | **The 50 stocks inside the index.**<ul><li>**Heatmap:** boxes sized by weight and grouped by sector, green and up-arrow when a stock rises, red when it falls, with the % move and the NIFTY points it added or took away. A dot marks stocks with a headline today; tap a box for its headlines, drivers and day range.</li><li>**Summary:** how many of the 50 are up or down, and whether NIFTY's move is broad or carried by a few heavyweights (a narrow move is easier to reverse).</li><li>**Sectors:** the points each sector added or took away.</li><li>**Today's drivers:** crude, the rupee, US yields and rate fears, each mapped to the stocks it usually hits, with how those stocks are actually doing.</li><li>**Volume:** the NIFTY future's volume against what is usual for that time of day.</li></ul>Refreshed every minute. |
| **Option chain** | The live NIFTY option chain (21 strikes, order book, open contracts) with **EPM** for the rest of today, one session or to expiry (section 4). |
| **World** | A ring chart of how many NIFTY points each world market adds or takes away right now. Lists of what is **good** and **bad for Indian shares**. Caution chips for big moves, stale feeds and events within hours. A card per market (currency, energy, US, Asia, Europe, metals) with a 12-hour sparkline against NIFTY's last close. |
| **Backtest** | **Autonomous lab**: the lab's best multi-day strategies replayed on the last 45 sessions of NIFTY, one every 12 seconds. The chart explains itself: the strategy's rule in plain words at the top, its own indicator lines, every trade labelled BUY / SELL at the entry and OUT ±points ✓/✗ at the exit, the stop with its level, dates along the bottom, and the score (last 45 sessions and since 2022) on the chart. Below it are the research results, the approval queue, the backtester and the 1-minute database. |
| **Audit** | **Your INDmoney trades · audit trail** (section 4f): every recorded order grouped by day, each day opening and closing on a tap, with that day's net P&L; filters by day, side and contract; a bar per day; what is still open. Folded below: **paper desks** (practice trades by the agents, not your account): where the money came from, open trades, history and their audit. |
| **Live trading** | The Upstox order desk (section 3), kept on its own page until the agentic setup is built. |

**The NIFTY heartbeat, honestly:**
- **Today's line:** the day's 1-minute closes, then every live tick on your device (with ⚡ live prices on). It glows green above the open and red below, with the open, high and low marked.
- **The glowing path ahead is not a straight line.** The engine finds the 40 sessions since 2022 whose path so far looks most like today's
  (before the open: whose opening gap was most like the predicted one). It scales them to today's volatility and tilts them by the agents'
  combined view. The glowing path is the most typical of those 40 real sessions, ending at the predicted close, with a pulse running along it.
- **Around it:**
  - the other 39 sessions, drawn faintly (one at a time lights up);
  - shaded bands where half, and 8 in 10, of them went;
  - a bar at 15:30 with the 8-in-10 range for the close;
  - after the close, a dotted line from today's close to the **predicted open**;
  - the AI strategist's own path as a dotted violet line, when it has made one for that session;
  - a NEWS mark on the day's line whenever a headline or alert lands.
- **It is a range, not a promise.** Tested since 2022, the direction those similar days point to after the open is right only 50–52% of
  the time. The open is the predictable part (section 4f). If the one trade call is missing, the chart falls back to the older model
  (the live call, trend, news tone and world markets).

## 1b. The teams on the floor

| Team | What it does |
|---|---|
| **Scalping desk** | 1-minute VWAP pullbacks on the most liquid stocks. It also feeds its 1-minute reads to the intraday desk. |
| **Intraday desk · Equity + F&O** | Equity intraday trades (filings, headlines, gaps, momentum) and the day's NIFTY option trades (the 10:00 trade and the EMA9 / VWAP book), all closed by 15:15. It uses the scalping desk's timing. |
| **Swing & signals** | Multi-day equity positions with stops. |
| **F&O desk · positional** | Option structures held for days or weeks. |
| **Commodities watch** | No trading. It watches crude (Brent, WTI, MCX), gold, silver, copper and natural gas live, reports what each move means for Indian shares, and sends an alert on big moves. |
| **Market intelligence** | World markets before the open, institutional positions, option walls, the morning forecast. |
| **Strategy lab** | Backtests every strategy after each market close (workflow `research`, 17:11 IST on market days and Saturday morning). It builds new ones from combinations of rules, checks them on 2022–23, 2024 and 2025–26 after full costs and against random entries, and puts the ones that pass in your approval queue. |
| **Global news desk** | Reads the world's headlines (crude, the rupee, RBI and the Fed, wars and tariffs, fund flows), scores their likely effect on NIFTY, and runs the Attention panel on Desk TV. |

- The **crypto desk was closed on 28 Nov 2026**: no Kraken prices, trades or charts. Its past trades stay in the history.
- The **IPO desk's** people now run the Global news desk.
- The commodities desk no longer trades.

## 2. Connectors

They are stored as GitHub secrets: repository **Settings → Secrets and variables → Actions → New repository secret**.

| Secret | What it is | What it unlocks |
|---|---|---|
| `UPSTOX_TOKEN` | Upstox **Analytics** token (read-only, long-lived) | All market data: prices, candles, option chains, the 1-minute database. *Already set.* |
| `UPSTOX_EXEC_TOKEN` | Upstox **trading** access token for your own account (from the Upstox developer app; it expires daily at 03:30 IST) | Your wallet, holdings and positions on the Overview. Orders too, but only once live trading is switched on, from your static IP, with your approval on each order (section 3). |
| `NTFY_TOPIC` | Any long random name you make up, e.g. `balaji-desk-7q2x9` (keep it private) | **A phone alert for every option buy and every sell** (strike, price, lots, stop, result), plus exits, big-day alerts, your price alerts and everything the COO posts (his requests come with Approve / Reject buttons). Install the free **ntfy** app and subscribe to the same name. The Overview shows whether alerts are on and how many went out today. |
| `CLAUDE_CODE_OAUTH_TOKEN` | From `claude setup-token` on your Claude plan (no API bill) | The AI market brief, the plain-words thesis and the analyst rounds. |
| `INDMONEY_CLIENT_ID`, `INDMONEY_MPIN`, `INDMONEY_TOTP_SECRET` | From INDstocks: **API trading → Access tokens → set up TOTP**. Scan the QR code with your authenticator app, and keep the Client ID and the secret it shows once. | Your F&O buying power, positions and orders on the Overview and Audit, and the desk's sizing. The engine makes a fresh INDmoney token itself every morning after 07:00 IST, **until you change or delete these secrets**. |

- **INDmoney, the simple alternative:** paste a day's access token as `INDSTOCKS_TOKEN` instead. It expires at 07:00 IST the next morning.
- **Your MPIN and TOTP secret are as sensitive as your trading password.** They live only in GitHub secrets: never in the code, the dashboard or the published data.
- **One token at a time:** INDmoney allows one live token. Generating one elsewhere (another app) signs the engine out until its next try.
- **Why GitHub and not the browser:** INDmoney's API does not accept calls from web pages, so the dashboard can't hold the connection itself.

GitHub itself is the fourth piece. It is already in place: it hosts the dashboard, runs the engine every market day, and carries your decisions. **Approve from the dashboard:** tap **🔑 Approve from here** (top of the page) once per device and paste a GitHub key that can only open issues on this repository. From then on every Approve, Reject, Allow and Close now works inside the dashboard: it shows **Sent**, then the COO's reply, usually within 20 seconds in market hours. The key stays in that browser. Without it, the buttons fall back to opening GitHub. The engine obeys only you, the repository owner.

## 3. From research to real money: switching on live trading

**Your rules, built in:**
- **No order without your approval.** Every order waits for you, one at a time.
- **No order beyond your wallet.** Sizes come from the cash in your Upstox account, with no borrowed money.

Nothing reaches your broker until you finish the steps below.

### How one order happens
1. **A desk opens a paper trade.** If that strategy is allowed (step 5), the desk checks your Upstox wallet. It asks Upstox's margin calculator what one lot (or one share) costs, then cuts the paper size down to what **90% of your available cash** pays for, minus what other waiting orders have reserved. If not even one lot fits, nothing happens; the Live trading card says why.
2. **You get an order ticket** on your phone and on **Overview → Live trading**: what it buys, how many, the most it can cost and your wallet. It has **Approve** and **Reject** buttons.
3. **Approve** works right on the dashboard once the device is connected (section 2); otherwise it opens a filled-in GitHub issue to submit. Only your decisions count. The engine checks every 15 seconds while a ticket waits. **No answer within 5 minutes means the ticket expires and nothing is sent.**
4. **Just before sending, the desk checks again.** It re-reads your wallet and the price. If the price has moved more than 1% against the ticket, it cancels. Otherwise it sends limit orders, buy legs first. A spread's sell leg goes only after its buy leg fills, sized to what filled.
5. **An entry that has not filled within 60 seconds is cancelled.** The position is whatever actually filled.
6. **Exits go out automatically, with no second approval**, when the desk closes the paper trade (stop, target, time or your **Close now**), because closing only reduces risk. If an exit doesn't fill, it is re-priced up to 3 times. After that you get an urgent alert to close it in the Upstox app.

### One-time setup
1. **Phone alerts.**
   - Install the **ntfy** app and subscribe to your `NTFY_TOPIC` (the secret already used for alerts).
   - Order tickets arrive there with Approve / Reject buttons.
2. **A fixed (static) IP address. Upstox requires this.**
   - Since 1 April 2026, Upstox accepts API orders only from the static IP you registered. GitHub's own machines change IP every run, so real orders need **your own always-on Linux machine with a fixed public IP**. A small cloud server in Mumbai with a reserved IP is enough.
   - Register that IP in the Upstox developer portal: **My Apps → your app → Static IPs** (primary, plus an optional backup). You can change it once a week, and changing it logs out your token.
   - On that machine, install a GitHub runner: repository **Settings → Actions → Runners → New self-hosted runner → Linux**, and run the commands GitHub shows (they finish with `./svc.sh install` and `./svc.sh start`).
   - Then add the repository **variable** `ENGINE_RUNNER` = `self-hosted`. The engine then runs on your machine, from your IP.
   - **Safety for a public repository:** set **Settings → Actions → General → Fork pull request workflows → Require approval for all outside collaborators**. Code from strangers must never run on the machine that can trade.
3. **Upstox app and tokens:**
   - Create an app for algo trading in the developer portal and give it an **Algo name**. Save the name as the variable `EXEC_ALGO_NAME`; Upstox needs it on every order.
   - **Every morning**, log in and save the fresh access token as the secret `UPSTOX_EXEC_TOKEN`. It expires daily at 03:30 IST. It also feeds the wallet on Overview.
   - **For practice**, create a sandbox app and save its token (valid 30 days) as the secret `UPSTOX_SANDBOX_TOKEN`.
4. **Practice first.** Set the variable `EXEC_MODE` = `sandbox`.
   - Tickets, approvals and orders all work, but they go to Upstox's practice exchange and no money moves.
   - The wallet shown is your real one, so sizing is realistic.
5. **Allow a strategy.** On Overview → Live trading → **Strategies allowed to ask**, tap **Allow** next to a strategy (or **Stop**). Allowing lets it *ask*; every order still needs its own approval.
   - By default only strategies whose paper record is **READY FOR REVIEW** (100+ paper trades, 98% confidence the average trade makes money) can create tickets. **No strategy qualifies today.**
   - To allow one anyway, knowingly, set the variable `EXEC_GATE` = `ceo` and `EXEC_GATE_CONFIRM` = `I-ACCEPT-UNVALIDATED-STRATEGY`. The research (section 4) found that intraday strategies lose after costs, so please read it first.
6. **Real money.** Set `EXEC_MODE` = `live` and the secret `EXEC_LIVE_CONFIRM` = `I-UNDERSTAND-REAL-MONEY`. Without both, nothing real is sent.

Variables live under **Settings → Secrets and variables → Actions → Variables**; secrets under **Secrets**. A change takes effect at the engine's next run (or restart it from Actions → market-hours → Run workflow).

### Limits (variables, with defaults)
| Variable | Default | What it does |
|---|---|---|
| `EXEC_WALLET_USE` | 0.9 | Share of available cash the desk may use |
| `EXEC_MAX_ORDER_RS` | 50,000 | Most one ticket may cost |
| `EXEC_MAX_DAY_LOSS_RS` | 2,000 | Today's live loss that stops new tickets |
| `EXEC_MAX_OPEN` | 2 | Live positions open or waiting at once |
| `EXEC_APPROVAL_MINUTES` | 5 | How long a ticket waits for you |
| `EXEC_MAX_SLIP_PCT` | 1 | Price move against the ticket that cancels it before sending |
| `EXEC_FILL_TIMEOUT_S` | 60 | Seconds before an unfilled order is cancelled (entries) or re-priced (exits) |
| `EXEC_KILL` | (off) | `1` stops all new tickets and cancels waiting ones. Open positions still exit by the desk's rules. |

**Also:**
- Switching `EXEC_MODE` off never abandons a position: the desk still manages the exits of anything already at the broker.
- Commodities and crypto are never sent.
- Approval takes about 15–60 seconds. That suits trades held for hours (the 10:00 F&O trade, multi-day spreads), not 10-minute scalps.
- The INDmoney route (`backend/gateway.py`) has its own switch, `GATEWAY_MODE`, and stays a dry run.

## 4. What the research found (data: 3 Jan 2022 to 26 Nov 2026, real NIFTY 1-minute candles)

### Intraday: 2,112 strategies
- **How they were built:** 44 entry setups (EMA crossovers 5/13 … 20/50 on 3, 5 and 15-minute candles, RSI, VWAP, opening range, Supertrend, Bollinger, MACD, previous-day high/low, first 5-minute candle), each with 6 exit plans and 4 filters, and each also **faded** (the opposite trade, to profit where the taught version fails).

| Priced as | Picked on 2022–23 | Held in 2024 | Profitable 2025–26 |
|---|---|---|---|
| ATM option buy (your instrument) | 0 | 0 | 0 |
| Futures, NSE charges | 8 | 2 | 0 |
| Before any costs | 457 | 311 | 253 (random entries: 11 of 200) |

- **The edge before costs is real but small**, about 3–12 NIFTY points a trade. Costs are about 8–10 points a trade (option spread, time decay, ₹470 of futures charges), so intraday trading of these signals loses money.
- **No setting of any strategy reached 80% wins with a profit factor of 2** in any period.

### Your EMA crossover
- **Last 5 sessions:** EMA 9/21 on 5-minute NIFTY made money, 5 trades with 60% won and +₹3,354. This matches your experience.
- **Over 5 years:** 2,037 trades, 34% won, −₹3.67 lakh.
- **How often it wins:** it was profitable in 11 of 59 months and 82 of 257 weeks, so a good week like yours comes about one week in three.

### Multi-day: held across sessions until the opposite signal or a stop

| | Picked 2022–23 | Held 2024 | Profitable 2025–26 | Profitable in every period |
|---|---|---|---|---|
| 162 real strategies | 75 | 34 | **31** | 53 (33%) |
| 100 random-entry controls | 31 | 14 | 6 | 12 (12%) |

The best, traded as a deep in-the-money NIFTY option (estimate: 0.8 of the index move, about 4 points of time value a day):

| Strategy | Capital per lot | 2024–26, compounded | Worst drawdown | Won |
|---|---|---|---|---|
| EMA 9/21, hourly, trail 3 ATR | ₹3.5 L | ×2.15 | 20% | 42% |
| EMA 9/26, hourly, trail 3 ATR | ₹4 L | ×1.97 | 26% | 43% |
| MACD, 2-hourly, ATR stop | ₹4 L | ×1.80 | 23% | 44% |
| EMA 9/21 + ADX 20+, hourly | ₹4 L | ×1.76 | 22% | 44% |

- **"Capital per lot"** is 3.3 times the worst one-lot drawdown of 2022–23, so a bad streak costs about 30% of the account. One NIFTY lot swings more than ₹1 lakh in a bad streak; at ₹1 lakh per lot, accounts were wiped out in the test.
- **Compounding:** the account adds a lot for each multiple of that capital, so profits are reinvested every day instead of sitting idle.
- **Realistic return:** about 25–30% a year, with about a 20% drawdown. Not 70–80%.
- **The option figures are an estimate.** They must be checked on real option prices before any money goes in.

### Real option prices with your 2-lot rule (Oct 2024 to Nov 2026, every NIFTY weekly option, 1-minute candles)

Each trade buys at most 2 lots: calls on up signals, puts on down signals. Each trade uses the nearest weekly expiry with 3 or more trading days left, rolled before expiry day. The figures include slippage and full charges, and the account starts at ₹1,00,000.

| Strategy · structure | Trades | Won | PF | Net | Without the 5 best trades | Worst drawdown | Lowest account |
|---|---|---|---|---|---|---|---|
| MACD 2-hourly · **debit spread** (buy 1, sell 1 lot 200 out) | 103 | 38% | 1.58 | +₹92k | **+₹8.5k** | ₹23k | ₹88.8k |
| EMA 13/34 hourly · **debit spread** | 95 | 41% | 1.34 | +₹46k | −₹11k | ₹38k | ₹98.6k |
| EMA 9/21 + ADX hourly · **debit spread** | 90 | 38% | 1.35 | +₹44k | −₹17k | ₹26k | ₹93.8k |
| EMA 13/34 hourly · **1 lot + 1 opposite lot 200 out** (hedged pair) | 95 | 35% | 1.71 | +₹2.15 L | −₹98k | ₹69k | ₹64k |
| EMA 9/26 hourly · **2 lots at the money** | 132 | 34% | 1.68 | +₹6.18 L | −₹1.37 L | ₹1.87 L | ₹95k |
| EMA 13/34 hourly · **2 lots at the money** | 95 | 37% | 1.84 | +₹5.77 L | −₹1.54 L | ₹1.61 L | ₹87k |

- **Debit spreads fit ₹1 lakh.** About ₹5,500 is at risk per trade (at most ₹9,500), and the worst drawdown was ₹23–38k. The edge is modest: roughly ₹20–45k a year.
- **2 lots of bought options made the most**, ₹4–7 lakh in two years. But the drawdowns (₹1.6–2.2 lakh) exceed a ₹1 lakh account, and the profit came from a handful of big trend moves. Without the 5 best trades, every one of them loses. With ₹1 lakh, use 1 lot or a spread.
- **Your intraday EMA crossover on real prices** (5- and 15-minute, every structure): profit factor 0.36–0.98. It lost money in every version.
- **Both directions (1 call + 1 put):**

  | Entered | Profit factor |
  |---|---|
  | Every day | 0.52–0.63 |
  | After a narrowest-range day | 0.67–1.00 |
  | After a quiet first hour | 0.54–0.61 |

  There is no edge: time decay wins unless a big move is known in advance.
- **Hedging pays on multi-day trends, not intraday.** The opposite protective option helped the multi-day trades (smaller drawdowns), but made intraday trades much worse (profit factor 0.48–0.65), because over a few hours the protection only costs time value.

### The "EMA VWAP" reel (3-minute candles), on real option prices with 2 lots

| Rule | Trades | Per day | Won | PF | Net | Account low |
|---|---|---|---|---|---|---|
| Wick into VWAP rejected, with the trend (the reel's images) | 1,282 | 3.2 | 24% | 0.83 | −₹1.75 L | wiped |
| Wick into EMA9 or VWAP, with the trend | 5,993 | 12.2 | 23% | 0.75 | −₹10.8 L | wiped |
| VWAP wick → puts, EMA9 break → calls (as written) | 5,917 | 12.0 | 23% | 0.74 | −₹10.6 L | wiped |
| EMA9 × VWAP crossover | 1,167 | 2.6 | 30% | 0.86 | −₹1.53 L | −₹53k |

- **No edge even before costs.** On the futures, these entries lost 0.7–1.0 points per trade, so there is nothing for option costs to eat into.
- **The exit cuts most trades.** About 95% of trades end at the first 3-minute close back across EMA9, mostly as small losses. The rare trades that run to 15:20 are the only big winners.
- **Every variant loses.** The stop, skipping expiry day, the call side, the put side, and each year from 2024 to 2026 all lost money.
- **A 5-year check on the index (2022–2026) agrees.** The profit factor before costs is 0.97–1.10.
- **Why the reel looks convincing:** a reel shows chosen examples, while a backtest counts every signal.
- **Try it yourself:** both rules are in the Backtest tab as "EMA9 / VWAP wick rejection (reel)" and "VWAP wick puts / EMA9 break calls".

### EPM: the expected premium move, per strike (F&O tab → option chain → EPM buttons)
**What it shows:** for every strike, where the premium should be if NIFTY makes its expected move, over the **rest of today**, **one session** or **to expiry**.
- **Target:** the move goes in the option's favour (up for a call, down for a put).
- **Stop:** the same move goes against it.
- **If flat:** NIFTY doesn't move, so only time decay applies.
- **Reward / risk per lot:** the target and stop distances times the lot size.

Each open option trade on the F&O tab also shows its P/L if NIFTY rises, falls or stays flat by that move. Single-leg trades also show their EPM target and stop.

**How it is worked out (`backend/epm.py`):**
1. **The expected move** is one standard deviation: NIFTY × the at-the-money implied volatility × √time. About two days in three, NIFTY ends inside it.
2. **Each strike is repriced** with Black-Scholes at NIFTY ± that move, minus the horizon's time decay. Each strike uses its own volatility.
3. **Prices are taken off the forward NIFTY**, which is implied by the at-the-money call and put. Pricing off spot made calls look cheap and puts dear.
4. **Time counts in trading minutes**, so weekends add no decay.

**Tested on real NIFTY weekly option prices, 522 days, Oct 2024 – Nov 2026 (`quant/run_epm_exits.py`):**
- **EPM predicts the premium well.**
  - For the move NIFTY actually made between 10:00 and 15:15, the predicted premium change matched the real one with a **0.97 correlation**.
  - The typical error was **about 5.5% of the premium** (about 10 points), and about 7% on big-move days.
  - Real premiums ended about 5 points higher than predicted on average, so the model's intraday decay is slightly too fast.
- **But the expected move rarely happens within the day.**
  - NIFTY reached the full rest-of-day move upward on **11%** of days and downward on **13%**.
  - The option prices imply about **32% per side**. Options are priced for more movement than NIFTY usually delivers, which is why buying them tends to lose.
- **Exiting at EPM, buying 1 lot at the money at 10:00, out by 15:15, after full costs:**

  | Exit rule | Call every day | Put every day | Desk's 10:00 direction (morning move) |
  |---|---|---|---|
  | Hold to 15:15 | PF 0.79, −₹1.99 L | PF 0.88, −₹96k | PF 0.87, −₹80k |
  | Desk rule today: +50% / −35% | PF 0.85, −₹1.41 L | PF 0.89, −₹89k | PF 0.89, −₹67k |
  | **EPM: target 1 move, stop ½ move against** | **PF 0.87, −₹1.18 L** | **PF 0.91, −₹73k** | **PF 0.92, −₹43k** |
  | EPM: target 1 move, stop 1 move | PF 0.86, −₹1.31 L | PF 0.88, −₹99k | PF 0.91, −₹50k |
  | EPM: target ½ move, stop 1 move | PF 0.80, −₹1.62 L | PF 0.90, −₹65k | PF 0.85, −₹73k |

- **Reading the table:**
  - "Target at the full expected move, stop at half a move against" beats today's +50% / −35% rule in all three columns. It cuts the loss on the desk's own 10:00 direction trade by about a third.
  - **Every exit rule still loses**, because the entry has no edge and the options are priced for moves that rarely come. EPM is a better way to set a target and a stop; it does not make buying options profitable by itself.
- Data status: VERIFIED_HISTORICAL (Upstox expired-option 1-minute candles). Results: `quant/results/epm_exits.json`.

### Switching strategy by the month's market and by big days (real option prices, Oct 2024 to Nov 2026)

**The question:** does it pay to pick a different NIFTY option trade for each kind of market (trending up, trending down or sideways over the last month) and for big news days?

**How it was tested (`quant/run_combo.py`, results in `quant/results/combo_strategy.json`):**
- **Menu:** 180 intraday rules a day from the real-price ledger: buy the at-the-money straddle, two leaning straddles, one option with the morning move or one against it; 4 entry times; 9 target/stop pairs; out by 15:20. One lot, slippage and full charges.
- **Market type, known before the trade:** the last 20 sessions. Trending when NIFTY moved efficiently in one direction (the top third of Jan 2022 to Sep 2024), otherwise sideways. 384 sideways days, 96 trending down, 39 trending up.
- **Big days:** RBI policy (13), the session after a US Fed decision (18), Budget (2), and news-shock opens where NIFTY was 1%+ from the previous close at 09:20 (34).
- **Days to expiry:** 0, 1–2, 3–4.
- **Walk-forward:** each month chooses a rule (or no trade) for each cell using only earlier months. Tested Apr 2025 to Nov 2026 (401 days).

| Version (out of sample) | Trades | Won | Profit factor | Net | Without the 5 best of each year | Worst drawdown | Lowest account (from ₹1 L) |
|---|---|---|---|---|---|---|---|
| One rule for every day | 324 | 45% | 0.90 | −₹39.9k | −₹1.08 L | ₹70.9k | ₹58k |
| India VIX mode × DTE (earlier study) | 253 | 45% | 0.97 | −₹9.2k | −₹79.7k | ₹47.8k | ₹74k |
| Last month's market type × DTE | 283 | 40% | 0.84 | −₹57.7k | −₹1.23 L | ₹70.1k | ₹41k |
| The same, no trade on big days | 227 | 44% | **0.98** | −₹5.3k | −₹69.2k | ₹68.3k | ₹33k |
| The same, big days get their own rules | 268 | 43% | 0.96 | −₹12.6k | −₹76.5k | ₹72.2k | ₹29k |
| Market type × VIX mode × DTE | 175 | 36% | 0.72 | −₹70.7k | −₹1.32 L | ₹78.8k | ₹26k |
| This month's type known in hindsight × DTE (not tradable) | 291 | 45% | 0.89 | −₹44.7k | −₹1.21 L | ₹68.4k | ₹43k |

**Worst drawdown by days to expiry, one lot (net in brackets):**

| DTE | Buy the ATM straddle at 09:20, +50% / −35% (whole period) | Buy one option with the morning move, 09:20 (whole period) | Best combination: market type, no trade on big days (out of sample) |
|---|---|---|---|
| 0 (expiry day) | ₹86.8k (−₹76.4k) | ₹30.0k (−₹16.1k) | ₹19.7k (−₹10.6k) |
| 1 | ₹66.1k (−₹58.3k) | ₹26.7k (+₹2.1k) | ₹16.0k (−₹7.9k) |
| 2 | ₹67.2k (−₹39.5k) | ₹21.1k (+₹44.6k) | ₹28.6k (+₹5.1k) |
| 3 | ₹62.3k (−₹49.6k) | ₹48.3k (−₹27.0k) | ₹22.6k (+₹2.6k) |
| 4 | ₹52.9k (−₹40.6k) | ₹39.6k (−₹37.3k) | ₹10.2k (+₹5.6k) |

**What it shows:**
- **No combination made money out of sample.** The best was close to break-even (profit factor 0.98). Without its 5 best trades of each year it lost ₹69k, and the account fell to ₹33k on the way.
- **Knowing the month's type does not help, even in hindsight.** The rule that worked best in past sideways (or trending) months did not repeat in the next one, so the differences between cells were mostly luck.
- **Expiry day has the deepest drawdowns for option buyers** (₹87k for a bought straddle). That rule drew down ₹53–87k at every DTE.
- **Big days need caution, not a special trade.** On RBI days NIFTY moved only 0.26% from 09:20 to 15:20 (normal days 0.37%), because the news was priced in: a bought straddle won on 3 of 13 RBI days. News-shock opens kept moving (0.63%), but bought options still lost. "Buy against the morning move after a Fed decision" won 6 of 11 days, too few to trust, and the walk-forward big-day rules did not help.
- **Selling the straddle (research only; naked selling is against the desk's rules):** the plain 09:20 sale (take profit at 35% decay, stop at a 50% rise) made +₹88k, profit factor 1.14, 63% won. But all of it came in 2025 (late 2024 −₹1.5k, 2026 −₹3.9k), and without the 5 best trades of each year it was −₹1.3k. All 36 selling variants made money from Oct 2024 to Sep 2025, but only 16 of 36 since Oct 2025. It also needs far more margin than a ₹1 lakh account. A hedged version (iron fly) has not been tested yet.
- **Limits:** two years of data and only 13 RBI days. This covers intraday option trades only; the multi-day trend trades are stored as summaries, not trade by trade, so they were not split by market type.

### About "70–80% profits" on social media
- Posts show winners and leave out the losers.
- SEBI's study: **91% of individual F&O traders lost money in FY24**, and 93% over FY22–FY24.
- The desk's aim is a measured edge with controlled risk, not screenshots.

## 4b. The live macro read: what is moving NIFTY and Sensex

Before 27 Nov 2026 the F&O call was only the morning's move from the open, decided at 10:00. It ignored crude, the rupee and world markets. On 27 Nov it said **Up**; NIFTY closed **−1.07%** (Sensex −1.17%). That day crude jumped after a Houthi attack on a Saudi refinery, the rupee fell to 92.62–92.98, and bets on a large RBI rate hike lifted bond yields. The call is now rebuilt **every minute, all day**, from every factor below.

**What it watches**
- **World, about every 2 minutes (Yahoo Finance):** USD/INR, Brent and WTI crude, the US dollar index, S&P 500 and Nasdaq futures, Nikkei, Hang Seng, Shanghai, Euro Stoxx, gold, the US 10-year yield and US VIX.
- **India, real time (Upstox):** NIFTY, Sensex, Bank Nifty, India VIX, how many NIFTY 50 stocks are up or down, the heavyweights' share of the move, and sector groups that react to crude, the rupee and rates (oil marketers, oil producers, paints and airlines, IT, big banks, autos, metals, consumer staples, pharma). Also MCX crude live: it stands in for Brent when Yahoo's Brent stops updating, as it did on 27 Nov (a US holiday).
- **News:** today's headlines grouped into crude, the rupee, RBI and rates, the Fed and US markets, war and sanctions, fund flows and India's economy, with how many read as bad or good.

**How factors are weighted (measured on 888 days, Jan 2022 – Nov 2026; `quant/run_macro_research.py`)**

| Factor (same day) | NIFTY move per 1% move in it | Strength |
|---|---|---|
| Dollar in rupees (rupee weaker) | −0.35% | strong |
| US dollar index | −0.17% | medium |
| S&P 500 (previous night) | +0.16% | weak |
| Nikkei 225 | +0.14% | strong |
| Hang Seng | +0.09% | strong |
| Gold | −0.06% | medium |
| Brent crude | −0.01% | not significant |

- Together, world markets explain about **a fifth** of NIFTY's daily moves. The rest is India's own news and money flows.
- **Crude on its own has been a weak guide.** On the 155 days since 2022 when Brent rose 2% or more, NIFTY fell on 54% of them (average −0.10%). Crude hurts mostly through the rupee and through RBI's response.
- **Big days in other factors:**

  | Big move | Days | NIFTY fell on |
  |---|---|---|
  | Nikkei down 2%+ | 55 | 82% |
  | S&P 500 down 1.5%+ the night before | 65 | 74% |
  | Hang Seng down 2%+ | 64 | 72% |
  | Rupee weaker by 0.35%+ | 91 | 55% (average −0.23%) |
  | Rupee stronger by 0.35%+ | 72 | 39% (average +0.49%) |

**The call and how often it is right** (tested; `quant/run_macro_intraday.py`, 481 days)
- **Before 09:15:** the pre-open model (last night's US close and US VIX, yesterday's crude, rupee, dollar and yields). Fitted on 2022–24 and tested on 2025–26, it got the day's direction right **55 times in 100**, and **61 in 100** when it expected a move of 0.3% or more. It says nothing useful about the move after the open (47 in 100).
- **09:15–15:30:** world markets' pointed move plus NIFTY's own move so far.
  - **When they agree, the call is that direction.** Right about the rest of the day 50 / 56 / 58 / 56 times in 100 at 10:15 / 11:15 / 12:15 / 13:15.
  - **When they disagree, there is no call.** No edge was found.
  - **When only one is strong:** right 53–56 times in 100.
- **Every call shows its measured rate.** These are small edges. No set of factors calls NIFTY's direction reliably, and anyone claiming 80%+ is not measuring.
- **On 27 Nov the new read would not have said Up.**
  - Asia was up about 2%, so world prices alone pointed to about +80 points.
  - NIFTY was falling and the rupee was weak, so the call was **No clear direction**.
  - The panel listed India's own bad news on crude, RBI and war (8 bad and 2 good headlines) and showed that world markets explained none of the fall.
- **Alerts (to the phone, 07:00–15:45):** each fires once per level per day.
  - Brent or WTI moves 2%+ (or 4%, ...); USD/INR moves 0.35%+; the dollar index moves 0.6%+; S&P futures move 1%+; Nikkei or Hang Seng moves 2%+; US VIX moves 10%+.
  - The rupee hits a record low.
  - World markets point to a NIFTY move of 0.5%+.
  - The live call turns Up or Down.
- **The desk's 10:00 trade is unchanged.** It still follows its own tested rule. The dashboard shows its tilt next to the live call. Changing what the desk trades on would need its own backtest and your approval.

### Caution mode: a shock building against Indian shares (added after 2 Dec 2026)

On 2 Dec NIFTY fell 223 points (about 350 at the low) on tanker attacks in the Strait of Hormuz, Brent +5%, a weaker rupee and higher US yields.
- **What the desk saw:** the price watch caught it. Brent and WTI were up overnight, the 09:15 live call said **NIFTY down**, and alerts fired for crude (+4%, then +7%) and the rupee.
- **What it missed:**
  - **The headlines.** The headline filter matched "attack" but not "attacks", and had no rule for Hormuz, tankers, vessels, crude spikes, the rupee or US yields, so the story never reached the news themes.
  - **The trades.** The EMA9/VWAP book is purely technical: it bought calls twice in the afternoon of a falling day.
  - **You.** Phone alerts are off until `NTFY_TOPIC` is set (section 2).

**What changed:**
- **Headline rules:**
  - attacks (plural), Hormuz, tankers, vessels, shipping, mines, the Red Sea and the main actors;
  - crude up or down, the rupee weak or strong, US yields and the Fed;
  - ceasefire and de-escalation.

  The shock categories count as bad news for Indian shares. A full day of headlines is kept (150 high-impact, 800 raw).
- **Caution mode** (`macro.caution`) is computed every minute from moves since NIFTY's last close and today's shock headlines:
  - **HIGH:** two of these moves, or one plus two shock headlines;
  - **WATCH:** one move, or three shock headlines;
  - **the moves:** Brent or WTI +2%, the rupee −0.3%, the dollar index +0.5%, the US 10-year yield +1.5%, US VIX +8%, S&P −1% or Nasdaq futures −1.2%.

  On 2 Dec it would have been HIGH from about 09:32.
- **When it trips:**
  - a red banner appears on every tab, and a caution card leads "Your next move";
  - an urgent phone alert goes out;
  - **the EMA9/VWAP book stops buying calls unless the live call is up**, and logs each skipped signal so its effect can be measured. On 2 Dec that would have skipped both losing call buys (−₹1,319).
- **Not changed:** a shock does not by itself make the desk buy puts. The live call (right about 55 times in 100) and the books' own rules still decide.

### Inside NIFTY: the 50 stocks, and what volume says (added 2 Dec 2026)

**How the index is read from inside** (`backend/nifty50.py` → `docs/data/nifty50.json`, every minute):
- **The calculation:** each stock's move × its weight gives its NIFTY points.
- **Weights:**
  - NSE's factsheet (30 Nov 2026) gives the top ten and the sector totals exactly;
  - the other forty are estimated inside their sector's total and marked approximate on the page;
  - weights drift with prices, as in the real index.
- **Check on 2 Dec:** the 50 stocks added up to −215 points against NIFTY's −223.
  - 38 of the 50 fell.
  - IT took away 51 points, banks 48, oil and gas 32 and telecom 32.
- **Drivers mapped to stocks:**
  - **crude:** airlines, paints, autos, cement and FMCG fall; ONGC and Coal India gain;
  - **a weaker rupee:** IT and pharma gain, importers and the big banks fall;
  - **US yields:** IT and the big banks fall;
  - **rate fears:** banks, lenders and autos fall.

  These are the usual effects, shown next to what the stocks actually did.

**Volume** (`quant/run_volume.py`: the near-month NIFTY future, 496 sessions, Sep 2024 to Nov 2026):
- **Why the future:** the index has no volume. The future's volume now shows under the NIFTY Today chart, under the Desk TV heartbeat and on the NIFTY 50 tab.
- **"Thin" and "heavy" are relative:** they compare the last 15 minutes with what is usual for that time of day (`docs/models/volume_profile.json`).
- **The test:** does a 15-minute push of 0.25% or more continue over the next hour?

| Volume behind the push | Pushes | Carried on |
|---|---|---|
| Thin (under 0.8× usual) | 33 | 67% |
| Normal | 114 | 49% |
| Heavy (over 1.3× usual) | 313 | 46% |

- **The textbook rule did not hold on NIFTY:** big pushes nearly always come with heavy volume, and heavy volume did not make them more likely to continue. "Rising on thin volume, so temporary" did not hold either, though the thin sample is small.
- **On the desk's EMA9/VWAP option trades:** profit factor 0.90 on heavy volume vs 0.85 on thin, too small a difference to act on.
- **So volume is shown as context and is not a trade filter.** The lab will re-test it as data grows.

### IV rank: cheap or expensive options, and which strike (added 3 Dec 2026)

**The data:** our own real NIFTY option prices only (`quant/run_ivrank.py`, Oct 2024 to Dec 2026), no Bloomberg.
- **Each session's reading:** the at-the-money IV at 10:00, from the nearest weekly that doesn't expire that day.
- **Ranking:** today is ranked against the last 250 sessions. Under the 30th percentile is "cheap", over the 70th is "expensive".
- **Where it shows:** a gauge on the Option chain tab and a line in the golden words.
- **Keeping it current:** the engine adds its own 10:00 reading each day (`iv_live.json`).

| IV that day | Days | NIFTY moved more than priced | Buy call + put, 10:00 to 15:15 | Buy one side (morning direction): ATM / 100 ITM / 100 OTM |
|---|---|---|---|---|
| Cheap | 166 | 20.5% | PF 0.59 | 1.05 / 1.01 / 0.96 |
| Middle | 137 | 17.5% | PF 0.66 | 0.86 / 0.90 / 0.90 |
| Expensive | 126 | 13.5% | PF 0.66 | 1.21 / 1.22 / 1.20 |

**What it means:**
- **NIFTY moved only about half of what option prices expected,** whatever the IV level. **Buying a call and a put together lost in every bucket.**
- **For strikes:** at the money or one strike in the money; out of the money was never better.
- **Cheap IV is better value,** since moves beat the price more often, but not enough on its own to make buying pay.
- **Buying one side did better on expensive-IV days,** in both halves of the period. Those days were mostly in 2026, though, when this style did better generally, so IV level and the year are tangled. It is shown, not traded on.

### Option writers' OI: does it tell where NIFTY will close? (added 4 Dec 2026)

**The data:** the Upstox option chain already carries NSE's open interest (OI) for every strike, live, so no NSE data feed or NSE MCP is needed. NSE's website also blocks automated access, and its terms don't allow scraping.

**The test** (`quant/run_oi.py`, real NIFTY weekly option candles, which include each strike's OI minute by minute):
- **Coverage:** 328 sessions with full strike data, Oct 2024 to Nov 2026. Upstox rate-limited the rest; re-run without `--cached` to fill in.
- **What was measured:** at 10:30, 12:30 and 14:30, the put wall, call wall, max pain, today's fresh writing and PCR, each checked against the 15:29 close.

| Non-expiry days | 10:30 | 12:30 | 14:30 |
|---|---|---|---|
| Close between the put wall and call wall | 71% | 78% | 87% |
| Band of the same width centred on NIFTY | 79% | 90% | 97% |
| Close moved toward max pain | 46% | 45% | 51% |
| Average miss of "close = max pain" | 132 pts | 125 pts | 108 pts |
| Average miss of "close = NIFTY now" | 93 pts | 66 pts | 38 pts |

- **Expiry days look the same** (about 60 each).
- **PCR:** above 1.2 led to a higher close 33–58% of the time; below 0.8 led to a lower close 47–57%.
- **The verdict:** OI shows where writers sit, which is mostly around where NIFTY already is. It did not predict the close better than NIFTY's own position. Max pain was a worse guess than "no change" at every hour.

**On the dashboard:** the **Option writers' map** (Option chain tab) still shows each strike's put and call OI and today's fresh writing. It marks the walls and max pain as levels to watch, with these measured numbers next to them.

### Event agent, breakouts and the day's range (added 5 Dec 2026)

**RBI days, banks vs lenders** (`quant/run_rbi_sectors.py`, Upstox 1-minute prices, the 10 rate changes since 2022):
- **4 Dec 2026 (+50 bp, against the 25 expected):** banks were +1.0% 15 minutes after the decision and +1.6% after an hour. Lenders (NBFCs) were flat, then −1.0% by the close.
- **Across all 10 decisions:** "banks beat NBFCs after a hike (NBFCs after a cut)" held 6–7 times out of 10. After a hike, banks were up an hour later 4 of 7 times.
- **So a playbook is a lean, not a certainty.**

**The event agent** (`backend/event_agent.py`, every minute) reads each headline and maps it to a playbook:
- RBI hike → banks vs NBFCs;
- RBI cut → the reverse;
- US yields jump → banks vs IT;
- crude spike or Gulf shipping attack → oil producers vs airlines, paints and oil marketers.

It signals **only when prices confirm**: the "long" stocks must beat the "short" stocks by 0.3% within 20 minutes of the headline.
- **When it confirms:** it sends an urgent phone alert (with `NTFY_TOPIC`) and shows the event on the Overview with the strongest and weakest names and an exit rule.
- **Scoring:** every signal is scored 60 minutes later and at the close (`event_signals.json`).
- **Alerts on your device:** "🔔 Notify me on this device" (Overview) gives a pop-up and a chime for every desk option buy and sell, every confirmed event and every HIGH caution, while the page is open.

**Breakout or chop** (`quant/run_breakout.py`, NIFTY and India VIX daily since 2015, real option prices since Oct 2024):
- **How often:** NIFTY breaks last week's high or low on 55% of days.
- **India VIX doesn't tell which days:** 56% / 57% / 52% from low to high VIX. High VIX does mean bigger ranges (1.4% vs 0.8%).
- **Other signals:**
  - a narrow previous week leads to more breakouts (61% vs 47%), but smaller ranges;
  - the Choppiness Index adds nothing.
- **A straddle (09:20 to 15:15) lost overall** (profit factor 0.65). **Even on days that did break out it only broke even (1.07),** and no VIX, gap, range or chop bucket lifted it above 1.

**Writers' OI and the day's range** (`quant/run_oi.py`, 328 sessions):
- **OI predicts how far, not which way.**
- **Wall width:** with the call and put walls far apart, NIFTY travelled further for the rest of the day.
  - at 10:30: 0.84% vs 0.59% on normal days;
  - on expiry days: 1.0% vs 0.5%.
- **Spread of OI:** OI spread across strikes (not packed within 200 points) meant 0.88–0.99% vs 0.55–0.68%.
- **On the dashboard:** the Option writers' map shows this as a live "range read".

**Backtest tab:**
- **The list:** now a compact list of the strategies the lab built (all option buying). Each shows its win rate on bullish (call) and bearish (put) trades, trades tested, profit factor, net result and capital; tap a row for the rest.
- **Selling:** none within ₹30,000 capital and a ₹5,000 worst loss has been tested yet.
- **Everything else** (replay chart, approval queue, backtester, data) is folded under "Research tools".

**Masters:** the retail-traders tab is removed.

### NIFTY 50 pro chart and the "trapped buyers" test (6 Dec 2026)

**The chart** (NIFTY Today, top) is drawn with TradingView's open-source Lightweight Charts library (v4.1.3):
- NIFTY candles at 1, 3, 5 or 15 minutes;
- the NIFTY future's volume (bright when 1.5× the recent average);
- EMA 9 and EMA 21 with crossover markers;
- price lines for the EPM resistance zone and "breakout above", the support zone and "breakdown below", the previous close, the call and put walls, and the day's high and low;
- the agent's target, stop and projected path when it has a position;
- markers for the desk's and the agent's entries and exits;
- **bull and bear trap markers.**

**Under the chart**, a situation panel shows the trend (EMA 9 vs 21 and price), volume against its recent average, the IV level, the chance of closing beyond the range, and a **best fit now** verdict:
- a range day: stand aside;
- a trend with options not expensive: a hedged buy on pullbacks to EMA 21, never on breakouts;
- expensive options: only if the agent prices positive expectancy;
- a CAUTION: no calls.

It also shows the agent's latest signal or skip reason.

**Traps** (`quant/run_traps.py`, NIFTY 1-minute, Oct 2024 to Dec 2026):
- **The definition:** the day's high or low broken by a close, then a close back inside within 5 minutes.
- **After 237 bull traps and 297 bear traps,** the next 30–60 minutes continued in the breakout's direction 48–50% of the time.
- **Breaks that held** continued 50–53% of the time; the average moves on both were about ±0.02%.
- **What it means:** neither a trap nor a held break predicts the next hour, so the chart's rule is simple: **do not chase breaks of the day's high or low.**

### Gamma index (GEX) and "next high / next low" calculations, tested (6 Dec 2026)

**GEX** (`quant/run_oi.py`, 328 sessions of real NIFTY option prices with per-strike OI):
- **The claim:** high dealer gamma means choppy days; low gamma means room to break out.
- **The test:** each strike's gamma comes from its own option price; net GEX uses the dealers-long-calls, short-puts convention, alongside total gamma.
- **Total gamma:** low-gamma days did have bigger ranges, 0.95% vs 0.54% after 10:30. But those were simply high-IV days (16% vs 10%). Measured against what the options priced, the range was the same in every group (0.99–1.05).
- **Net GEX:** no difference either (0.98 / 1.07 / 1.00). High GEX had slightly fewer closes beyond the day's range (62% vs 67%), which is within noise.
- **Verdict:** GEX adds nothing beyond implied volatility, which the expected-move (EPM) engine already uses.

**Next high after a fall, next low after a rise** (`quant/run_swings.py`, NIFTY 1-minute, 0.25% swings, Oct 2024 to Dec 2026): the Fibonacci 1.272 and 1.618 extensions, the AB = CD measured move and a retest of the last extreme were each compared with a random walk's chance of reaching the target before the pullback low (or high).

| Target, setups resolved before the close | Next high | Next low |
|---|---|---|
| Retest of the last extreme | 75.9% hit vs 78.4% random | 77.3% vs 76.9% |
| 1.272 extension | 60.2% vs 54.6% | 60.8% vs 56.1% |
| 1.618 extension | 44.0% vs 38.5% | 39.3% vs 39.9% |
| AB = CD | 51.0% vs 46.5% | 52.6% vs 48.1% |

- **The verdict:** every difference is within noise; anything inside about ±9 points is noise at 100–150 cases.
- **A faint hint:** the 1.272 extension and AB = CD came out about 5 points better on both sides. It is not enough to trade, but it is tracked as the data grows.
- **Not resolved by the close:** about 30–40% of setups.

### Exit plans for the options you hold, with the odds of each price (8 Dec 2026)

**What you get.** For every NIFTY call or put you hold in INDmoney, the desk writes an exit plan within a minute and sends it to your phone:
the stop, the time stop, and the chance the option trades at your buy price, +30%, +50%, +100% and +200% before expiry, and before the stop.
It then sends one alert per event: stop traded, time stop (15:05 on the session before expiry, if still out of the money), expiry-day
warning at 12:30 for an out-of-the-money option, and "back at your buy price". **Alerts only: nothing places, changes or cancels an order.**
Dashboard: Overview → *Exit plan · the options you hold* (and the Target / Stop columns of your INDmoney positions).

**The plan** (backend/exit_plan.py): stop 40% below the plan price; no fixed target; at 15:15 on the session before expiry day, sell if the
option is out of the money then, keep an in-the-money one with its stop. An option first seen on expiry day: stop 30%, sell at +30%, out by 15:15.
The plan price is your buy price while the option is within 15% of it; otherwise the price when the desk first saw it. What you paid does not
change what the option does next, so the odds always start from the price now.

**How it was chosen** (quant/run_exit_plan.py, docs/models/exit_model.json): 22,977 option buys on real Upstox 1-minute option prices,
114 weekly expiries from Oct 2024 to Dec 2026: calls and puts from 200 points in the money to 400 out, bought at 09:30, 11:30 and 13:30 on
each of the last five sessions, full charges and slippage. 420 combinations of target, stop, time stop and protection, plus the plan above
tested whole, each on the first half (to 15 Oct 2025) and the second half separately.

| Exit plan | Avg a trade, first half | Second half | ₹ a lot, second half | Profit factor |
|---|---|---|---|---|
| **Desk plan** (above) | **+1.4%** | **−2.3%** | −468 | 0.81 |
| Desk plan with a 30% stop | −0.2% | −1.9% | −345 | 0.84 |
| Desk plan + sell at +100% | −5.0% | −4.5% | −413 | 0.82 |
| Desk plan + stop to cost after +50% | +0.4% | −3.6% | −376 | 0.81 |
| Always out before expiry day | −4.7% | −2.3% | −313 | 0.86 |
| Stop 40% only, no time stop | −0.2% | −3.9% | −507 | 0.80 |
| Hold to expiry | −10.6% | −17.6% | −963 | 0.76 |

What held in both halves:
- **Holding to expiry was the worst choice in all 16 situations** (sessions left × strike). Worst: out-of-the-money options carried into
  expiry day (bought 200+ points out on expiry day and held: −59% and −81%; with the plan: −14% and −16%, mostly charges on cheap premiums).
- **A stop on the premium did most of the work.** A fixed profit target made results worse: it sells the few big winners that pay for many small losses.
- **No exit plan turned random option buys into a profit.** The exit decides how much a wrong trade costs; the edge has to come from the entry.
- **Fine-tuning per situation did not survive.** Of 16 situations, the best of 420 plans picked on the first half held up on the second half in
  only 3. So the desk uses one plan everywhere and gives the odds for your option's exact state instead.
- A 40% stop is wide for a reason, and it still trades often: an at-the-money weekly option five sessions out touched −40% at some point
  in 82% of cases. The odds table shows this for every state, so you know what you are signing up for.

The odds table: 70 states (sessions to expiry 1–5 × morning/afternoon × 7 distances from NIFTY), each from 62 to 452 cases, with the chance of
touching each level up and down and of reaching a level before a stop. Cases in the same expiry week share price paths, so treat them
as a few hundred loosely independent weeks, not thousands. Not conditioned on events (Fed, CPI, RBI) or India VIX: on a big-event week the
real odds of a large move are higher than shown. Refresh by hand: `python quant/run_exit_plan.py` (needs the option-price cache).
Your plan and alert state are written to docs/data/exit_plan.json, next to broker.json, which already shows your positions publicly.

**Position coach (added 9 Dec 2026): green / red alerts and what to do.** For each NIFTY option you hold:
- **Turned green / Turned red:** a phone alert when your P&L after charges to sell (₹20 an order, STT, exchange fees, GST) crosses
  zero. A band of ₹100 or 0.5% of what you paid (whichever is bigger), a 10-minute gap and at most 6 a day for each position stop it
  from flickering around cost.
- **Recommendation:** HOLD, HOLD, CAUTION or SELL, with the reasons, in every alert and on the Overview card.
  - **SELL** comes only from the tested plan: the stop traded (and stays SELL even if the price comes back), the time stop, the
    expiry-day target, or out of the money after 14:30 on expiry day.
  - **Market signs** are listed with what is known about each: NIFTY's move today and since the open, the desk's live call, the
    pre-open lean (right about 56% of tested days), India VIX, caution mode, and the desk's own trade setups. Three or more against
    and none for turns HOLD into **HOLD, CAUTION**. They never make it SELL or BUY MORE: none has a tested edge on direction after 09:15.
  - **Event risk:** a Fed or RBI decision within 30 hours is flagged with the measured result (India VIX fell the session after 69%
    of 39 Fed decisions, against 52% of normal days, which cheapens bought options).
  - **Never averaging down:** adding to a losing option is not recommended; holding losers was the costliest choice in the tests.
    When the option is green, the coach says so plainly: selling winners early did worse than holding with the stop.
- **Position checks** at 09:30, 13:00 and 14:45, and an alert when the recommendation changes (at most 4 a day, 30 minutes apart).
- **Buy ideas** stay with the decision engine (section *Decision engine* below): its setups arrive as their own alerts, in the JSON
  format chosen on 6 Dec. They only fire when its gates pass, so on many days there is none, on purpose. The coach shows today's
  setup as one of the signs, so you see when the desk leans against an option you hold.
- A position missing from one INDmoney snapshot (before the open, or a blip) keeps its plan until expiry, so a blip cannot reset the
  stop or repeat the plan alert. (On 9 Dec this happened once before the fix: the plan restarted at 09:15 from ₹220.85, stop ₹132.51.)

**Price alerts (added 10 Dec 2026): your own levels, and new day highs and lows.** NIFTY Today → *Price alerts*, or the link on the
Overview's alerts line. Alerts only: nothing is ever ordered. (`backend/price_alerts.py`)
- **NIFTY level:** above, below, or crossing either way, once or every time. Type a level or tap a quick one: day high, day low,
  previous close, or a round number near NIFTY. Add a short note if you like; it comes back in the alert.
- **Option premium level:** pick a strike and CE or PE of the nearest weekly expiry, and set "premium above" or "below" a price.
- **New day high / low** for:
  - NIFTY;
  - every NIFTY option you hold in INDmoney (found automatically from your positions);
  - any option you add with *Alert its new day high / low*;
  - optionally the opening at-the-money call and put (off by default).
  Each has an on/off switch.
- **How a button reaches the desk:** each button sends a `CEO ALERT …` instruction, the same way as Approve (this device's key, or
  GitHub). The desk confirms within about 20 seconds, then checks NIFTY every few seconds and options about every 8 seconds in market
  hours (09:15–15:30).
- **Commands you can also type** (to the COO, or as a GitHub issue title):
  - `CEO ALERT NIFTY ABOVE 26200`
  - `CEO ALERT NIFTY BELOW 25800 REPEAT`
  - `CEO ALERT NIFTY CROSS 26000`
  - `CEO ALERT 26000 CE ABOVE 150`
  - `CEO ALERT WATCH 26000 PE`
  - `CEO ALERT CANCEL L3` (or `CANCEL ALL`)
  - `CEO ALERT DAYHL NIFTY OFF`
  - `CEO ALERT LIST`
- **Rules that keep it useful, not noisy:**
  - **Day highs and lows start at 09:30.** The first 15 minutes set the opening range.
  - **First alert on each side:** when the day's high breaks the 09:30 high (NIFTY by 5 points, an option by 1%), or the low breaks the 09:30 low.
  - **Later alerts** need a further step (NIFTY 0.1%, about 26 points; an option 8%) and at least 10 minutes since the last one.
  - **Limits:** at most 5 a side per instrument a day, and none after 15:25.
  - **Day high and low come from the exchange's own figures,** so a spike between the desk's checks still counts.
- **Price levels:**
  - **Already through:** a level set while the price is already through it waits until the price is back on the other side (the reply says so).
  - **Set while the market is shut:** fires at the first price of the next session if the open gaps through it.
  - **"Every time":** fires again only after the price has moved away by a buffer (0.1% for NIFTY, 5% for an option) and 10 minutes have passed.
  - **Option alerts** end when the option expires.
- **State:** saved in `docs/data/alerts.json` (published like the rest of the dashboard data). It holds your levels and today's alert log, and no account details.
- **Each alert you set is confirmed on your phone too** (a quiet ntfy message with the desk's answer), so you know it is armed without the dashboard.

**The COO on your phone (added 10 Dec 2026).** Everything the COO posts on the Company floor also goes to ntfy (`NTFY_TOPIC`), so
nobody has to watch Desk TV. (`backend/coo_phone.py`)

| What | Phone priority |
|---|---|
| **A request for your decision**, with **Approve / Reject / Desk TV** buttons. A tap opens GitHub with your answer written; tap Submit and the COO acts within about 20 seconds in market hours. | high |
| His **decisions** (a team paused, a strategy retired, a trade you closed) | high |
| **Warnings** about a team (no edge, down ₹500+ today, weak forecast, a data problem): each once a day, several at once in one message | normal |
| **Hires**, the **end-of-day bonus result** and the **review of the day** | normal |
| His **replies** to notes you send him, with what you wrote; replies to strategy, order and live approvals | quiet (no sound) |

- **Only today's messages, each once.** Switching this on sends nothing old. At most 8 at once; anything beyond stays on Desk TV.
- **No repeat asking:** if you reject pausing a team, the COO asks again only if it is still losing after 20 more closed trades.
  (Before this, he asked again within a minute; a repeat already waiting is withdrawn.)
- The engine runs on weekdays from about 08:30 to 23:40 IST, so that is when messages can arrive.

### Why NIFTY moves, and what can be known before it moves (8 Dec 2026)

Your question after the 8 Dec expiry: can the desk see a move coming, explain every move, and tell you in time? The desk now has a **daily analyst** (`backend/market_why.py`). It is built on a study of every session since 2022 (`quant/run_why.py` → `quant/results/why_moves.json` and `docs/models/why_model.json`; NIFTY Today tab → *Why NIFTY moves*).

**The study**
- **Data:** 1,101 NIFTY sessions from 3 Feb 2022 to 4 Dec 2026.
  - NIFTY: Upstox 1-minute candles, so the open, high, low and close, and the time of each, are exact.
  - World markets: Yahoo Finance daily closes.
  - Foreign funds: NSE participant open interest.
- **Signs tested:** only what is public before 09:15. That is last night's S&P 500, Nasdaq and US VIX; yesterday's crude, rupee, dollar, US yields, gold and India VIX; foreign funds' index futures; and NIFTY's own trend and close.
- **What each sign is scored on:** three moves.
  - The gap: the previous close to the 09:15 open.
  - The session: 09:15 to the close.
  - The full day: close to close.
- **When a sign counts as an edge:** only if it held in both 2022–2024 and 2025–2026 and its 95% interval clears 50%.

**What it found**
- **About 40% of NIFTY's daily movement happens overnight**, in the opening gap, before anyone in India can trade.
- **Overnight US markets call the gap, not the day.**
  - Last night's S&P 500 called the gap's direction **71.8%** of 823 days. Nasdaq did so 69.4% of the time and US VIX 72.0%. Gaps were up 59.5% of all days anyway.
  - On the full day the same signs were right 58–59% of the time; after a 1%+ US night, 67%.
  - **After 09:15 they were no help (46–47%).** The gap has already priced them in.
- **Nothing measured calls the session's direction reliably.** The signs were chosen on 2022–2024 only and then voted on 2025–2026. On the session that vote was right **54.2%** of the time; its interval (49.4–58.9%) includes a coin toss. On the gap the same method was right 63.0%, and on the full day 55.3%.
- **Two fades after the open:**
  - After a 1%+ day, the next session went the other way 60% of 200 times.
  - With NIFTY 2%+ above its 20-day average, the session went the other way 58% of 338 times. Both held in both halves of the history.
- **The size of a day is easier to predict than its direction.** A 1%+ day came on 18% of all days. The rate rose with these warnings:
  - India VIX at 17 or more: 37.7%.
  - NIFTY moved 1%+ yesterday: 31.5%.
  - US VIX up 10%+: 31.9%.
  - S&P 500 moved 1%+ last night: 28.3%.
  - RBI and Fed days were no bigger than normal (17.5%).
- **After two sessions up 1%+, NIFTY kept going.**
  - It rose again the next day 59% of 205 times.
  - It fell 1%+ within three days only 15.6% of the time.
  - Buying puts to catch a quick reversal after a rally has been the losing side.
- **How far NIFTY travels:** over four sessions it fell 1%+ 21.5% of the time and rose 1%+ 29.8%. An out-of-the-money option bought four days before expiry needs one of those, and soon.
- **A caution on the results:** with 16 signs and 3 targets tested, one or two small "edges" can be luck. The big, steady ones (overnight US → the gap; India VIX → the size of the day) are the ones to trust.

**What the analyst does every trading day.** Each item below is pushed to your phone (ntfy) and saved to `docs/data/why.json`:
- **08:50 · Before the open.** It covers:
  - every sign that is on, which way it points, and its 2022–2026 record on the gap, the session and the full day;
  - the gap lean and the full-day lean, with their tested rates;
  - a plain "after the open: no tested edge";
  - the size of the day from India VIX, with the big-day warnings that are on;
  - events today and in the next three days;
  - what happened after runs like the current one;
  - how often NIFTY has moved 1%+ in the sessions left to the next expiry.
- **09:15–15:30 · Jolts.** When NIFTY moves 0.35%+ inside 15 minutes, or 0.6%+ inside an hour, you get:
  - the move;
  - the headlines of the last 30 minutes, with live blogs ranked last;
  - the heavyweights pulling the index;
  - Bank Nifty;
  - the world prices moving the same way.
  - At most one alert per direction per half hour.
- **15:40 · Why NIFTY moved.** It covers:
  - the gap against the session;
  - the high and low with their times;
  - the day's swings, with the headlines published around each;
  - the stocks and sectors that made the points, and breadth;
  - world prices, India VIX and foreign funds;
  - the jolts;
  - a scorecard of the morning's signs and the desk's forecast.
- **The record.** Every day is added to `docs/data/why_history.json`, so each sign's live record builds up next to its 2022–2026 one (card → *Live record*).
- **No orders.** Nothing here places an order.

8 Dec itself was rebuilt after the close, using only the data that was available before 09:15. The overnight US signs pointed to a lower open (S&P 500 −1.0%), and NIFTY opened 38 points down. The desk's vote across all signs leaned up, 6 signs to 5, and was wrong. NIFTY then ran +246 points to 26,129 by 10:27 and reached 26,142 at 11:32. From there it gave the gain back and closed +11.

### Expiry day (0DTE): is there a high-win-rate "cheat code"? (7 Dec 2026)

**The test** (`quant/run_0dte.py` → `quant/results/zero_dte.json`; Backtest tab → *Expiry day (0DTE)* card):
- **Data:** every NIFTY expiry day from 3 Oct 2024 to 1 Dec 2026, 113 days in all: 26 monthly; 66 on Tuesdays, 47 on Thursdays.
- **Prices:** real option 1-minute prices from Upstox, including open interest.
- **Entries:** 09:30, 11:00, 12:30, 13:30 and 14:30, at strikes 100–500 points from the ATM strike.
- **Exit:** held to settlement at NIFTY's closing price, modelled as the mean of the last 30 minutes.
- **Costs:** lot 65, slippage against every fill, full charges, and STT on in-the-money exercise.
- **Skipped trades:** a credit spread that pays nothing after slippage is not placed (3,634 such cases).

| What was tested | Trades | Won | Profit factor | What it means |
|---|---|---|---|---|
| Buy far OTM (150+ points), any time | 14,105 | 2.2% | 0.33 | 97.4% expired at zero; only 0.6% returned 10× |
| Buy far OTM after 12:30 | 8,459 | 0.8% | 0.12 | 98.9% expired at zero |
| Buy 100 points out | 2,825 | 11.8% | 0.59 | loses in every year |
| Sell a hedged spread 100–200 out, 09:30 / 11:00 | 2,710 | **84.7%** | 0.95 | average win ₹532 vs average loss ₹3,100: one loss wipes out about 6 wins |
| Sell a hedged **put** spread 100–200 out, 12:30 / 13:30 | 666 | 71.3% | **1.37** | +₹48 a lot per trade after costs; worst −₹6,189 |

- **Far OTM buying is the losing side.** It lost in both halves, in every year (2024, 2025, 2026), on Thursday and Tuesday expiries, and on weekly and monthly expiries. The "hero" days are real, but too rare to pay for the zeros.
- **The high win rate sits with the sellers of far OTM options.** It is not a profit by itself: the morning spreads won 85% of the time and still lost money.
- **The one family that held up: put spreads sold at 12:30–13:30.** Its profit factor was:
  - 1.42 in the first half and 1.34 in the second half;
  - 1.79 / 1.34 / 1.33 by year (2024 / 2025 / 2026);
  - 1.6 on Thursday expiries and 1.26 on Tuesday expiries;
  - 1.36 weekly and 1.43 monthly.
  It stays positive without its 5 best trades.
- **The walk-forward check agrees.** The 5 best cells picked by profit factor on the first half were all put spreads, and every one stayed above 1.3 on the second half. The 5 cells picked by **win rate** went 0.7–2.4: choosing by win rate does not work.
- **Why put spreads:** a likely reason is that sellers are paid for fear on expiry afternoons (puts carry extra premium).
- **The amount is small:** about ₹50–90 a lot per expiry day.

**Monte Carlo** (1,000 outcomes at every entry). The draws come only from how NIFTY finished on *earlier* expiry days at the same time of day, in units of the ATM straddle.

| Monte Carlo's chance of a win | Trades | Actually won |
|---|---|---|
| 90–100% | 3,563 | 95.6% (said 95.8%) |
| 80–90% | 1,399 | 86.8% (said 85.8%) |
| 60–80% | 530 | 76.0% (said 73.6%) |
| 0–20% | 17,151 | 2.7% (said 2.7%) |

- **It finds the most probable outcome accurately, but the option price already contains it.** Trades it rated 90%+ likely to win averaged −₹5.
- **Trading only when Monte Carlo's expected value was positive did not help:** buys still had a profit factor of 0.41, and sells 1.02 against 1.05 for all sells.

**Buyer/seller ratio (PCR = put OI ÷ call OI) at entry:** no consistent help.
- Far OTM buys lost in every PCR third (profit factor 0.17–0.47).
- Credit spreads had profit factors of 1.13, 0.98 and 1.12 by PCR third.
- **A more useful sign was the premium itself.** Put spreads paid when the straddle was rich (top third: profit factor 2.28) and not when it was thin (0.61), because a thin credit does not cover the charges.
- This is a lead to keep testing, not a rule yet.

**One trade or several on the same day?** One. Same-day entries all settle at the same closing price.
- The best single entry beat three entries (11:00 + 12:30 + 14:30):
  - condor 200 points out: profit factor 2.62 for one entry vs 1.47 for three;
  - far-side spread 150 points out: 2.17 vs 1.41.
- Three entries made the worst day worse (−₹7,292 vs −₹5,573).
- Win probability builds across many expiry days, not within one.

**NSE / SEBI rules now in code** (`backend/expiry.py`, checked Dec 2026):
- NIFTY is NSE's only weekly index option. It expires on Tuesday (since 1 Sep 2025), or on the previous trading day when Tuesday is a holiday (Mon 19 Oct and Mon 23 Nov 2026).
- The monthly is the month's last expiry.
- Contracts trade until 15:30 and settle at the closing price.
- Lot 65; premium is paid in full.
- **Every option sold on expiry day needs an extra 2% margin**: about ₹33,700 a lot at 25,900, on top of the normal margin. Calendar spreads get no margin relief that day.
- STT is 0.15% of intrinsic value (since 1 Apr 2026) on a bought option left in the money, so sell it before 15:30.

**What the desk does on expiry day** (when the live chain expires today):
- **At most one new trade** (three on other days).
- **After 12:30, no non-directional structure that bets on an option 150+ points from the money.** The protective leg of a hedged pair is still allowed.
- No new entry after 14:30.
- A phone alert at about 09:05 lists the day's rules.
- The NIFTY Today tab shows an *EXPIRY DAY* card.

**Not switched on (your decision):** the put-spread family is a **credit** structure. The live gate allows hedged debit structures only. The extra 2% expiry-day margin (about ₹34k a lot) is also more than a ₹25–30k account holds.

### Hedged-structure agent (8 Dec 2026): capital ₹20,000–30,000, target ₹50,000 cumulative profit

**Structures** (`backend/structures.py`): all net debit, every sold leg covered, bought legs on both sides. Each is priced from the live chain on its legs' own IV:
- hedged call or put: an ATM buy plus a protective opposite buy 200 points out;
- ATM straddle;
- strangles 100 or 200 points out;
- reverse iron fly (ATM bought, wings ±200 sold);
- reverse iron condor (±100 bought, ±300 sold).

Single-leg naked buys, unhedged directional spreads and credit structures are always rejected, and the reason is logged in the payload.

**Scoring each structure:**
- **Target:** its value at the end of the session if NIFTY makes the expected move.
- **Stop:**
  - directional structures: their value after half the adverse expected move;
  - non-directional structures: once they have lost half of what a flat session costs them.
- **Break-evens:** at expiry.
- **Expectancy:** over the 1,000 session paths. Path volatility is scaled to what NIFTY actually delivered: about 0.71 of implied (`quant/results/ivrank.json`).

**Choosing and sizing:**
- **What qualifies:** lots of 65; positive expectancy, reward at least equal to risk, net debit within capital, and loss at the stop within the streak budget.
- **Order of preference:** the hedged directional structure first, then cheaper non-directional ones.
- **When nothing qualifies:** no signal, and the Decision feed lists every structure with its reason.
- **When only capital is short:** 0 lots, plus the exact minimum capital for one lot.

**Capital and milestones:**
- **Capital base:** your live INDmoney F&O buying power when INDmoney is connected (it already includes your real P&L). Otherwise the repository variable `DESK_CAPITAL` (default ₹25,000) plus realised paper P&L, so sizing compounds.
- **Progress:** every signal shows it toward ₹50,000 cumulative profit.
- **The streak cap stays:** about 0.7–0.8% risk a trade, halt at 10% across a losing streak.

**Validation gate** (four checks, per family):
- **Hedged directional:** checked against the best hedged strategy in the lab.
- **Non-directional:** checked against the intraday straddle study (profit factor 0.65).
- **Today:** neither passes, so every signal is marked **PAPER ONLY**.

**Signal schema** (`nifty-structure-signal/1`, sent as a JSON phone alert and shown as a trade ticket in the Decision feed): structure, capital base, streak risk remaining, recommended lots, each leg (action, instrument, expiry, quantity, entry price, cost), total net debit, target exit, stop loss, break-evens, expectancy a lot, minimum capital for one lot, P&L milestone progress, rejected alternatives and rationale.

**Honest expectation:** at realistic volatility, every hedged structure had negative expectancy on the sample chain used in tests. On most days the agent will show "NO SIGNAL" with its reasons rather than force a trade.

### Architecture update (7 Dec 2026): EPM levels, streak cap, live structure gate, primary chart

**Signals and exits:** every setup or breakout payload carries:
- the directional bias;
- the **expected-move target** (EPM: NIFTY × ATM IV × √time left);
- a **stop at half the adverse expected move**, with option levels from the chain's per-strike EPM.

Once NIFTY is halfway to the target, the stop moves to the entry (PROFIT ZONE alert). There is no ATR trailing in this version.

**Breakouts:**
- **Trigger:** NIFTY trades beyond the day's EPM envelope (previous close ± 1.2 × one day's expected move) and the 1,000-path session map gives a 40%+ chance of a close beyond today's range that way.
- **Payload:** the projected path to the target, a 15-minute entry window and the same exits.

**Risk: the losing-streak cap.**
- **How it's sized:** 1,000 simulated sequences of 100 trades at the desk's measured win rate (0.35 until 20 setups are scored) give the 95th-percentile losing streak. Risk per trade = 10% ÷ that streak, about 0.8% at a 35% win rate.
- **The halt:** when a live losing streak uses up 10% of desk capital, new setups stop for the day.
- **What it means for small capital:** with ₹1 lakh this usually allows **0 lots** of an ATM option, and the payload says how much capital 1 lot would need. That is the cap working, not a bug.

**Live execution gate** (`backend/executor.structure_ok`, setting `EXEC_STRUCTURES`, default `hedged`): only net-debit structures, with every sold leg covered and bought legs on both sides, can reach the broker.
- **Allowed:** long straddles and strangles, reverse iron flies or condors, and a directional buy plus an opposite protective buy.
- **Refused, with the reason shown:** single-direction buys, directional spreads and credit structures.
- **Each setup's payload includes its live-eligible hedged version.**

**Backtest filter stages:** each strategy shows ✓/✗ for:
1. backtest (profit factor 1.2+, 30+ trades);
2. profitable every year;
3. not carried by its 5 best trades;
4. hedged or non-directional structure.

On 7 Dec none of the 88 passed all four, so none is live-eligible yet.

**Primary NIFTY chart** (NIFTY Today, top) shows:
- today's price;
- the shaded EPM resistance zone and support floor, with the call and put walls;
- the expected-move envelope (1 and 2 sigma) from now to 15:30 and the median of the 1,000 paths;
- for any setup or breakout: the glowing projected path, the entry window, and the target and stop lines.

### Decision engine: layered setups, 1,000-path session map, pre-market, JSON payloads (added 6 Dec 2026)

`backend/decision.py` runs every minute and is paper only: it decides, sizes and alerts, and never sends an order.
- **Session map:**
  - 1,000 Monte Carlo paths of NIFTY to 15:30;
  - volatility from the options' ATM IV, each path drawing its own volatility regime;
  - lean from the live call (by its measured hit rate), CAUTION, the future's order-book imbalance and the news tone;
  - a jump component on scheduled-event days.

  It shows the closing percentiles, the chance of a close above today's high, below today's low or inside the range (breakout vs consolidation), and the range left (NIFTY Today → Session map).
- **Setups:** trend-following and directional; at most 3 a day, 45 minutes apart.
  - The live call gives the side. It becomes a setup only when 3 of 4 layers agree: the 1,000 paths (30%+ chance of a close beyond today's range that way), the future's 15-minute trend, order flow, and news (a confirmed event signal or the CAUTION side).
  - A price-confirmed event-agent signal also makes a setup.
- **Risk:**
  - **Stop:** 2 × ATR(14) of 15-minute future bars on NIFTY, converted to the option premium.
  - **Target:** 2R as a guide; winners are not cut there.
  - **Trailing:** the stop trails 2 ATR behind NIFTY's best level once 1 ATR in favour. PROFIT ZONE is announced at that point.
  - **Size:** the most lots whose loss at the stop stays within **10% of capital (a hard cap)**, at most 2 lots and 90% of capital.
  - **Warning:** the lab's strategies have had losing runs of 10–11 trades, and at the full 10% that would take capital down about 65–70%.
- **Pre-market (07:30–09:15):** directional bias, expected gap from world markets, the first 10 minutes' range, an extreme-gap flag (0.6%+) and the entry window (09:20–09:30 only after the first 5-minute candle confirms).
- **Output:** every decision is a JSON payload (rationale, entry, ATR stop, target, lots, risk) sent as a phone alert (`NTFY_TOPIC`) and an on-device notification, and kept in the Decision feed (Overview, with Copy JSON).
- **Scoring:** setups are tracked to their exit in R. The 10:00 session map is checked at the close (a well-calibrated map has 80% of closes inside its 10–90% band), and the pre-market call against the first 10 minutes.
- **What is tested and what isn't:** the layers are each measured elsewhere (live call about 55% right; event playbooks 6–7 of 10). The combined rule is new and is scored live from the first day.

## 4c. Big days: scheduled events that move NIFTY and Sensex

The desk follows a calendar of big scheduled days (`docs/models/events.json`). Each entry quotes published forecasts with their source, never the desk's own guess.

| When (IST) | Event | Expected (source) | Hits NIFTY |
|---|---|---|---|
| Mon 30 Nov, at the close | MSCI rebalance: LIC, Coforge, Adani Green, Meesho in; PI Industries out | About $1.7 bn of passive buying in the four (Moneycontrol); nine stocks' weights cut | Monday's closing minutes, stock by stock |
| Mon 30 Nov, 16:00 | India GDP, Jul–Sep | 7.6% (Reuters poll of 43); SBI 7.8%, ICRA 7.5%, RBI 7.2%; last quarter 7.8% | Tuesday 1 Dec |
| Fri 4 Dec, 10:00 | RBI policy (repo 5.50%) | +0.25% to 5.75% (all 14 in Moneycontrol's poll; SBI too); Nomura and Deutsche Bank +0.50% | Live, inside the session |
| Fri 4 Dec, 19:00 | US jobs report | +90,000 jobs, unemployment 4.1% | Monday 7 Dec |
| Thu 10 Dec, 00:30 | US Fed decision (3.75–4.00%) | +0.25% about 99% priced; the risk is in the 2027 projections | Thursday 10 Dec |
| Thu 10 Dec, 19:00 | US consumer prices | no consensus yet | Friday 11 Dec |

**On Desk TV (Company floor):**
- **"Big days ahead":** a card per event with a countdown, the expectation and the session it hits. Tap a card for the scenarios, the sectors exposed, the desk's plan, the measured history and the sources.
- **When a result is out:**
  - the card shows the first matching headlines as published;
  - it shows NIFTY's and Bank Nifty's move since the release (same-session events) or on the session it hits (gap and move);
  - for the MSCI rebalance, it shows the named stocks' moves.
- **On the day itself,** the event moves to the top of **Attention**, and the crawl shows what is coming.
- **Phone alerts:** the evening before (18:00), 30 minutes before a same-session event, and once the result is out.

**What the desk does on these days:**
- **RBI day:** the decision lands at 10:00, the F&O desk's usual entry. On that day the desk enters at **10:15**, so its call or put tilt follows the market's first answer to the decision.
- **The live NIFTY call:** it is flagged before the event, and held at "no clear direction" for 15 minutes after the release.
- **Overnight results** (GDP, US jobs, the Fed, US prices): these show in the next session's opening gap. The macro read and the morning-move rule already count that gap.

**Measured, 2022–26 (`quant/run_event_study.py`, daily NIFTY and India VIX):**

| | Days | NIFTY average move | Rose on | India VIX fell on |
|---|---|---|---|---|
| RBI policy days | 30 | 0.73% | 50% | 67% |
| Session after a Fed decision | 39 | 0.70% (opening gap 0.51%) | 51% | 69% |
| Normal days | 1,140 | 0.63% (gap 0.38%) | 53% | 52% |

- **Big days move NIFTY only a little more than normal days**, and the direction is a coin toss before the result.
- **Option prices usually fall once the news is out** (India VIX dropped on two-thirds of these days). Buying calls or puts *before* the result means paying for a move that usually doesn't come; trading the reaction after the result is the better use of these days.

**To add an event,** add an entry to `docs/models/events.json`: date and time, what is expected with a source, keywords to find its headlines, and whether it lands inside the session. The engine reads the file when it starts.

## 4d. Masters of the options universe: who is trading and who is selling courses

**The method:**
- **Public record only:** SEBI orders, settlements and studies, each with its source (`docs/models/masters.json`).
- **Status of each order is stated:** whether it is interim, under appeal or a settlement (a settlement is not a finding of guilt).
- **Styles, not private trades:** each style a name is known for was tested on **real NIFTY weekly option prices** (Upstox 1-minute candles, Oct 2024 to Nov 2026, 1 lot, full costs and slippage). No one's private trades were used (`quant/run_masters.py` → `quant/results/masters.json`).

**The market:**
- 91% of individual F&O traders lost money in FY25–FY26 (SEBI, Aug 2026).
- Individual traders lost Rs 1,05,603 crore in FY25 alone.

| Name | Public record | What the style earned in our test |
|---|---|---|
| Jane Street | SEBI interim order (Jul 2025): about Rs 32,681 crore earned on Indian index options; Rs 4,843 crore impounded as alleged manipulation (the firm disputes it) | Expiry-day straddle selling: **+Rs 41,827**, PF 1.28 (the only style with an edge) |
| P R Sundar | SEBI settlement (May 2023): over Rs 6 crore paid, one year away from the market, over unregistered advice | Selling the straddle 3+ days to expiry: −Rs 25,964, PF 0.94, wins 60% of days |
| Avadhut Sathe Trading Academy | SEBI final order (Oct 2026): refund Rs 546 crore of course fees plus interest; Rs 601 crore collected | Course-style buying in the morning's direction: −Rs 66,939, PF 0.89 |
| Asmita Patel | SEBI interim order (Feb 2025, under appeal): Rs 53.67 crore impounded | The same buyer style: −Rs 66,939 |
| "Baap of Chart" | SEBI order (Oct 2023): refund about Rs 17.2 crore; promised 20–30% a month | Hero-zero on expiry afternoons: −Rs 12,209; 82% of buys went to near zero |
| Verified-P&L sellers | Broker-verified records, mostly option sellers with strict risk rules | Expiry-day selling, as above |

**The verdict:**
- **The big money went to two places:**
  - firms selling time value at scale on expiry days;
  - course sellers, whose money came from fees, not from trading results.
- **The styles taught to retail buyers lost after costs.**

**Retail playbooks that follow the big money** (`quant/run_flows.py` → `quant/results/flows.json`):
- **The test:**
  - the signal is NSE's participant data on what FIIs did with NIFTY futures each day, used the next session;
  - prices are real NIFTY weekly options, Oct 2024 to Nov 2026, 1 lot, after all costs;
  - it compares at-the-money options and the strike priced just under Rs 100, entries at 09:20 and at 09:45 (once the first 30 minutes agree), and four exits.

| Playbook | Profit factor | Net |
|---|---|---|
| Buy puts the day after FIIs add shorts (calls after longs), 09:45 confirmed | 0.72 | −Rs 28,383 (104 trades) |
| Same, strike under Rs 100, 09:20 | 0.91 | −Rs 8,980 (196) |
| FIIs extremely positioned (≤10% or ≥25% long), 09:45 confirmed, exit near the day's low/high | 1.16 | +Rs 10,308 (88): unproven |
| The market's own first 30 minutes, exit near the day's low/high | 0.98 | −Rs 11,842 (524) |
| Up to 5 trades a day, re-entering on each new high/low | 0.91 | −Rs 68,896 (935) |
| Exit fast on a 5-minute trend flip | 0.76 | −Rs 75,072 (524) |
| Coin-flip direction (the control) | 0.71 | −Rs 61,525 (250) |

**What the test found:**
- **The FII futures change on its own is a coin toss for the next day:** the next session went the FIIs' way on 49.8% of 534 days. Only the 39 days with changes of 30,000+ contracts leaned 61.5% their way, too few to trade on.
- **Exit near the day's low or high beat both alternatives:** selling once NIFTY comes back 0.25% from its best since entry beat waiting for a +50% target and jumping out on every 5-minute wiggle.
- **More trades a day added costs, not edge.**

**December, measured** (`quant/run_december.py`):
- **NIFTY rose in 6 of the 11 Decembers since 2015,** +1.42% on average (all months: +0.98%).
- **In each December since 2022, NIFTY went the way FIIs built their futures over the month** (4 of 4: a small sample).
- **A slow-inflow December is not automatically a falling one.**

**What our agents now follow:**
- **No same-day-expiry options:** on expiry day the desk buys next week's contract. This is wired into the engine for the 10:00 trade and the EMA9 / VWAP book.
- **Exit once the move is clearly over** (NIFTY back 0.25% from its best since entry), not on every wiggle and not only at a big target.
- **FII positions are context on the dashboard (NIFTY Today → Big money), never a trade on their own.**
- **Size from your INDmoney F&O buying power:** at most 2 lots, and never more than 90% of it.
- **No out-of-the-money buys on expiry afternoons.**
- **A direction call alone is not a reason to buy.**
- **No naked option selling:** you trade the calls and puts you buy.

## 4e. Footprint charts: can the inside of a candle tell the next candle?

A popular reel says Virtu Financial lost money on only one day in 1,238 (2009–2013, from its 2014 listing papers), and that you can read the same "inside the candle" flow on a footprint chart: if sellers keep hitting the low with market orders and price still won't fall, a big buyer is absorbing, so don't sell. The Virtu figure is real, but it comes from **market making**: quoting both a buy and a sell price and earning the small gap between them, at huge speed and scale. That is not predicting the next candle. A trader who sends market orders pays that gap.

**The test** (`quant/run_footprint.py`, results in `quant/results/footprint.json`). NSE has no free trade-by-trade history that says who was the aggressor, so we used Binance BTC and ETH futures: 156 million aggregated trades, each tagged as aggressive buying or selling, 11 Nov to 8 Dec 2026 (28 days). We built footprint candles at 15 seconds, 1 minute and 5 minutes. Each pattern was compared with plain candles of the same shape and checked on the first and second half of the days.

| What we checked | Result |
|---|---|
| Net buying minus selling inside a candle, against **that** candle's move | Strong link (correlation 0.42–0.47) |
| The same, against the **next** candle's move | None (−0.005 to 0.013) |
| The reel's pattern: heavy selling at the low of a big red candle | The next candle made a new low 57–69% of the time, against 56–61% for plain big red candles. Not better; worse on BTC 1-minute |
| The same, with price closing off the low | New low 24–39% of the time, against 30–37% for plain candles with the same wick. The wick does most of the work. A small extra effect on ETH (one of three tests clears chance), none on BTC |
| Stacked imbalances, delta divergence | No reliable edge. At 1 minute, divergence went the opposite way to the claim |
| The strongest 10% of net buying or selling in 15 seconds | A real follow-through in both coins and both halves, but only 0.1–0.2 bps: about 1/60 of the 10 bps a market-order trader pays per round trip |
| Every pattern after costs | Lost 5–15 bps per trade |

**Verdict:** a footprint shows clearly who pushed the candle you are looking at. It does not tell you where the next candle goes. The one real effect is far smaller than trading costs; it is the market maker's edge, not something a market-order trader can collect. Even NIFTY futures cost far more than 0.2 bps per round trip, and options cost more. This matches published research (Cont, Kukanov and Stoikov, 2014): order-flow imbalance explains the price move in the same interval and very little ahead.

**Limits:** crypto, not NIFTY; four weeks; fixed rules. Footprint traders add judgement (levels, VWAP, time of day) that a script cannot copy. **The desk does not use footprint signals.**


## 4f. The one trade, the predicted open and close, and your audit trail (added 11 Dec 2026)

**One suggestion, one place.** There were several suggestions on different pages, and they could disagree for the same expiry. Now the
engine builds **one trade call** every 30 seconds in market hours (every 5 minutes otherwise), and only **Desk TV** shows it. Overview,
the golden words and the F&O view show one line from it with a link. (`backend/trade_call.py`, `docs/data/trade_call.json`)

- **Every agent that forecasts NIFTY votes.** The agents: the live call, the F&O desk's view, the pre-open model, the morning forecast,
  the AI strategist and the similar-days path.
  - A vote counts by its **measured record**: the square root of its tested days (up to 500), and only if it beats a coin over 20+ days.
  - An agent with no record yet is shown but not counted.
  - The agents share most of their inputs, so their edges are averaged, not added.
- **One plan for your INDmoney account:**

  | Plan | When |
  |---|---|
  | **BUY** | The agents together reach 55 in 100 or better, between 09:45 and 14:45, not on expiry day, and you do not already hold that side. The option is the at-the-money one for this week's expiry, at most 2 lots, sized from your F&O buying power. |
  | **SWITCH** | You hold an option against a call with that edge: sell it and use the money it frees, plus your buying power, for the better side. |
  | **EXIT** | The tested exit plan says sell (its stop, target or time rule has hit). |
  | **HOLD** | Keep what you hold with its exit plan. |
  | **WAIT** | No tested edge. The card still names the one option to take if you trade anyway, with its cost, target, stop and the most you lose. |

- **Your phone gets a message when the plan turns into BUY or SWITCH.** Exit-plan sells already come from the exit desk.
- **Every prediction is scored at 15:31.** The live record on the card counts:
  - the predicted open's direction;
  - the close's direction from 09:45;
  - whether the close landed inside the 8-in-10 range;
  - the same for the AI strategist.

**What 1,216 sessions of 1-minute NIFTY say (3 Jan 2022 to 9 Dec 2026, `quant/run_open_close.py`):**

| Question | Answer |
|---|---|
| How much of the day's range happens in the first 30 minutes? | **About half (50%).** The day's high or low is set by 09:45 on **65%** of days. |
| Is 60% of the move done in the first 15–30 minutes? | **No: 46%** of the move is done by 09:45, on days that moved more than 0.5% (599 days). |
| Does NIFTY at 09:45 point the right way for the close? | **73%** of days, but much of that is the gap that already happened. |
| Does the rest of the day follow the first 30 minutes? | **53%**: close to a coin. The first 30 minutes reverse the gap 56% of the time, so the desk never buys before 09:45. |
| Can the opening gap be predicted? | **Yes, the best edge we have.** The US close alone called the gap's direction right **71%** of 843 days, and **84%** of 279 days when a gap over 0.25% was expected. It called the whole day's direction right only 58.5%. |
| Can the 40 most similar past days predict the rest of the day? | **No:** 50–52% right from 09:30, 09:45, 10:15, 11:15 or 13:15. That is why the path is a range, not a promise. |

So the open is where the measured edge is. The plan never buys at the open, because the first 30 minutes are where the gap reverses most.
The predicted open and its record are on Desk TV every morning.

**The AI strategist (Claude, through your plan).** The scheduled analyst now runs at :50 past each hour from 08:50 to 15:50 IST on
weekdays (it was :20 from 09:20 to 16:20). The 08:50 round calls the open before 09:15.
- **What it reads:** the desk's one trade call, the pre-open inputs, the option writers' walls and put-call ratio, FII flows, events,
  the news and the measured facts above.
- **What it is asked to do:** think it through like a trader with a decade of NIFTY options experience, argue the other side, then give:
  - the opening gap;
  - the chance the close ends above the 09:45 price;
  - the close with its range;
  - a path through the day;
  - the one option it would take;
  - what would prove it wrong.
- **How it counts:** it is scored like every other agent. Its vote counts in the one trade only once its record beats a coin over 20+ days.
- **Code:** `backend/ai_brief.py` (`strategist` in the schema), saved to `docs/ai/strategist.json`.

**Your audit trail (Audit page, `backend/audit_trail.py`, `docs/data/audit_trail.json`).**
- **Every order is matched to the buy it closes,** first in first out, by contract (INDmoney names the same contract three different
  ways, so the match uses the contract id).
- **Options held to expiry settle at NIFTY's closing price that day:** at zero when out of the money, or at their value when in the money,
  with 0.125% STT (0.15% since 1 Apr 2026).
- **A day's P&L** is what that day's sales booked, plus options that expired that day, less that day's estimated charges (₹20 an order,
  STT, exchange and SEBI fees, stamp duty, GST).
- **For today, the trail checks its booked P&L against INDmoney's own figure** and says whether they match.
- **Each day folds open and shut,** and stays as you left it between refreshes. Filter by day, by side (buys, sells, sales that booked
  P&L, expired options) or by contract.
- **Limits:** only orders the engine saw while it was running are there, so a day it was off can be missing, and the charges are estimates.
  Your INDmoney contract note is the final word.
- **An order recorded after 15:30** is marked as a possible after-market order.

**The live chart after midnight.** Upstox's intraday feed is empty after midnight, and its history may not have the day that just ended
yet. The Desk TV line used to step back to the day before; it now keeps the newer session.

**Why there is no BUY (the card's checklist).** The one trade now lists the five checks a BUY must pass and where each stands now:
1. The agents at 55 in 100 or better.
2. Between 09:45 and 14:45 IST.
3. Not on expiry day.
4. Money for one lot.
5. Not already holding that side.

A failing check is red. On the morning of 11 Dec, three failed:
- the agents were at 50 in 100: the live call said down (53.1% of 196 days) and similar past days said up (52.3% of 912 days), so they cancel;
- one lot of the at-the-money option needed about ₹12,200, against ₹6,977 of buying power;
- a call was already held.

The combined view is an average of the agents' tested records, so it can never beat the best one. Today the best is 53.1%, so a BUY needs a stronger agent, not a lower bar. Lowering the bar would make more BUYs, but they would be coin-flip trades that lose on an option's spread, charges and time decay (section 4: the intraday option buys tested on real prices lost).

**Can the opening gap reversal be traded? No (`quant/run_gap_fade.py`, `quant/results/gap_fade.json`).** The first 30 minutes reverse the gap
about 55% of the time, so we tested betting against the gap from a time you could really be filled. The test covered:
- entry at 09:17 or 09:20;
- exit at 09:30, 09:45 or 10:15;
- gaps of 0.2%, 0.4% and 0.6%;
- with and without a 40-point stop, and with and without waiting for the price to turn first.

Rules were picked on 2022-24 and checked once on 2025-26:
- **Most of the reversal happens in the first minute.** After gaps of 0.2% or more, NIFTY moved 5.5 points against the gap from the open to 09:16, and only 2.6 more by 09:45.
- **From a fillable entry it is a coin flip.** Across all 72 rule versions, bets against the gap won 34–57% of the time and averaged −8 to +7 points. An at-the-money option moves about half of that, before about ₹150–250 a lot of spread and charges.
- **The best rule on 2022-24 failed its check.** It made +4 points a trade on 2022-24, then −3.1 on 2025-26.
- **No rule cleared 6 points a trade.**

The rule was not added to the desk.

## 4g. Your positions' payoff, and structures with a breakeven within 50 points (added 11 Dec 2026)

**The payoff card (Desk TV, under the one trade; `docs/payoff.js`).** It shows your open NIFTY options from INDmoney, priced on the
live option chain. It is computed in your browser from `broker.json` and `fno_chain.json`, so it updates whenever they do. It shows:
- **The chart:**
  - P&L at expiry, filled green above zero and red below, as on INDmoney's position screen;
  - P&L now (dashed);
  - P&L at today's close (dotted);
  - where NIFTY is now, and the breakevens;
  - the agents' 8-in-10 range for today's close.

  Touch or hover the chart to read any NIFTY level.
- **The key numbers:**
  - unrealised P&L;
  - max profit and max loss;
  - the breakevens at expiry, with how far they are from spot;
  - the NIFTY levels that bring the position back to ₹0 by today's close;
  - the chance of profit at expiry, beside the chance the market prices;
  - the expected P&L at expiry;
  - time decay a session;
  - delta and vega in rupees;
  - your P&L if NIFTY closes where the agents predict.
- **A what-if table:** NIFTY ±50 to ±300 points, at three moments: now, at today's close and at expiry.
- **If NIFTY doesn't move:** your P&L at each session's close until expiry.
- **Each leg:** its IV, delta and time decay, plus the NIFTY level at which the exit plan's stop or target would be hit right now.

**How it is priced:**
- **Prices:** Black-Scholes on each option's own implied volatility, off the NIFTY future, in trading time, as in `backend/epm.py`. Each leg is calibrated to its live price.
- **Odds:** a log-normal centred on the future at 0.71 of implied volatility (NIFTY has delivered about 0.71 of the priced move: `quant/results/ivrank.json`).
- **Charges:** the full formula from the audit trail.
- **Checks:** `tests/test_payoff_js.py` checks the payoff against a hand-worked strangle, put-call parity and the charges formula.

**How often NIFTY moves 50 points your way (`quant/run_move_odds.py`, `docs/models/move_odds.json`).** This counts one chosen direction, with up and down averaged, across 479 sessions from 2025 to 9 Dec 2026, from 10:30:

| Distance your way | Ends there by the same day's close | Touches it that day | Ends there 2 sessions later | Touches it within 2 sessions |
|---|---|---|---|---|
| 50 points | 32.6% | 61.6% | 42.9% | 80.3% |
| 100 points | 19.2% | 35.5% | 37.0% | 67.2% |
| 200 points | 5.4% | 11.2% | 23.9% | 45.3% |

**The 50-point finder (in the same card).** It shows every structure on the live chain whose breakeven is within 50 points of spot. Each is priced at the real bid and ask with full charges, and sized from your buying power. For each direction it shows one pick per kind:
- **Needs a small move:** a debit spread whose breakeven at expiry is 10–50 points your way.
- **Profits if NIFTY just holds:** a spread whose breakeven is within 10 points of spot.
- **Cushion:** a spread that still profits if NIFTY moves 10–150 points against you. It wins smaller amounts, more often.
- **Intraday:** one bought option, sold by today's close, whose breakeven at 15:30 today is within 50 points.

Each pick shows:
- its cost;
- its breakeven;
- its max profit and max loss;
- its chance of profit (model);
- how often NIFTY made that move (measured);
- the model's expected rupees;
- whether one lot fits your money.

"Show with your positions" draws its payoff together with what you already hold.

**The honest reading:**
- **A breakeven close to spot doesn't change the odds.** It trades the big win for a higher chance of a small one. One chosen way, NIFTY ends 50+ points in your favour by the next expiry on about 43% of days. Without an edge from the agents, a 50-point structure is close to a coin flip after charges.
- **Spreads do fit a small account.** One lot of a 50-point-wide at-the-money spread costs about ₹1,500–1,800.
- **The cushion spreads' positive model expectation is not a tested result.** They show one because they sell the at-the-money option, and NIFTY has delivered less movement than options price in. But that is a model number, not a backtest on real option prices. The big-move days that break such spreads are exactly what an average hides.
- **INDmoney may block extra margin.** A spread needs the bought leg placed first, and INDmoney may block a little more margin for the sold leg than the net cost shown.

## 4h. Your rule: the 50 stocks and the option flow decide calls or puts (added 11 Dec 2026)

**Your rule, as you set it:** when most of the big index stocks are rising and the option money is bullish, buy NIFTY calls. When most are falling and the option money is bearish, buy puts. Nothing else triggers a buy. From the engine's next run, the one trade on Desk TV follows this rule only: the agents' votes are still shown, but they no longer trigger a buy.

**What it reads, every minute** (`backend/flow_agent.py`; the same arithmetic in the browser, `docs/flow.js`, checked to agree by `tests/test_flow_js.py`):
- **The 50 stocks** (`nifty50.json`): the share of NIFTY's weight in rising stocks, and how many of the 10 heaviest are rising.
- **The option money** (`fno_chain.json`, strikes within 300 points of spot), two measures averaged into a score from −1 to +1:
  - *writers:* (put OI added today − call OI added) ÷ the two together. Sellers add puts under a market they expect to hold and calls over one they expect to stall, so more fresh puts than calls reads bullish;
  - *volume:* (call volume − put volume) ÷ the two together.
- **Right now:** the NIFTY future's last 15 minutes.

**BUY CALLS when all four hold:** 60%+ of the weight rising; 6+ of the 10 heaviest rising; flow score +0.20 or more; the future not down more than 0.10% in the last 15 minutes. **BUY PUTS** is the mirror. "Strong" means 70%+ of the weight and a score of ±0.50 or more. These thresholds were set by hand, not fitted to the past.

**Why not the textbook build-up labels:** long build-up, short covering and the rest classify by the option's own price change. On a day NIFTY rises every call price is up and every put price is down, so they only repeat NIFTY's move. They are shown for context, not used.

**What history says** (`quant/run_trend_proxy.py`, `quant/results/trend_proxy.json`): the 50 stocks' minute prices and the chain's OI aren't stored for 2022–2026, so the rule can't be replayed. The closest stand-in is NIFTY itself: a moment when most of the weight is rising and the future isn't falling is a moment when NIFTY is up on the day and still rising. When NIFTY was 0.5%+ from yesterday's close and moved 0.15%+ the same way over the last hour:

| At | 2022–24: kept going to the close | average further, pts | 2025–26: kept going | average further, pts |
|---|---|---|---|---|
| 10:30 | 53% (143 days) | +12 | 63% (96) | +11 |
| 12:30 | 57% (103) | +4 | 49% (67) | +9 |
| 13:15 | 61% (107) | +21 | 59% (70) | +19 |
| 14:00 | 61% (105) | +11 | 51% (72) | +1 |

Points at NIFTY 25,650, up and down days together. With a 0.3% day threshold, 52–61%.

**The honest reading:**
- **The edge is small.** About 20 points is worth about 11 on an at-the-money option; time decay, the spread and charges over two hours take roughly 7 of it.
- **The rule reads the move that is already happening.** That is its strength (it never fights the index) and its limit (it is late at turns).
- **The option money has not been shown to predict on its own.** The OI study in 4b found PCR, walls, max pain and fresh writing did not predict the close better than NIFTY's own position. The flow score is a confirmation, not a forecast.

**How it is scored, live, from 11 Dec 2026** (`trade_call.flow_track`): every time the rule fires between 09:45 and 14:45 (never on expiry day), 1 lot of the at-the-money option is paper-bought at the ask. It is sold at the bid when the rule fires the other way, at 15:25, or when the session ends. Charges are as the audit trail computes them. The running record (signals, how many made money, how often NIFTY went the rule's way, net rupees) is in `trade_call.json` → `flow.record` and on the panel.

**On Desk TV:** the **Your rule** panel sits above the one trade. It shows:
- the weight bar and the 10 heaviest stocks;
- the writers' and volume split;
- the four checks, ticked or crossed;
- the verdict, BUY CALLS, BUY PUTS or NO TRADE, with exactly what is missing;
- the one at-the-money option and what 1 lot costs.

It reads live in the browser, and shows the engine's own read when that is fresh.

The one trade still applies your account's checks: 09:45–14:45 only, no buy on expiry day, only what your money covers, no doubling up on a side you hold. A held option on the other side shows SELL. When the rule turns, a phone alert says "Your rule: BUY CALLS/PUTS" with the reason, at most once per direction every 30 minutes. Nothing is ever ordered for you.

## 4i. One voice: your rule leads every desk (added 13 Dec 2026)

**Why the dashboard gave mixed signals.** On Sunday 13 Dec, three cards said three different things:
- the rule panel said BUY CALLS: a stale read from Friday 16:05, shown as if live;
- the one trade said WAIT: right, because the market was closed;
- NIFTY Today said "Desk's call: Up" while its WATCH text said "the desk does not buy calls".

These were not agents disagreeing about the market. About eight separate voices had been built at different times, and each was still labelled as the desk's call:
- your rule;
- the agents' weighted vote;
- the AI strategist;
- the world-factors "Live call";
- the morning gap and day lean;
- the momentum read on NIFTY Today;
- the EMA9/VWAP trend;
- the news-shock watch.

Three desks could also buy options on their own signals:
- the EMA9/VWAP desk;
- the setup engine;
- the straddle desk.

**What changed.** Your rule is now the only call. Everything else is either led by it or shown as an opinion.

| Part of the desk | Before | Now |
|---|---|---|
| The one trade (Desk TV) | your rule (since 11 Dec) | your rule only |
| EMA9/VWAP desk | bought on its own crossovers | buys a call or put only when your rule says the same side, 09:45–14:45, not on expiry day; skipped signals are logged with the reason |
| Setup engine (spreads) | set up on the live call | a call or put setup is dropped unless your rule says the same side; the reason is shown |
| Straddle desk | bought a call and a put together on its trained days | off from 13 Dec; **on again from 14 Dec**: one paper straddle every trading day (see 4m) |
| "Live call" phone pushes | sent on every turn | not sent; only "Your rule" alerts, and only 09:45–14:45 |
| NIFTY Today "Desk's call" | the momentum read | your rule; momentum is shown beside it as context |
| News-shock WATCH text | "the desk does not buy calls against it" | context only: the desks buy what your rule says, and the rule sees a real selloff in the 50 stocks and the option money as it happens |
| AI strategist | its own call | sees your rule's read and says whether it agrees; labelled an opinion |
| World factors, morning signs, predicted close, likely range | labelled like calls | labelled context; the range card says when NIFTY has already left it |

**When the market is closed** the rule reads nothing new, so it never fires. Every card says MARKET CLOSED and shows the last read with its date and time, for example "last read 11 Dec 16:05 said calls · reads again from 09:15". Nothing is bought on a last read.

**The agents keep their own views.** They are not forced to agree. Under the rule panel, a table lists each agent's lean, whether it is with your rule or against it, and its tested record. The table covers:
- the Live call;
- the momentum read;
- the morning forecast;
- the AI strategist;
- the news-shock watch;
- the predicted close.

The heading counts them, for example "2 agree · 2 against · opinions only: none of them buys". If most agents disagree with your rule, you see that, but it does not change what the desks do.

**How it works** (`backend/flow_agent.py`):
- `session_read()` says whether the market is live, closed or waiting for today's data.
- `allows()` is the single check every buying desk calls: your rule fired this side, between 09:45 and 14:45, and not on expiry day.
- The engine reads the rule once every 20 seconds and hands the same read to every desk.
- In the browser, `window.FLW.verdict()` (`docs/flow.js`) gives every card the same verdict.

**One switch to undo it:** set `RULE_LEADS = False` in `backend/flow_agent.py`. The desks then trade their own signals again and the Live call pushes return.

**The honest caveats:**
- **The EMA9/VWAP desk and the setup engine will trade less.** They now need your rule to agree.
- **Fewer trades means a longer wait for a meaningful record.** Your rule's live record starts from 11 Dec.
- **Agreement among agents was never a measured edge.** The vote's record is shown, but nothing in the tests says "more agents agreeing" predicts better.
- **One voice is a choice about who decides, not proof the rule is right.** The rule's own evidence is the small edge in 4h.

Tests: `tests/test_one_voice.py`:
- a closed market never fires;
- each desk is gated (the EMA desk, the setup engine, the straddle desk);
- the WAIT card and alerts outside the buying hours;
- the agents' for/against count;
- the browser and engine agree on the session and the buying hours (`tests/test_flow_js.py`).

## 4j. Expiry-day cheap options at 14:00 (the "gamma blast"): tested on real option prices (added 13 Dec 2026)

**The rule tested:**
- on NIFTY's expiry day, at 14:00, buy 1 lot of a cheap out-of-the-money option;
- sell it the first minute it is in profit after all charges, or else at 15:15.
- Only on expiry days that look predictable at 14:00, if a test can find which ones those are.

**The data, all real:**
- Upstox's archive of expired NIFTY options: every minute's price for 114 expiry days, 3 Oct 2024 to 8 Dec 2026. That covers Thursday expiries until Aug 2025 and Tuesday expiries since. 26 Dec 2024 has no option data.
- NIFTY's own minute candles for the same days.

**How fills and costs are counted** (`quant/run_expiry_gamma.py` → `quant/results/expiry_gamma.json`; tests in `tests/test_expiry_gamma.py`):
- Bought at the minute's close plus slippage; sold at a minute's close minus slippage. Slippage is 0.3% of the price, at least ₹0.10, each way.
- Full charges: ₹20 brokerage per order, exchange fees, GST, stamp and STT.
- Lot 65 every day.
- Which option: 50 to 300 points out of the money, or the strike priced nearest ₹5, ₹10 or ₹20 at 14:00.
- Exits tested: the first profit; +25%, +50%, 2×, 3× or 5×; or just hold to 15:15. Entries at 13:30 and 14:30 were also tested.
- 2,212 variants in all.

**1. The rule as stated loses money, on every version tested.** Here are 14:00 entries on every expiry, selling at the first profit or at 15:15, buying the side NIFTY has moved toward since the open:

| Option bought | Days | Paid (avg) | Won | Avg win | Avg loss | Avg per trade | Total | 90% range of the avg | Oct 24–Nov 25 | Nov 25–Dec 26 |
|---|---|---|---|---|---|---|---|---|---|---|
| ₹5 option | 111 | ₹4.64 | 62% | +₹62 | −₹301 | −₹75 | −₹8,361 | −₹106 to −₹43 | −₹3,969 | −₹4,391 |
| ₹10 option | 95 | ₹8.73 | 72% | +₹119 | −₹547 | −₹71 | −₹6,710 | −₹134 to −₹8 | −₹1,421 | −₹5,289 |
| 100 points out | 114 | ₹6.21 | 53% | +₹145 | −₹305 | −₹68 | −₹7,780 | −₹124 to −₹5 | −₹244 | −₹7,536 |

Calls only, puts only and both together all lose too: from −₹67 to −₹183 a trade. The other exits lose more:
- with a 2× target the ₹10 option still loses −₹122 a trade;
- 3× and 5× targets lose more again;
- just holding to 15:15 loses −₹333 a trade.

**Why "sell at the first profit" cannot win on its own:**
- **It wins often but small, and loses rarely but almost everything.** On the ₹10 option, a win averaged +₹119 and a loss −₹547. To break even it would need to win about 82% of the time; it won 72%.
- **One lot of a cheap option carries a heavy fixed cost.** Brokerage is ₹20 per order whatever the size. A ₹5 option must rise about 15% before 1 lot is in profit at all, and a ₹10 option about 8%.
- **The option is priced for a bigger move than NIFTY usually makes.** From 13:30 or 14:30 to settlement, NIFTY's move averaged 0.79–0.82 of what the at-the-money options had priced in (the 0DTE study above, `zero_dte.json`). Time decay does the rest.

**2. Gamma blasts happen, but rarely.** Here is how far the 14:00 options ran at some minute before 15:15, both sides, every expiry:

| Option | Doubled | 3× | 5× | 10× | Ended under 20% of what was paid |
|---|---|---|---|---|---|
| ₹5 option (₹4.54 avg) | 24% | 12% | 6% | 3.6% | 83% |
| ₹10 option (₹8.55 avg) | 32% | 16% | 7% | 3.0% | 76% |
| 100 points out (₹6.56 avg) | 22% | 11% | 4% | 2.6% | 84% |

The side NIFTY was already moving toward was no more likely to blast than the other side: 3× on 13% of trend-side ₹10 options against 19% of the other side. The best single day for a trend-side ₹10 option held to 15:15 made ₹4,031 (13 Oct 2026). Days like that exist, but not often enough to pay for the rest.

**3. "Predictable" expiry days: none held up.** These filters were fixed before seeing any result, using only what is known at 14:00:

| Filter | Days at 14:00 | ₹10 option, first profit: first half / second half | 100 points out, sell at +50%: first half / second half |
|---|---|---|---|
| Your rule's stand-in: NIFTY 0.5%+ from yesterday and still moving that way over the last hour | 22 of 114 | +₹793 / −₹1,776 | +₹2,925 / −₹944 |
| NIFTY 0.5%+ from today's open | 40 | +₹3,549 / −₹2,347 | +₹5,652 / −₹2,143 |
| A big day: range 1%+ so far | 34 | +₹2,492 / −₹2,432 | +₹5,021 / −₹997 |
| At the day's high or low (a breakout) | 38 | +₹462 / −₹2,198 | +₹1,746 / −₹2,500 |
| Squeezed: last hour's range 0.25% or less (buy both sides) | 59 | −₹5,453 / −₹2,383 | −₹8,955 / −₹4,747 |
| Options priced cheaper than past moves (buy both) | 2 | too few days | too few days |

The first half runs from 3 Oct 2024 to 4 Nov 2025; the second from 11 Nov 2025 to 8 Dec 2026.

- **The trend-day filters looked good on the first half and lost on the second.** That pattern means a past streak, not an edge.
- **The best 10 variants on the first half** (ranked by average or by profit factor) **made money in the second half 0 times out of 10**. Together they lost ₹1.15 lakh.
- **Only 11 of the 2,212 variants made money in both halves.** A coin toss would give about a quarter. None of them is the cheap-option rule: all 11 bought the at-the-money option (about ₹37, or ₹2,400 a lot) on trend days, 10 of them at 13:30. The best of them lost money when made at 14:00 or 14:30 instead.
- **"Options priced cheaper than past moves" found only 2 days in 114.** At 14:00 on expiry, the options almost always price a bigger move than NIFTY then makes.

**4. At 5 lots the fixed brokerage matters less, but the answer is the same.**
- On trend days, the 100-points-out option sold at +50% averaged +₹125 to +₹156 a lot over the whole period.
- Every one of them still lost in the second half.
- The best 10 picked on the first half were profitable 0 times out of 10 in the second.

**The verdict: not validated.**
- Buying cheap options on expiry afternoon and selling at the first profit lost money on 114 real expiry days.
- None of the "predictable day" tests found days where it reliably works.
- The desk keeps its existing rule of no new buys on expiry day.

**Caveats:**
- 114 days is a small sample; a 20-day filter is smaller still.
- Expiries moved from Thursday to Tuesday in Sep 2025, close to where the two halves split. The halves may differ partly for that reason, and these tests cannot tell.
- Fills use minute closes. A resting order could do a little better or worse; the `limit_fill` column in the results shows a resting sell at the target.

If you want to keep watching it, the version to watch is "your rule's trend day, 100 points out, sell at +50% or 15:15". It would need paper-only tracking on about 40 more expiries (around 10 months) before anyone could say it works.

## 4k. Expiry day: are buyers or sellers in control of the heaviest stocks from 12:00 to 14:00? (added 14 Dec 2026)

**The idea tested (yours):**
- on expiry day, between 12:00 and 14:00, watch the heaviest NIFTY stocks' order books;
- when buyers are in control of them, NIFTY should rise 100–150 points (sellers: the mirror);
- at that moment, a cheap far out-of-the-money option (under ₹10) on that side can "gamma blast" to 2×, or even 10–15×.

**What could be tested, and what could not:**
- **Past order books are not kept anywhere we can reach.** Upstox and the exchange feeds give only the live book. NSE sells tick-by-tick history separately.
- **So the history test reads the trades instead**, from each heavyweight's 1-minute candles (Upstox, adjusted for splits and bonuses). Trades are the closest real record of who was in control.
- **The live order books are recorded from Monday 14 Dec 2026**, every minute, so the book itself can be tested once enough expiry days are in (see "Live" below).

**The data, all real:**
- the ten heaviest NIFTY stocks, minute by minute: HDFC Bank, ICICI Bank, Reliance, Bharti Airtel, L&T, SBI, Infosys, Axis Bank, Kotak Bank, M&M. Together they are about 55% of the index (NSE weights of 30 Nov 2026, used for every day: a small look-back bias);
- Upstox's expired NIFTY option prices, every minute, for 114 expiry days, 3 Oct 2024 to 8 Dec 2026;
- NIFTY's own minute candles.

**"Buyers in control", as tested** (`quant/run_expiry_heavyweights.py` → `quant/results/expiry_heavyweights.json`; tests in `tests/test_expiry_heavyweights.py`):
- 60%+ of the ten's weight is above yesterday's close;
- 60%+ is above its own VWAP for the day;
- the last hour's trades lean to buyers: each minute's close sits in the top part of its range, weighted by volume;
- NIFTY is not falling over the last 15 minutes.
- Sellers in control is the mirror. **Strong** means 70%+ on both shares and a clear lean in the last hour.
- Checked every 5 minutes; only minutes up to the check are used.
- Fills and charges as in 4j: minute close ± slippage, full charges, 1 lot of 65.

**1. The signal does pick the direction, best at 12:30–13:00.** How often NIFTY then ran 100+ points that way before 15:15:

| Check | Every expiry, either way | When buyers/sellers were in control | When strongly in control |
|---|---|---|---|
| 12:00 | 24.6% | 25.0% (36 cases) | 20.0% (10) |
| 12:30 | 23.2% | **41.7%** (36) | **46.2%** (13) |
| 13:00 | 18.0% | 25.7% (35) | **50.0%** (12) |
| 13:30 | 13.6% | 15.2% (46) | 23.5% (17) |
| 14:00 | 10.5% | 10.5% (38) | 5.9% (17) |

- The first strong signal between 12:30 and 13:00 came on 22 of the 114 expiry days. On those days NIFTY ran 100+ points that way 40.9% of the time, 150+ points 27.3%, and closed that way 77.3%.
- After 13:30 the signal adds little: there is not enough time left for a big run.
- These are small samples: 13 cases is 13 days.

**2. The gamma blast is real, but only on fast 150+ point days.** Here is what an under-₹10 option (about ₹7 paid) did at its best, sorted by how far NIFTY actually ran after 13:00:

| NIFTY ran after 13:00 | Cases | Doubled | 5× | 10× | 15× | Median best |
|---|---|---|---|---|---|---|
| under 50 points | 129 | 4.7% | 0% | 0% | 0% | 1.1× |
| 50–100 points | 58 | 48.3% | 5.2% | 0% | 0% | 2.0× |
| 100–150 points | 24 | 70.8% | 29.2% | 0% | 0% | 3.7× |
| 150+ points | 17 | 88.2% | 64.7% | 52.9% | 23.5% | 10.9× |

- **So your 10–15× is real**, but only when NIFTY runs 150+ points, quickly. That happened after 13:00 on 7.5% of expiry sides.
- A 100–150 point run usually gives 2–5×, not 10×.
- **Late moves pay little.** NSE settles the expiry on the average of 15:00–15:30, so from 15:00 the option tracks where that average will land, not the last price. Example: on 2 Jan 2025 at 15:15, NIFTY was at 24,189, but the 24,200 call was ₹0.60 and the 24,000 call was ₹190.70.

**3. The cheap option on the signal: break-even at best.**

| Trade | Days | Won | Avg per trade | Total | Without the best 3 days | First half / second half |
|---|---|---|---|---|---|---|
| First signal 12:00–14:00, under ₹10, sell at 2× or 15:15 | 83 | 34% | −₹142 | −₹11,797 | −₹14,612 | −₹7,548 / −₹4,249 |
| Same, hold for 10× or 15× (else 15:15) | 83 | 5% | −₹370 to −₹374 | −₹30,700 to −₹31,063 | −₹39,174 | −₹21,715 / −₹8,986 to −₹9,348 |
| Strong signal 12:30–13:00, under ₹10, sell at 2× | 22 | 50% | +₹24 | +₹521 | −₹1,820 | −₹2,332 / +₹2,854 |
| Same, hold for 10× (else 15:15) | 22 | 14% | −₹263 | −₹5,795 | −₹9,032 | −₹2,268 / −₹3,527 |
| Strong signal 12:30–13:00, under ₹5, sell at 2× | 22 | 45% | −₹3 | −₹55 | −₹1,544 | −₹1,618 / +₹1,562 |

- **Waiting for 10× or 15× loses the most.** Even on the right days the option usually peaks at 2–5× and then decays, and the wrong days lose almost all of it.
- **Sold at 2×, the strong 12:30–13:00 signal roughly breaks even.** That is far better than with no signal (−₹202 a trade at 12:30, both sides, every expiry), but not a profit you can count on.

**4. A lead, not a result: the at-the-money option on the same signal.** This was looked at **after** the first results, so it is in-sample and must be confirmed live.
- Strong signal 12:30–13:00, buy the at-the-money option (₹51 average, about ₹3,300 a lot), sell at 2× or 15:15:
  - 22 days, 64% won, **+₹1,592 a trade**, +₹35,025 in all;
  - +₹14,563 without its best 3 days;
  - first half +₹13,003, second half +₹22,023;
  - bootstrap 90% range of the average: +₹477 to +₹2,710.
- **Without the signal, the same option loses.** Bought at 12:30 on every expiry, both sides, it lost −₹176 a trade. On the side NIFTY had moved so far that day it made +₹296 a trade, with a range of −₹131 to +₹712.
- **The neighbouring windows are weaker.** The first strong signal at 12:00–12:30 made +₹478, at 13:00–13:30 +₹498, and at 13:30–14:00 +₹304 a trade. Each of those turned negative without its best 3 days, and two of the three lost money in one half.
- **So the best window was found by looking.** With 22 days, two or three big days decide it.

**Verdict:**
- **Not validated for the cheap ₹10 option.** The signal finds better days, but the cheap option's 10–15× days are too rare to pay for the rest.
- **The at-the-money version is a lead to watch, not a rule.**
- **No desk buys on expiry day.** That rule stays.

**Live from 14 Dec 2026** (`backend/order_books.py`; tests in `tests/test_order_books.py`):
- **Every minute** the engine reads the ten heaviest stocks' full quotes. For each it records:
  - the order book: total quantity waiting to buy vs to sell, and the best five bids vs offers;
  - price vs yesterday's close and vs VWAP;
  - the last hour's buying pressure.
- **It shows the verdict on Desk TV:** buyers in control, sellers in control, or mixed. The order-book numbers sit beside the verdict but do not decide it yet.
- **Each day's log is saved** as `docs/data/order_books_YYYY-MM-DD.json`. Once enough expiry days are logged, the order book itself can be tested.
- **The expiry gamma watch (paper only)** runs on expiry day and notes 1 lot each of the cheap option (₹10 or less) and the at-the-money option on the signal's side, at the ask. It does this:
  - at the first signal between 12:00 and 14:00;
  - again at the first strong signal between 12:30 and 13:00.
- **The watch follows each option's bid to 15:15.** It records the best multiple, when it reached 1.5×, 2×, 3×, 5×, 10× or 15×, and the rupees after charges, both held to 15:15 and sold at 2×.
- **Nothing is ordered, and no desk buys on it.** The first expiry day scored is Tuesday 15 Dec 2026.
- **It needs about 40 expiry days (around 10 months)** before anyone can say whether either version works.

**Caveats:**
- 114 days in all; the signal windows have only 12–36 cases.
- Weights are today's for every day.
- Fills use minute closes.
- Expiries moved from Thursday to Tuesday in Sep 2025, close to where the halves split (11 Nov 2025).

## 4l. The agent floor, the Charts page, and chart strategies tested on 2022–2026 NIFTY minutes (added 14 Dec 2026)

**The agent floor (Desk TV, top of the order-books card).** Each agent watches one thing and passes its read to the strategist every minute (`backend/agent_floor.py`):

| Agent | Watches | Says |
|---|---|---|
| Stock agents (10) | one heavyweight each: day change, VWAP, last hour's trades, its order book | BUYERS / SELLERS / MIXED per stock |
| Order-book analyst | the ten together, by NIFTY weight (4k's rule) | buyers or sellers in control |
| Volume agent | the last 5 minutes' volume against the day's 5-minute average | SURGE (2× or more), and which side traded |
| News agent | today's scheduled events and fresh strong headlines (30 min) | HIGH / WATCH / QUIET |
| Gamma agent | expiry day and the day before; how far the at-the-money option moves for 50 NIFTY points | EXPIRY / DAY BEFORE / NORMAL |
| Strategist | your rule (4h, still the only call) and the floor | your rule's call, whether the books agree, and an **exit watch** on any option you hold when the books or 60%+ of the weight turn against it |

**Close watch.** On expiry day, the day before it, a scheduled event, fresh strong news, a volume surge or India VIX up 5%+, the floor switches to CLOSE WATCH: the ten order books are read every 15 seconds instead of every minute, and the card glows. It changes how closely the desk looks, not what it buys.

**The Charts page** (second tab). Real 1-minute exchange candles from Upstox, refreshed every 15 seconds (`backend/option_charts.py`, files `cx_*.json` on the data branch):
- NIFTY, every NIFTY option in your INDmoney audit trail that has not expired (OPEN ones first), and the strikes near the money;
- 1, 3 or 5-minute candles; a strategy dropdown that draws its lines on the chart (EMA 9/21, Supertrend, Bollinger, opening range, average price), RSI or MACD in a pane below, and ▲ / ▼ arrows where it turns;
- on an option: its volume, your buys and sells (B / S) at their real times and prices, your price line, and NIFTY below it with the range the options price in and your breakevens (today and at expiry);
- a side panel: what the strategy says now, its tested record, the floor's agents, and your profit or loss per lot at NIFTY levels every 50 points.
- Charting by TradingView's open-source Lightweight Charts, loaded when the tab first opens. The page's indicators are the same arithmetic as the research below; `tests/test_chart_strategies.py` checks every indicator and every arrow against it.

**Minimal text.** Long explanations on the dashboard are folded behind a small ⓘ on each card (`docs/tidy.js`).

**The chart strategies, tested (`quant/run_chart_strategies.py`).** 1,219 days of NIFTY 1-minute candles, 3 Jan 2022 to 11 Dec 2026. Signals from 09:30 to 14:45 on 1, 3 and 5-minute bars. Scored by NIFTY's move 15, 30 and 60 minutes later, and held to the opposite signal. Rough option cost: an at-the-money option moves about half a point per NIFTY point, and the spread, charges and time decay cost about (1 + 60/65 + 0.08 × minutes held) option points, so a 30-minute hold needs about **8.6 NIFTY points** to break even. Halves: 2022–2024 and 2025–2026.

| Strategy (best bar) | Signals a day | NIFTY went its way in 30 min | Average move | After the option cost (each half) |
|---|---|---|---|---|
| EMA 9 / 21 cross (1m) | 14.1 | 49.0% | 0.0 pts | −8.5 / −8.9 |
| RSI 14 bounce 30 / 70 (1m) | 8.7 | 49.0% | −1.0 | −10.1 / −8.9 |
| RSI 14 push 60 / 40 (3m) | 8.0 | 49.7% | +0.8 | −7.6 / −8.2 |
| Supertrend 10, 3 (3m) | 2.7 | 48.1% | +0.4 | −8.1 / −8.6 |
| MACD 12, 26, 9 (5m) | 4.4 | 47.8% | +0.3 | −7.9 / −8.9 |
| Bollinger 20, 2 breakout (5m) | 3.2 | 50.5% | +2.2 | −6.6 / −6.2 |
| Opening range breakout, 15 min (1m) | 1.0 | 51.4% | −1.2 | −11.0 / −8.1 |
| Mix: EMA + RSI + average price (3m) | 9.2 | 50.5% | +1.4 | −7.1 / −7.5 |

**With the heaviest stocks agreeing** (the 4k rule, 541 days from Oct 2024, halves split 7 Nov 2025): the hit rate rises to 51–54% and the average move to about +1 to +2.7 points (Mix on 5-minute bars: 50.6%, +2.7 points; the heavyweights' rule alone on 3-minute bars: 52.4%, +1.8). Still 5–8 points short of the option cost in both halves.

**What this means:**
- **No chart strategy here pays for an option buyer on its own.** On NIFTY minutes, EMA, RSI, MACD, Supertrend and Bollinger signals are close to a coin toss, and the moves they catch are smaller than what an option costs to hold.
- **The heavyweights' agreement helps a little**, about 1–2 points, not enough.
- **The arrows are a read of the move, not a reason to buy.** Each strategy's record sits beside it on the page, marked NO EDGE.
- **The one lead still open** is 4k's expiry-day 12:30–13:00 at-the-money play. It was picked after looking at the data, so the paper watch has to confirm it first.

**Run it:** `python quant/run_chart_strategies.py` (about 40 s). It writes `quant/results/chart_strategies.json` and the page's `docs/models/strategy_record.json`.

## 4m. One paper straddle every trading day, on its own paper money (added 14 Dec 2026)

**Why the paper desk took no F&O trade after 10 Dec.** Two things, both found in the engine's saved state:
- **8–11 Dec: no money.** The paper F&O desk was sized from your real INDmoney F&O buying power (90% of it). Your own trades had used most of it, so the desk had ₹140 (8 Dec), ₹1,215 (9 Dec), ₹822 (10 Dec) and ₹15,163 then ₹6,290 (11 Dec) free, against a straddle that needed ₹21,000–28,000. It skipped every day with "needs more margin than the F&O limit has free". The morning checks said go, with High confidence, on each of those days.
- **From 14 Dec: switched off.** The one-voice change (4i) turned the straddle desk off because your rule buys one side.

**What changed:**
- **The paper F&O desk trades its own paper money:** ₹1,00,000 (repository variable `PAPER_FNO_CAPITAL` to change it), less what its open trades hold. Your INDmoney balance no longer decides whether a paper trade happens. Each trade now says whether the same trade would have fit your INDmoney buying power that moment.
- **The straddle desk is on every trading day.** It buys a call and a put together, so it is not a direction call: your rule still leads every call or put.
- **Unchanged:** the same morning read (India VIX change, the gap, the first 45 minutes' range, the move from the open, strong news), the quant's strike choice (cost against the move the options price, breakevens, spreads, a lean of two strikes toward the morning's move), entry within an hour of 10:00, exits (take profit at +50%, stop at −35%, out by 15:15), one lot. On expiry day it buys next week's expiry.
- **New on each straddle:** the range the options price for today against the straddle's breakevens, so you can see whether the range reaches them.

**What history says about buying a straddle every day (read this before trusting it):**
- The desk's own backtest (NIFTY 2022–2026, option prices modelled from India VIX, 1,219 days): an at-the-money straddle bought at 10:00 and closed by 15:15 lost on average **₹1,251 a day**. It won 23% of days, and no filter among the 2,592 tried (VIX, gap, the days most like today) turned it positive after time decay and costs.
- The live paper record so far: 12 straddles, 5 won, +₹6,590 in all (three big wins in November, five losses in a row in December).
- A bought straddle pays only when NIFTY moves more than the options already price in. On most days it does not. It is now traded every day **to build a live record**, not because it has an edge.

**Upstox load.** The engine now waits a moment and tries once more when Upstox answers "too many requests" (HTTP 429). The status line shows how many calls it made in the last minute and how many were refused.

## 4n. The quantum desk: the best entry and exit plan, from every past day that looks like today (added 14 Dec 2026)

**What it does, once a minute from 09:20** (`backend/quantum.py`, `quantum.json`, the Charts page and a Quantum tile on Desk TV):
- **Every possible rest-of-day at once.** Each NIFTY session since Jan 2022 (1,218 days of 1-minute candles, `docs/models/qbank.npz`) is one possible future for the rest of today: its remaining minute-by-minute moves, replayed from today's price and scaled by today's India VIX against that day's.
- **Weights.** Each past day is weighted by how much it looks like today so far: India VIX and its change, the gap, the move and the range since the open, and how fast prices are moving. The 400 closest days are used.
- **Every plan, on every path.** For calls and puts at the money and 1–2 strikes either side, and the at-the-money straddle, it tries every plan: enter now or on a 20/40-point pullback within the hour, take profit at +20% to +100% or not at all, stop at −15% to −50% or none, hold 15 minutes to 15:15. That is 150 exit plans × 3 entries × 7 options. Each one is played on all 400 paths at the live bid and ask, with the full charges, and priced by Black-Scholes on each option's own implied volatility.
- **The answer.** The plan with the best weighted average result, its chance of profit, its worst 1-in-20 result, the cone of where NIFTY goes (5/25/50/75/95%, purple on the Charts page), and a hold-or-sell plan (sell price, cut price, time) for each NIFTY option you hold.
- **The honest check.** The best of thousands of plans always looks better than it is. So the plan is also picked on half of the past days and scored on the other half. It says **BUY only when both are above zero**; otherwise WAIT.
- **The quantum circuit.** The best plan's chance of profit is measured a second time by amplitude estimation on a simulated quantum computer (`backend/qcircuit.py`, Qiskit 2.6): the results are loaded into the amplitudes of a 4-qubit register (16 profit bands), a comparator flags the bands above zero, and Grover iterations read off the probability. It is a simulator, not quantum hardware. On 60 test days it matched the plain count within **0.4 points** (average 0.1), and the count sat inside the circuit's 95% range every time (`quant/quantum_check.py`). The desk runs without Qiskit if it is not installed.
- **Paper desk.** At most one paper trade a day: the first BUY between 09:30 and 14:00, run on its own plan at live bid and ask, out by 15:15 (`quantum_paper.json`). Nothing is ordered.

**Tested walk-forward, 972 days, Jan 2023–Dec 2026** (`quant/run_quantum_backtest.py`, `docs/models/quantum_record.json`): each day at 10:00 the desk saw only earlier days, picked its plan, and the plan was played on what NIFTY actually did. Option prices are modelled from India VIX, as in the straddle backtest, with a 0.4% + ₹0.25 half spread and full charges.

| | Days | Average a day (1 lot) | Won |
|---|---|---|---|
| Its best plan, every day | 972 | −₹107 | 13% |
| Only when the average looked positive (before the honest check) | 268 | −₹211 | 9% |
| **Its BUY signal (with the honest check)** | **12** | **−₹488** | **0%** |
| The daily straddle on the desk's exit plan | 972 | −₹371 | 3% |
| The daily straddle on fixed exits (+50% / −35% / 15:15) | 972 | −₹1,275 | 16% |

**What it is good for, and what not:**
- **Good:** the forecasts are calibrated. NIFTY's close fell inside the 80% range **78%** of the time. When it said a 40–50% chance of profit, the plan won **44%** of the time (158 days); at 30–40% it won 37%. Its forecast of the straddle's average loss (−₹377) matched what happened (−₹371).
- **Good:** for a straddle, the plan that loses least is the short one (+20% / −15% / about 15 minutes). In the same model that cut the average loss from ₹1,275 to ₹371 a day. The paper straddle desk still uses its fixed exits.
- **Not good:** it found no option-buying plan that beats the spread, the charges and time decay. With the honest check it says BUY on about 1 day in 80, and those days lost too. Expect WAIT most of the time: that is the measurement, not a fault.

## 4o. The position coach: BUY / SELL / HOLD on your phone for each option you hold (added 14 Dec 2026)

**What it does, every 15 seconds from 09:15 to 15:31** (`backend/leg_coach.py`, `positions_coach.json`, chips on Desk TV's agent floor, ntfy pushes to your phone):
- **Reads your INDmoney positions** (`broker.json`, refreshed once a minute) and the live bid of each NIFTY option you hold (Upstox quotes).
- **Pairs your call and put.** A call and a put with the same expiry and quantity are managed as one trade (a straddle or a strangle). If you already sold one leg today, the pair is rebuilt from your realized profit on it.
- **The pair plan** (the rule tested below, `docs/models/leg_rule.json`):
  1. Before either leg has run: HOLD both. A leg becomes the **winner** when it is up 30% from its buy price.
  2. **The winner** is held while it climbs and SOLD when it falls 10% from its best price since then (a trailing exit: "the top is in").
  3. **The other leg**: before expiry day, HOLD to 15:15 (the alert shows its cost; selling it back at cost tested worse). On expiry day, SELL it if it falls to the price where the whole pair is back to zero (cap the loss); the winner trails 30% there, and both are sold if the pair is down 30% before any winner.
  4. Everything still open is SOLD at 15:15.
  5. The rule can also be set to sell the other leg at its cost, at the pair's zero, at half the winner's profit, or with the winner (`leg_rule.json`); the coach follows whatever the study picked.
- **Options you hold alone** follow the single-option exit plan (section 4f), shown on the same chips with no extra pushes.
- **The God's-eye line** in every alert: which side the heaviest stocks' order books favour, what your breadth-and-flow rule says, the quantum desk's 80% range for NIFTY's close and its odds that the option reaches the sell price or the cut price first, and whether the market is with or against this leg.
- **Phone alerts.** One when a leg's instruction changes, a GET READY when the price is within 5% of a sell level, and SELL reminders every 5 minutes (up to 3) while a SELL is not done. At most 12 a day. A **PAUSE** alert if you make 8 or more trades in 30 minutes (once an hour): every round trip pays the spread and the charges again.
- **Alerts only.** Nothing is ordered: you place the order yourself in INDmoney.

Example push:
> **SELL NIFTY 26000 PE @ ~135.00 NOW**
> down 10% from its best ₹150.00: the top is in · locks +₹2,275
> This leg: bought ₹100.00, now ₹135.00, +₹2,275
> Quantum odds: up to ₹150.00 first 20%, down to ₹120.00 first 65%
> market: against this leg. Heaviest stocks: buyers in control, order books +0.20 · Your rule: BUY CALLS · Quantum: NIFTY 25,950–26,100 at the close (8 in 10)
> Alert only: place the order yourself in INDmoney.

**The leg study: which way of managing the two legs keeps the most** (`quant/run_leg_manager.py`, `quant/results/leg_manager.json`). Real NIFTY weekly option 1-minute prices from Upstox's expired-contract archive, every weekly expiry from 27 Sep 2024 to 8 Dec 2026: on each of the three sessions before an expiry and on expiry day, one lot of the at-the-money straddle and of the ±100-point strangle bought at 10:00, with 0.3% slippage and the full charges on every leg, followed minute by minute to 15:15. **912 pairs.** 120 leg rules were tried (the winner at +30/50/75/100%, sold 10/20/30% off its best; the other leg sold at its cost, at the pair's zero, at half the profit, with the winner, or held; with or without a 30% pair stop). The rule was **picked on the expiries before 15 Oct 2025 and scored on the expiries after it**, which the pick never saw.

| Fresh days (after 15 Oct 2025), 1 lot, after charges | Pairs | Hold both to 15:15 | +50% / −35% on the pair | **The coach's rule** | Won (coach) |
|---|---|---|---|---|---|
| Before expiry day: winner at +30%, sold 10% off its best; **other leg held to 15:15** | 360 | −₹316 | −₹235 | **−₹90** | 38% |
| Expiry day: winner at +30%, sold 30% off its best; other leg sold at the pair's zero; pair stop −30% | 120 | −₹1,285 | −₹678 | **−₹538** | 13% |

**What it found:**
- **Selling the winner on a trail from its top is what works.** It cut the average loss of a bought pair by about 70% before expiry day and by about 60% on expiry day, against holding both.
- **Selling the other leg back at its cost did worse than holding it.** Same winner rule, other leg sold at its cost or at the pair's zero: −₹234 a pair on the fresh days, 20% won, against −₹90 for holding it to 15:15. So before expiry day the coach shows your cost but says HOLD to 15:15. On expiry day the tested rule cuts the other leg where the pair is back to zero.
- **It still loses on average.** Bought pairs pay the spread, charges and time decay; the coach makes the loss smaller, it does not turn it into a profit. The median fresh day was −₹648, and on a big trend day selling the winner early costs a lot (the worst: −₹7,928 when holding made +₹7,309).
- The rule on expiry day looked good on the first half (+₹186) and lost on the second (−₹538): expiry-day results swing, so treat that rule with less trust.

## 4p. The fast call: NIFTY breaking with the heaviest stocks behind it, and the trade (added 15 Dec 2026)

**What it does, every engine pass (about 5 seconds), 09:30 to 14:30** (`backend/fast_call.py`, `fast_call.json`, a banner on every tab, ntfy):
- **The break:** NIFTY goes below the lowest price of its last few minutes (above the highest) and has moved fast in the last 3 minutes, seen on two passes in a row.
- **Sellers (buyers) overwhelming the other side:** at least 70% of the ten heaviest stocks' weight is falling (rising) over those 3 minutes, on at least 1.5 times their usual volume for the day, and their last finished minutes closed near the lows (highs). The live best-five order-book balance is shown too.
- **Your rule:** no call against your breadth-and-flow rule's side.
- **One alert with the trade:** `NIFTY DOWN ▼ BUY 26000 PE @ ₹90.00`, then target, stop and exit time, why in one line, and the tested record. Then **one SELL alert** when the option reaches the target, the stop or the time. At most 3 calls a day, 20 minutes apart. Every call is paper-tracked with its result. If you buy it, the position coach follows the same target and stop.
- **The page is faster too.** raw.githubusercontent.com served data files up to 5 minutes old, whatever the `?t=` on the address. The page now reads the data branch at its latest commit (one GitHub API call every 70 seconds, within the 60-an-hour limit; it falls back to the old address if that fails). Phone alerts were never delayed: they go out from the engine within seconds.

**Tested** (`quant/run_fast_call.py`, `quant/results/fast_call.json`, `docs/models/fast_call.json`): real NIFTY minutes, the ten heaviest stocks' real 1-minute candles with volume, and real weekly option minutes from Upstox's expired-contract archive (the four sessions up to each weekly expiry, 27 Sep 2024 to 8 Dec 2026). The at-the-money option was bought at the minute's close plus 0.3% slippage, with full charges and 1 lot. 2,160 combinations were tried (range 10/15/30/60 min; move 0.05–0.25% in 3 min; target +15/25/40%; stop −10/15/25%; hold 10/20/40 min). The best was **picked on the expiries before 15 Oct 2025 and scored on the ones after**.

| Day | Confirm | Picked on (calls · avg) | Fresh days (calls · avg · won) | NIFTY's next 10 min, pts the call's way |
|---|---|---|---|---|
| not expiry day | price only | 79 · +₹197 | 68 · **−₹36** · 38% won | +3.7 |
| not expiry day | broad: 70% of the heavyweights' weight moving that way | 78 · +₹221 | 68 · **−₹36** · 38% won | +3.7 |
| not expiry day | broad + volume 1.5x their pace | 25 · +₹797 | 25 · **−₹250** · 36% won | -2.0 |
| not expiry day | overwhelm: broad + volume + closes at the lows (highs) | 23 · +₹967 | 21 · **−₹117** · 38% won | -1.2 |
| expiry day | price only | 41 · +₹343 | 46 · **−₹308** · 24% won | -13.8 |
| expiry day | broad: 70% of the heavyweights' weight moving that way | 19 · +₹316 | 30 · **−₹165** · 33% won | -3.5 |
| expiry day | broad + volume 1.5x their pace | 18 · +₹552 | 18 · **−₹728** · 11% won | -6.4 |
| expiry day | overwhelm: broad + volume + closes at the lows (highs) | 15 · +₹509 | 13 · **−₹366** · 15% won | -3.9 |

**What it found:** every version made money on the half it was picked on and lost on the fresh half. After a fast break, NIFTY did not keep going far enough to pay for the option: over the next 10 minutes it moved between −14 and +4 points the call's way on average, and the heavyweights' confirmation did not change that. So the alert tells you, within seconds, that the market is breaking and the heaviest stocks are behind it. The trade attached to it is **not a proven edge**: its record is in every alert, and it is paper-tracked live with the order books, which the history does not have.

## 4q. Quantum calls: BUY CALL / BUY PUT on your phone, on the quantum desk's own paper money (added 15 Dec 2026)

**Replaced on 22 Dec 2026 by the 2-hour call (4ad)**: these calls lost on real option prices, so the code was removed. The text below is kept for the record.

**What it did** (`quantum_calls.json`, a QUANTUM bar at the top of every page):
- From 09:20 to 14:30, every time the quantum desk (4n) finds a single-option plan that passes **both** halves of its honest check and points the same way as your rule (4i), the phone gets **"BUY PUT · NIFTY 26050 PE @ ₹70.00 (quantum)"** with the stop, the target if any, the exit time (15:15 at the latest), the chance of profit, the 8-in-10 close range and the desk's tested record.
- It then watches that option at the live bid. When the stop, the target or the time is hit, the phone gets **"SELL 26050 PE @ ₹… · STOP / TARGET / TIME (quantum)"**.
- At most 4 calls a day, 15 minutes apart, one open at a time. Each is paper-tracked at the live ask in and the live bid out, less ₹60 charges a lot. It does not read or need the INDmoney wallet. Nothing is ordered.
- The daily paper straddle (4m) is unchanged.

**Read it with the record in 4n:** the BUY signal's tested days averaged −₹488 a lot, 0% won (12 days). Every alert carries that line.

## 4r. The daily straddle's missed days, and no more false data alarms (added 16 Dec 2026)

**Why the paper straddle took no trade on 14 and 15 Dec:**
- **14 Dec:** the change that switched it back on (4m) went live at 10:21, after that morning's engine had started on the old code. Its 10:00–11:00 window ran on the old code, where the straddle was still off.
- **15 Dec:** the engine crashed at 09:23 and was down until 11:08, the whole window. The morning read had said go. Crashes now restart in seconds (4p).
- Its record was never paused: 12 paper straddles, 5 won, +₹6,590 in all.

**What changed:**
- **If the straddle is not bought by 11:01**, the phone says why: no two-sided market, not enough paper money, the rule off today, or the desk not running in the window.
- **If the broker's margin calculator does not answer**, the straddle is bought on its premium alone. A bought option needs nothing more, so the desk no longer skips the day for that.
- The rule itself is unchanged: 10:00 entry after the first 45 minutes, the quant's strike, +50% / −35% / out by 15:15, one lot.

**The COO's data warnings** ("HTTP Error 502", "503", "read operation timed out"):
- **Retried.** Upstox and GitHub reads are retried once after a passing server fault or a timeout. A quote now waits 20 seconds, not 60, before it is asked again. Writes are never repeated.
- **Cleared.** A desk's error line now clears when it reads cleanly again. Ten desks used to keep an old error all day, which is how one timeout came back at midnight.
- **Only lasting ones.** The COO warns only when a desk's data problem lasts 5 minutes in market hours.
- **Never at night.** His warnings go to the phone only on weekdays from 08:30 to 15:45. One found at night waits for the morning.
- The two other warnings that night were measurements, not faults. The scalping desk has no edge so far (5 targets hit where chance alone gives 34), and the NIFTY forecast was right on direction 37% of 19 days.

## 4s. Quantum: a whole plan for every trade, exits to 15:40, and a pre-open map (added 16 Dec 2026)

**The new hours.** Since 7 Dec 2026, NSE trades NIFTY options that do not expire that day until 15:45. Options expiring that day stop at 15:30.
- **Quantum plans** now run to 15:40 on an option that does not expire today, and to 15:15 on one that does. No new plan after 15:25 (15:10 on expiry day).
- **After 15:29** the minute history ends, so the simulated NIFTY is held still and only time decay is charged. The last 10 minutes are not tested.
- **Unchanged:** the daily paper straddle (+50% / −35% / out by 15:15), the position coach and the fast call.

**Every plan is a whole trade.** Each plan on the Charts page and on the phone carries:
- **Enter:** now at about ₹x, or "if NIFTY reaches y by HH:MM, at about ₹x".
- **Target and stop:** option prices, each with the NIFTY level it is about at.
- **Exit by:** a time, and the cost of one lot.
- The Charts page quantum box lists all plans in a table ("All plans").

**The pre-open map** (backend/preopen_q.py), on the phone and in the purple QUANTUM bar:
- **08:45:** from world markets (the pre-open model). **09:09:** from the NSE pre-open auction price, which sets the open.
- **From the 400 past days most like today** (India VIX, the gap, yesterday's move), it gives:
  - where NIFTY will likely be at 09:20 and at the close;
  - the call or put to buy at 09:20, with its target, stop and exit.
- **09:20:** the plan is bought at the live price only if NIFTY is inside its range and your rule agrees. Otherwise it is called off.
- **Locked:** a BUY alert goes out only if that kind of plan made money in the test below. It did not, so today it sends the map with "no trade before 09:20".

**Tested:** walk-forward from 2 Jan 2023 to 9 Dec 2026, 970 days. Each day is planned only from earlier days. Exits use the plan's own target, stop and time. Spread and charges are included.

| | Open known (09:08 auction) | Open not known (yesterday's close) |
|---|---|---|
| Days it said BUY | 114 (12%) | 62 (6%) |
| Result a lot, those days | **−₹221 average**, 26% won | **−₹452 average**, 34% won |
| What it expected those days | +₹100 | +₹85 |
| By year (open known) | 2023 −₹535 · 2024 −₹76 · 2025 +₹191 · 2026 −₹678 | |
| NIFTY at 09:20 inside its 8-in-10 range | 73% | 39% |
| Close inside its 8-in-10 range | 79% | 71% |

- **The ranges hold; the trade does not.**
- **It liked a put every single day.** The model prices calls and puts with one volatility, and past days fall faster than they rise, so puts look cheap to it. Real put prices already carry that. This flaw is known and not yet fixed.

**The in-day quantum desk with 15:40 exits** (decision at 10:00, 970 days):
- **BUY days:** 11, none won, −₹129 average (with 15:15 exits: 12 days, −₹488).
- **Its best plan every day:** −₹95 a day (−₹107 before).
- **Verdict:** still no edge, so it mostly says wait.

## 4t. The quantum desk tested on real option prices; its BUY calls are off (added 17 Dec 2026)

**Why:** on 17 Dec it sent two BUY PUT calls (09:25 and 11:22), and both hit their stops. Every earlier test priced the options with the desk's own model. A flaw in the model could not show up in its own score.

**The data:** real one-minute NIFTY option prices, Jan 2023 to Jul 2026, from Hugging Face (`thetrademarkk/india-index-options-1m`, CC BY-NC 4.0, educational use). The raw files are not stored here. Scripts: `quant/run_quantum_real.py` and `quant/run_quantum_learned.py`.

**The test:** 851 days, decision at 10:00, only earlier days used. The entry and the exits are on the option's real prices, with spread and charges.

| | Trades | Won | Average a lot |
|---|---|---|---|
| Its BUY days | 38 | 24% | **−₹178** (it expected +₹242) |
| Its best plan, every day | 448 | 35% | +₹42 (2023 −₹178 · 2024 +₹227 · 2025 −₹61 · 2026 +₹176) |

- **The pricing is fine.** The same plan scored on model prices and on real prices agrees (correlation 0.91).
- **The forecast is the problem.** What it expected from a plan and what the plan really made are unrelated (correlation 0.07). The past days that look like today at 10:00 do not tell where NIFTY goes next.
- **It picks puts 4 days in 5** (687 of 851). Past days fall faster than they rise, and its targets are often far (+100%), so a put's rare big win lifts its average.
- **Real volatility at 10:00:** puts are priced at about 0.74 × India VIX, calls at about 0.89 × (median, weekly options).

**A second try:** learn from real results instead of a model (`run_quantum_learned.py`).
- **How:** for the past days like today, take every plan's real result and pick the best.
- **Result:** 731 days, 50 BUY trades, +₹12 average, 38% won. By year it swings from −₹1,209 a trade (2024) to +₹1,518 (2025): no steady edge.

**What changed:**
- **BUY alerts off.** Quantum BUY CALL / BUY PUT alerts stay off until a version makes money on real prices over 30+ trades (`quantum.lock_why`, reading `docs/models/quantum_real_record.json`). The Charts box says why.
- **Still on:**
  - the NIFTY ranges (its 8-in-10 close range held 78%);
  - the plan for any option you look at;
  - the HOLD/SELL plan for options you hold;
  - the paper desk's one paper trade a day, as live evidence.
- **Also found:** the live alert fired on any plan that looked good in any minute from 09:20 to 14:30. That is far looser than the 10:00 test: the best of many noisy readings almost always looks good.

## 4u. Your rule replayed on 2023–2026 real data (added 17 Dec 2026)

**What was missing:** your breadth-and-flow rule leads every call, but the history of the 50 stocks and of option open interest wasn't stored, so it had never been replayed (4h).

**The data:** public Hugging Face datasets. The raw files are not stored here.
- **Stocks:** minute prices of the 50 NIFTY stocks (`xxparthparekhxx/indian-stock-market-minute-data`, fetched by `quant/fetch_hf_nifty50_minutes.py`).
- **Options:** minute prices, volume and open interest of NIFTY options (`thetrademarkk/india-index-options-1m`).

**The replay** (`quant/run_rule_replay.py`):
- the same checks and thresholds as the live rule, every minute;
- traded as the live paper track: 09:45–14:45, never on expiry day, one lot at the money, out when it turns or at 15:25;
- real option prices, half a spread each way, full charges.

**Approximations:**
- today's weights for the 50 stocks (the index's members changed a little over these years);
- NIFTY itself instead of the future for the 15-minute check;
- open interest that updates every few minutes in this data.

| 678 days, Jan 2023 – Jul 2026 | Signals | Made money | NIFTY went its way | Average a lot |
|---|---|---|---|---|
| Traded as live | 612 | 39% | 54% | **−₹161** (2023 −₹70 · 2024 −₹115 · 2025 −₹393 · 2026 +₹48) |
| First signal of the day, held to 15:25 | 565 | 39% | 54% | −₹152 |
| The opposite option at the same moments | 563 | 33% | | −₹358 |

**The honest reading:**
- **A real tilt, too small for option buying.** The rule's side beat the opposite side by about ₹200 a trade, and NIFTY went its way 54% of the time (about +7 points). Buying an option on it still lost to time decay, the spread and charges.
- **It fires on 565 of 678 days**, usually soon after 09:45. The thresholds are easy to meet.
- **Tuned exits didn't hold up.** The best exit on 2023–24 (+30% target, −50% stop) made +₹107 a trade there and lost ₹118 a trade on unseen 2025–26.
- **The live record** (2 signals since 11 Dec, both won) is too short to say more.

## 4v. Your daily loss STOP: ₹5,000 a day (added 17 Dec 2026)

**What it does** (`backend/loss_guard.py`, once a minute with the INDmoney read):
- **Today's P&L** = money booked today − today's estimated charges + how much your open positions moved since yesterday's close. A position carried overnight counts only today's move.
- **At ₹3,500 down (70%):** one warning on your phone, with what you hold.
- **At ₹5,000 down, on two reads in a row:** one STOP alert: sell everything you hold and make no new trades today. One bad read never fires it.
- **After the STOP:**
  - every BUY alert from the desks (fast call, quantum, your rule, Desk TV, position coach) is kept off your phone for the rest of the day;
  - SELL, HOLD and exit alerts still come through;
  - a BUY order that fills in INDmoney after the STOP gets its own alert.
- **Next day** it starts again from zero.
- **Dashboard:** a DAILY LIMIT bar under the tabs (today's P&L, what's left, a meter) turns into a red STOP bar; quantum and fast call bars say "paper only" after it.

**Limits:**
- Alerts only. It never places or cancels an order: you sell.
- It reads INDmoney's own realized and unrealized P&L. If INDmoney is not connected it says so and stays quiet.
- The limit is ₹5,000 unless the `DAILY_LOSS_LIMIT` setting says otherwise.

## 4w. Overnight watch: your options at the next open (added 17 Dec 2026)

**What it does** (`backend/overnight.py`, once a minute from 15:30 to 09:15, only when you carry NIFTY options overnight):
- **The gap.** NIFTY's likely opening gap, from how far world markets have moved since NIFTY's 15:30 close: S&P 500 futures, Nikkei, Hang Seng, the rupee, Brent and the dollar index. GIFT Nifty (NSE IX) is shown beside it: its move since 15:30.
- **Your book at the open.**
  - Each leg's volatility is read from its closing price.
  - It is priced at the open: NIFTY moved by the gap, one night's time value gone, and volatility moved the way India VIX moves with NIFTY (about −4% for a 1% rise).
  - You see the likely P&L against yesterday's close, the 8-in-10 range, the chance the book is up, and what a ±0.5% and ±1% open would do.
- **Your day limit.** It tells you if a gap would use up your ₹5,000 limit (4v) at the open.
- **Phone alerts:**
  - 20:30;
  - 06:45 (Asia and GIFT Nifty open);
  - 08:45 (last read before 09:00);
  - one more if the estimate moves 0.4% or more after 06:45;
  - 09:08, when NSE's pre-open auction sets the open.
- **Dashboard:** an OVERNIGHT bar under the tabs from 15:30 to 09:15.

**The test** (`quant/run_overnight_gap.py`):
- **Data:** two years of hourly world-market prices (Yahoo; that is all it keeps) against NIFTY's real gaps.
- **Method:** one model per check time, fitted on the first half of the days and tested on the second (2025-10 to 2026-12, 293 days). A guess of "no gap" was off by 0.39% on average.

| Check time | Correlation | Gap's side right | When it said 0.3%+ | Off by (average) | 8 in 10 errors |
|---|---|---|---|---|---|
| 18:30 | 0.03 | 49 in 100 | 75 in 100 (8 days) | 0.40% | -0.61% to +0.51% |
| 21:30 | 0.28 | 59 in 100 | 76 in 100 (37 days) | 0.37% | -0.62% to +0.49% |
| 00:30 | 0.44 | 67 in 100 | 84 in 100 (56 days) | 0.35% | -0.55% to +0.46% |
| 06:45 | 0.64 | 64 in 100 | 84 in 100 (92 days) | 0.32% | -0.49% to +0.41% |
| 08:45 | 0.75 | 71 in 100 | 87 in 100 (95 days) | 0.29% | -0.42% to +0.44% |

**The honest reading:**
- **Evening:** no better than a coin flip. The alert says "too early to call" and gives your book's range for a typical open.
- **After the US close, and more so after Asia opens:** a real read. By 08:45 it got the side right 71 in 100 times, 87 in 100 when it said 0.3% or more.
- **GIFT Nifty** couldn't be tested here (no intraday history). Its record against the real open builds up from the first morning.

**Approximations:**
- Black-Scholes, with a night counted as 0.68 of a session (NIFTY's gap variance against its open-to-close variance, 2022–2026).
- Options seldom open exactly at the model price. Read the money as an estimate.
- Alerts only: nothing trades before 09:15.

## 4x. Same signal, other instruments, stricter versions (added 17 Dec 2026)

**The question:** your rule (4u) gets NIFTY's direction right a bit more often than not, but buying the option on it lost money. Would a different instrument, or a stricter version of the rule, pay?

**1. Same trades, five instruments** (`quant/run_rule_structures.py`):
- **Trades:** the 612 trades of the live paper track, 2023–2026.
- **Costs:** real prices, half a spread each way on every leg, full charges.
- **Spread widths:** chosen on 2023–24, judged on 2025–26.

| Instrument | Average a lot | Made money | 2025–26 (unseen) | Money tied up (typical) |
|---|---|---|---|---|
| At-the-money option (live track) | −₹161 | 39% | −₹249 | ₹7,400 |
| NIFTY future | −₹99 | 50% | −₹204 | ₹1.8 L margin |
| Debit spread 100–300 wide | −₹296 to −₹304 | 36–40% | −₹322 to −₹325 | ₹2,800–5,800 |
| Credit spread 100–300 wide | −₹193 to −₹261 | 41–53% | −₹201 to −₹274 | ₹3,800–14,000 |

**Why nothing pays:** the rule's side wins about 6.7 NIFTY points a trade. A round trip costs more than that:
- **future:** about 8.7 points (STT alone is ₹325 a lot);
- **option:** more, from time decay and the spread;
- **spread:** crosses the bid–ask on two legs, twice.

**2. Stricter versions and longer holds** (`quant/run_rule_strength.py`):
- **Versions:** 240, one trade a day, on the first signal.
- **Thresholds:** 60–80% of the weight, 6–9 of the 10 heaviest, option flow 0.2–0.5.
- **Start times:** 09:45, 10:30, 11:30.
- **Holds:** to 15:25, to the next morning, to the next close.

**What it found:**
- **Strong option flow (0.5 or more) was the one ingredient that helped in both halves.** All 59 versions with it were positive in points on 2025–26, and 58 of 59 on 2023–24. They were right 58–67% of the time on 2025–26, about +8 to +18 points a trade.
- **The best version on 2023–24 also held up on 2025–26:** 75% of the weight, 8 of the 10 heaviest, flow 0.5+, from 10:30, to 15:25. On 2025–26 it made 60 trades, was right 62% of the time and averaged +14 points. In a future that is about +₹358 a lot; buying the option still lost ₹143 a lot.
- **None of it is proven.**
  - Trades swing about 120–140 points either way, so every version's result is within chance (t below 1.5).
  - How well a version did on 2023–24 says almost nothing about 2025–26 (correlation −0.14).
  - Holding overnight did not hold up: the next-close hold reversed on 2025–26.
- **A future is the wrong size for a ₹5,000 day limit.** One lot moves ₹6,500 for every 100 NIFTY points, and margin is about ₹1.8 L.

**The honest reading:**
- None of these signals reaches high accuracy after costs. About 55–60% right with a small edge per trade is the most the data shows.
- The levers that do move the result are fewer trades, smaller size and the daily STOP. Nothing in the live desk was changed by this test.

## 4y. Your recovery, watched, and one SELL that stays a SELL (added 18 Dec 2026)

On 18 Dec the open positions got back to about their cost at NIFTY's low (09:36-09:37) and then gave it all back. The desk did not
say "sell" there, for three reasons, all fixed:

1. **A call+put pair rule carried into the next day.** The coach (`backend/leg_coach.py`) runs a call and a put bought together as one
   trade, tested as a same-day trade out by 15:15. A pair still open at the end of its day kept running the next morning and sent
   "HOLD to 15:15" on a put whose exit-plan stop had already traded; the pair also muted the exit plan's alerts for that leg. Now a pair
   ends with its day: legs held from an earlier day are never paired again and follow the exit plan (`book["carried"]`).
2. **Buying more reset a traded stop.** The exit plan (`backend/exit_plan.py`) redid the plan at the new average price, so averaging
   down turned a SELL into a fresh HOLD with a lower stop. Now, once a position's stop has traded, buying more (or selling part) keeps
   the plan and its SELL, with an alert "Still SELL: ... buying more did not reset its stop". A position sold out and bought again is a
   new trade.
3. **Nothing watched the recovery itself.** `backend/loss_guard.py` now sends two alerts on your own P&L, on live option prices every
   15 seconds (`fast()`) as well as INDmoney's minute reads, each after two reads in a row:
   - **BACK NEAR COST**: your positions were ₹5,000 or more under what you paid (yesterday's close counts) and are now within ₹1,000.
     Two a day at most, the second only after sinking ₹5,000 under again.
   - **LOCK IT**: today reached +₹2,000 or more and has given back half of its best. Again only after a new best ₹2,000 higher;
     three a day at most.
   Also: **Still SELL at the open** (09:15-10:00) for a position whose stop traded on an earlier day.

Replayed on 18 Dec's real 1-minute prices of the two puts: BACK NEAR COST at 09:37 (positions -₹146 vs cost, NIFTY's low minute),
LOCK IT at 09:49 (best +₹11,740 at 09:36, then +₹4,626). That is one day, chosen after the fact. These alerts watch your own goal; they
do not forecast the market. On other days the market keeps going your way after you sell, and the exit-plan tests found holding winners
with the stop did better on average. The heaviest stocks' order books did not turn before the 18 Dec reversal: sellers read "strong"
through the 09:37 low and only went neutral at 09:47, 40 points up.

Tests: `tests/test_recovery.py` (made-up numbers). Dashboard: the DAILY LIMIT bar shows today's best and which recovery alerts went out.

## 4z. Do the 50 stocks turn before NIFTY? All 50 order books, one voice per position (added 18 Dec 2026)

**The test** (`quant/run_turn_signal.py`, real 1-minute prices of all 50 stocks and NIFTY, Dec 2022 - Nov 2026, 975 days; rules
picked on Dec 2022 - Dec 2024, checked on 2025 - Nov 2026). At every minute NIFTY was within 0.1% of its day low or high (09:30-15:00),
four reads of the stocks underneath: how much index weight sits at its own day low, how much turned up in the last 5 minutes, whether
fewer stocks confirmed NIFTY's new low than its last one, and whether the small stocks were moving ahead of the heavy ones.

| | test half (2025-26) |
|---|---|
| NIFTY near its day low or high: up over the next 30 minutes | 49.7% (15,282 cases, 462 days) |
| any of the four reads, best threshold from the first half | none beat the plain base rate in both halves |
| all four together, logistic regression / boosted trees: direction over 30 minutes | AUC 0.50 / 0.49 (no information) |
| the same, "a 0.3% turn before 0.15% more": top tenth of scores | 8.4% vs 4.0% base (AUC 0.65), but the 30-minute move after them averaged slightly against the turn |

So near the day's low or high, the 50 stocks underneath do not say which way NIFTY goes next; they only say a bigger move is more likely
(in either direction). That is why the desk does not try to call the low: the recovery alerts (4y) watch your own P&L instead.

**All 50 order books, live** (`order_books.read50`, `order_books.json` `all50`): every stock's whole book and best five prices,
weighted by index weight, with points contributed, shown on the NIFTY 50 page and in each stock's tooltip. Recorded every minute in the
order-book log (`b50`, `t50`, `bw50`) from 18 Dec 2026, because there is no order-book history to test it on before that: context, not
a signal, until it has been tested.

**One voice per position**: a day-high or day-low alert on an option you hold now carries the desk's one instruction for it
("| desk: SELL"), from the position coach (the exit plan for single options, the pair rule for a same-day call+put). **Max loss at
entry**: the first exit-plan alert for a new position says what the stop costs in rupees, and says so plainly when that is more than
what is left of the day's ₹5,000 loss limit.

## 4aa. The swarm: every order book votes, every vote is scored (added 18 Dec 2026)

`backend/swarm.py`, run by the engine every 15 seconds in market hours (`swarm_tick`):

- **93 agents, one per order book the desk can read**:
  - 50 NIFTY stocks (whole book, weighted by index weight);
  - the near-month NIFTY future;
  - 21 strikes around the money, call and put, five levels deep (nearer the money weighs more).
- **Each agent's vote**, from -1 to +1 toward NIFTY: half its order book (buy against sell quantity), half its price over the last 5
  minutes. A put whose buyers pile in votes DOWN.
- **The coordinator** averages each group and weighs the groups: stocks 40%, future 20%, calls 20%, puts 20%. It reads UP or DOWN at
  0.2 or more either way, otherwise NO SIDE.
- **Scorecard** (`swarm_record.json`, kept across days): every minute, the swarm's, each group's and each agent's vote is checked
  against NIFTY 15 minutes later. Moves under 1 point count as neither. It records hit rates and the points made in each call's
  direction, by day, by group and by agent.
- **Group weights** stay fixed until each group has 300 scored calls; then each group weighs by how far its live hit rate is above 45%.

There is no order-book history to test this on before 18 Dec 2026, and the 50-stock test on prices (4z) found no direction at NIFTY's
day lows and highs. So the swarm is a reading with a public record, not a signal: it sends no phone alerts and places no orders until
its record shows an edge. It is shown on the NIFTY 50 page, one cell per agent.

## 4ab. The way out: positions held at a loss, followed to the final call (added 18 Dec 2026)

`backend/way_out.py`, run every 15 seconds from the position coach. Once the NIFTY options you hold are ₹5,000 or more under what you paid
(after estimated round-trip charges), the desk follows them as one book on live sell prices (the bid) until you sell or until the final call
on the trading day before their expiry. Alerts only; it never places an order.

| Alert | When |
|---|---|
| TODAY'S EXIT LEVELS | first read of each day: where NIFTY has to be for no loss, ₹5,000 and ₹10,000 under |
| SELL NOW: loss down to ... / no loss | the loss shrinks to a step (₹15,000, ₹10,000, ₹5,000 under, then no loss), two reads in a row; a step is ready again after the book sinks ₹5,000 under it (6 a day at most) |
| SELL NOW: bounce fading | the book won back ₹4,000+ from its low and gave back 40% of it, two reads in a row (2 a day at most) |
| CLOSE PLAN | 15:20 on days before the final day: what you carry, tomorrow's levels, the chances |
| FINAL CALL / LAST CALL | the day before expiry at 14:30 and 15:10: out by 15:15 |

Levels: each option's implied volatility is read from its live price and priced forward with Black-Scholes on a trading clock (09:15 to 15:30;
weekends and holidays count as no time, each night's gap as 75 minutes). Chances: 4,000 simulated NIFTY paths at that volatility, no drift,
to the final call. They assume volatility stays where it is and say nothing about direction. A check against history: from a NIFTY at
25,750 on a low-VIX Friday, the model gives about 17% for a touch of 25,450 by Monday's close; 742 real low-VIX days gave 15%.

A replay of 18 Dec 2026 on real 1-minute option prices, for a two-put book carried from the day before: SELL NOW: no loss at 09:17, bounce
fading at 09:27 and 09:40, before it fell back. Dashboard: the WAY OUT bar under the daily limit. Tests: `tests/test_way_out.py`.

## 4ac. No rebuy of the same option, every tick on screen, the Agents map (added 21 Dec 2026)

**SWITCH fix** (`backend/trade_call.py`). The one trade could tell you to sell an option on its stop and buy the same option back cheaper,
because the stop and the new buy were read separately. Now the buy has one more gate, "not a rebuy right after a stop": no buy of an
option you hold, no new option of the same kind (put after a put) while a put is being sold on its stop, and none for 30 minutes after a
same-kind stop. The stop still says SELL. Tests: `tests/test_trade_call.py`.

**Every tick** (`docs/live.js`). With ⚡ Live prices on this device on (your Upstox token stays in that browser), the device subscribes to all
50 stocks and the NIFTY future in full mode (price, 5-level book, VWAP, day high and low) and redraws every second: the NIFTY 50 map,
sectors, leaders and laggards, the all-50 order books row, the swarm's votes, the option writers' map and the Desk TV ten heaviest. A
green "LIVE ticks" badge shows the age of the last tick; without it each card shows when the engine published, about a minute behind
(GitHub serves the data files with a cache). The verdicts that need minute bars (breadth & flow, last hour) stay the engine's.

**Agents tab** (`docs/agents.js`). One map of the desk: NIFTY and the desk's call in the middle; nine analysts around it; four gold
gatekeepers that guard what you hold (coach, exit plan, way out, daily limit); the four swarm groups; and on the outer ring the 93 market
agents (50 stocks by sector, the future, 21 calls and 21 puts by strike), coloured by their vote. Dots run along the lines as data flows in,
and a white ring marks an agent that just changed its mind. Tap any dot to see what it watches, what it sees now, what it concludes, how
it decides and its scored record. The feed lists the changes of mind as they happen.

## 4ad. The 2-hour call: the Quantum desk trades again, on a call that made money in the tests (added 22 Dec 2026)

**Why Quantum went quiet:** its BUY alerts were locked on 17 Dec. On real option prices, its 38 BUY days averaged −₹178 a lot with 24% won. It looked for past days that resembled the morning and bought between 09:20 and 10:30, which the new tests show is the worst time to buy.

**What NIFTY really does:** from late morning it tends to keep going the day's way for another 2–3 hours. That held in all 12 years, 2015 to 2026. Before about 11:00 it is a coin flip.

**The call** (`backend/trend_call.py`, the panel at the top of Desk TV, `quantum_calls.json`): two scores from −1 to +1, read every minute.
- **Price:** NIFTY against yesterday's close, today's open and today's average, its place in the day's range, and whether it has left its first 15 minutes.
- **Option money:** put writers against call writers, call volume against put volume, and how dear put protection is against the last 20 days and against 09:31.
- It looks every 10 minutes from 11:46 and fires once a day, the first time the average is 0.50 or more with both scores on the same side (0.20 or more each).

**When it is a BUY on your phone:** only when your breadth-and-flow rule fires the same way at that moment **and** the option has 3 or more days left. Otherwise the phone says "NIFTY likely UP/DOWN for 2 hours · no BUY" with the reason, and the call is followed on paper.

**The exit that stops the give-back:** −30% stop, +50% target, two hours at most. Once the option is 15% up, it is sold when half of its best gain is gone. Without that rule, 61% of trades got to +15%, and 29% of those still ended in a loss.

**Tested on real one-minute option prices** (`quant/run_trend_call.py`, which runs the live code itself; one lot, after the real spread and charges):

| | Trades | Won | Average a lot | Profit factor |
|---|---|---|---|---|
| All calls, 2021–Dec 2026 | 828 | 61% | +₹189 | 1.32 |
| All calls, Jul 2025–Dec 2026, opened once after the rule was written down | 219 | 60% | +₹100 | 1.15 |
| **BUY calls** (your rule agrees, 3+ days left), Dec 2022–Nov 2026 | 192 | 67% | **+₹518** | 2.06 |
| **BUY calls**, Jul 2025–Nov 2026 only | 86 | 63% | **+₹358** | 1.70 |
| Your rule silent, 3+ days left, Jul 2025–Dec 2026 | 77 | 56% | −₹76 | 0.91 |
| Under 3 days left | 322 | 55% | −₹89 | 0.86 |
| The wrong-side option at the same moments | 828 | 43% | −₹416 | 0.56 |

- About one BUY a week. The worst single trade was −₹4,835 a lot, and the worst losing stretch was ₹13,516 a lot.
- **What it does not prove:** the two BUY filters were chosen after all the years had been seen, so expect less than the BUY rows show. The fair number is the second row. Jul–Dec 2025 as a whole lost a little (−₹52 a lot).
- The 50 stocks' history ends in mid-November 2026, so your rule could not be replayed after that.
- Spreads (debit and credit) and futures were tested on the same signal and lost to their costs.
- The live loop was replayed on every day from July to December 2026: all 72 calls came at the same minute, on the same side and with the same grade as in the backtest.

**The switch desk** (`backend/trade_call.py`):
- **SELL what is on the wrong side:** when the 2-hour call fires, an option you hold against it is a SELL (−₹416 a lot on average over the next two hours).
- **BUY only when both agree:** your rule still decides the side, but the one trade buys only when the 2-hour call fires with it, and only in the first 10 minutes. Your rule alone, bought between 09:45 and 10:45 with these exits, lost ₹252 a lot. Its morning alert now reads "leans CALLS/PUTS · no BUY yet".
- **From 15:00, do not carry against the day:** an at-the-money option held overnight against the day's direction lost ₹506 a lot by 09:20 the next morning (964 nights since 2023). With the day's direction it made ₹184, which is not enough to call an edge. One phone alert per option.
- Both desks now name the same option, stop and target.

**The fast call (4p) is off the phone:** its tested record is a loss (21 calls, −₹117 a lot; −₹366 on expiry days), so it runs on paper only, under the same lock the Quantum desk had.

**Costs corrected everywhere:** the tax on selling an option rose from 0.10% to 0.15% on 1 April 2026, and on exercise from 0.125% to 0.15%. The desk still used the old rates. The half spread measured on 21 live chain snapshots is 0.12% + ₹0.10, less than the 0.4% + ₹0.25 the older tests charged.

**Unchanged:** the daily paper straddle, your daily ₹5,000 STOP (it still holds back every BUY alert) and the position coach.

## 4ae. The day exit and the swing desk (added 23 Dec 2026)

**Why nothing fired on 23 Dec:** NIFTY fell 130 points in the morning, then rose 134. The 2-hour call needs a one-way day, and a day that turns around gives it no signal. So we looked for a way to trade the turns themselves.

**Entries on turns: tested, none is good enough for the phone** (`quant/run_day_exit.py` for the swing desk; the rest was research on the same prices, 2021–Dec 2026, one lot, after spread and charges):

| Idea | Result |
|---|---|
| Trade every NIFTY turn, 12 years of index minutes, 59,176 turns | a coin flip: −0.4 points over the next hour |
| 1,791 turn rules on real option prices | 12% made money before Jul 2025; the best 50 of those then lost ₹145 a lot |
| A learner on 75 readings (price, volume, option money, volatility), retrained every quarter | loses at every trade frequency in 2025 and 2026 |
| Straddles at chosen times | −₹120 to −₹440 a lot |
| The 2-hour call earlier (10:25–11:35), later (after 14:00), or twice a day | about zero, −₹200 to −₹460, and −₹9 |
| Deeper in-the-money strikes for the 2-hour call | more rupees per lot and more risk in the same proportion: nothing gained |

**The day exit** (`backend/day_exit.py`, `day_exit.json`): what did pass is a better way out. For every NIFTY option you buy, your phone says SELL at the first of:
- **Stop:** 30% below your price.
- **Lock:** once it has been up 15%, half of its best gain is gone. The phone also says "MOVE STOP to ₹…" as the gain grows.
- **Turn:** NIFTY has come back 0.4 of a normal day's move from its best level for you since you bought.
- **Time:** 15:12, so it is out by 15:15 and not carried overnight.

| At-the-money options bought every 15 minutes, no entry skill | Trades | Average a lot | Won | Worst 5% of trades | Were up 15%, ended in a loss |
|---|---|---|---|---|---|
| Held to 15:15 | 51,546 | −₹175 | 41% | −₹4,672 | 33% |
| **The day exit** | 51,546 | **−₹129** | 49% | **−₹2,629** | **1%** |
| Since Jul 2025: held | 13,356 | −₹180 | 40% | −₹5,004 | 31% |
| Since Jul 2025: the day exit | 13,356 | −₹158 | 48% | −₹2,970 | 1% |
| Expiry day: held | 11,552 | −₹293 | 31% | −₹4,201 | 57% |
| Expiry day: the day exit | 11,552 | −₹108 | 49% | −₹1,547 | 12% |

- **What it does not do:** it does not turn a bad entry into a profit. The average is still a loss without an edge at the entry. It makes the bad trades smaller and keeps gains you already had.
- The turn size (0.4) was picked after seeing 0.15 to 0.5 on all the years; they differ by about ₹30 a lot. The stop and the lock come from the 2-hour call.
- **It speaks for every desk:** the exit plan, the position coach, the trade call and Desk TV all show its SELL at the same moment, and it stays a SELL even if you carry the option overnight.
- **It leaves alone:** options held from an earlier day, a call and a put bought as a pair, and the 2-hour call's own BUY. Those keep their own tested plans. The daily paper straddle is unchanged.

**The swing desk** (`backend/swing_desk.py`, `swing_desk.json`, the panel under the 2-hour call): which way NIFTY is swinging, from what level, and **the level where it turns**, every minute. At each turn it buys one lot on paper, exits by the day exit, and keeps score in the open.
- Tested on 3,628 turns since 2021: 50% won, **−₹37 a lot** on average, −₹90 since Jul 2025. When a turn is confirmed, most of the move is over.
- So it never sends a BUY. Use its level to get out, not to get in.

**Noticed on the way:** the "price of protection" reading in the 2-hour call uses the nearest 50-point strike, so it jumps when NIFTY moves from one strike to the next. A smoother version was tested and the call earned less (+₹125 a lot against +₹189), so the call stays as it was tested.

## 4af. The 2-hour call keeps going after its first trade, and two fixes (added 24 Dec 2026)

**No more "done for today":** after the first trade is closed, the call keeps looking every 10 minutes to 13:59. The panel shows the side it reads now, when it looks next, and the next trade with its entry, stop, target and exit time. After 13:59 it still shows the side, but no new buys: they lost in the tests.

**The later trades run on paper.** `quant/run_trend_call.py` now plays them too (real option prices, after costs, one lot):

| Later trades of a day | Trades | Won | Average a lot |
|---|---|---|---|
| After a BUY call | 103 | 59% | +₹140 |
| … when that BUY won | 92 | 59% | +₹39 |
| … before Jul 2025 / since | 57 / 46 | 56% / 63% | +₹10 / +₹300 |
| After a first call that was paper only | 388 | 59% | −₹106 |

- The first trade of the day carries the edge (192 BUY calls, 67% won, +₹518). A second one is close to break-even, and the difference from zero could be luck.
- On a day whose first call was a BUY, the phone gets one message for each later trade, marked PAPER. On other days it stays on the dashboard.
- Ten filters for a better second trade (stronger score, a longer wait, time of day and so on) were tried. None held up both before and after July 2025 on enough trades.

**Fixed: options bought today were taken for carried ones.** The exit agent did not save a sale made late in the day, and the position coach stops at 15:31 while options now trade later. An option sold in the evening and bought again next morning was then filed as "carried", so neither the day exit nor the pair rule ran on it. Now your order list decides: an option is today's when today's buys cover all you hold of it.

**Fixed: one voice for an option against the call.** The trade desk said SELL while the position card said HOLD. The coach and the exit plan card now show the same SELL. It holds for the call's whole two hours, also after the desk has sold its own option, and once your phone has been told, it stays until you have sold. A straddle with both legs open is left to its own rule.

**Also:** NIFTY's minutes are read fresh for each reading, so it is no longer two to four minutes late.

## 4ag. Gamma exposure (GEX) as a direction and a target: tested, not used (added 27 Dec 2026)

**The method** (a trading video): add up call gamma and put gamma, and one side must be twice the other (the bias); the biggest strike on that side that price has not touched today is the target; enter on a break of the opening low or high. `quant/run_gex.py`, 1,461 days from Dec 2020 to Dec 2026, real option prices after costs, one lot. The video gives no stop, so the main version sells when NIFTY closes beyond the other end of the first 15 minutes.

| Claim | On NIFTY |
|---|---|
| One side is twice the other | under 1% of mornings; at 10:01 calls to puts sits between 0.9 and 1.5 on nine days in ten |
| The method as shown | 6 trades in six years, none won, −₹2,441 a lot |
| Heavy side = direction (against NIFTY's own last 120 days) | right 46–50% of the time, 557–593 days at each of four times |
| Price goes to the biggest strike | heavy side touched on 34% of days from 09:31; the same distance the other way, 38% |
| It picks the good breakouts | gamma strongly with the break: 567 trades, −₹144; against it: 286 trades, −₹13; every break: 1,862 trades, −₹242 |

- **Looser versions:** 36 were run (ratio 1.5, gamma from the day's volume, openings of 5 to 30 minutes, three stops). Of the 27 with 20 trades or more, 10 made money on average, and none by more than luck would give (best t 1.45).
- **Why it says little:** by open interest, calls get heavy after NIFTY has fallen, because writers sell them. By volume, it mostly repeats the move already made (correlation 0.65 to 0.79 with the day so far).
- **As an exit for the 2-hour call:** selling when NIFTY touches the gamma strike made BUY calls ₹424 a lot against ₹518 with the live exits.
- **Total gamma:** BUY calls did better when it was low (66 trades, +₹1,011) than high (59 trades, +₹185). Those are also the volatile days, and over all days NIFTY followed through no more often with low gamma (51%) than with high (54–55%). Not used.
- **What the desk does with gamma:** the Gamma agent shows how many rupees an option moves for 50 NIFTY points near expiry. It gives no direction, and no trade call uses it.

## 4ah. The coach after a second buy, and the jump alert (added 28 Dec 2026)

**Two faults in the position coach, fixed**

- **An option sold and bought again the same day is a new trade.** The coach had kept the first trade's buy price, best price and profit, and sent a SELL that the new trade had not earned. Buying more, or selling part, also starts the count again.
- **A call and a put run as a pair only at equal size**, as the rule was tested. Two sales of 65 do not make a partner for 130.
- **The plan card repeats the coach.** On a straddle leg it had shown its own fixed HOLD, so the card could say HOLD while the phone said SELL. Desk TV also shows a coach's SELL that is newer than the card.

**Can a jump be seen coming?** `quant/run_jump.py`, 1,359 days from Dec 2020 to Dec 2026. A big move is half a normal day's move within 30 minutes; one followed 7.4% of 82,899 readings.

| What pointed the right way before a big move | Right |
|---|---|
| Price score | 50% |
| Option money | 55% |
| 2-hour call | 55% |
| The breadth and flow rule | 52% |
| The 50 stocks | 45% |
| The last 30 minutes | 54% |

These lean on a few days with many readings: counted per day, every one is right 41–50% of the time. Nothing here sees a jump coming.

**Buying in the first minute of a jump** (0.35 of a normal day's move within 10 minutes, beyond the range of the 30 minutes before; at-the-money option, real prices, after costs, the 2-hour call's exits):

| Jumps, 09:30–14:30 | Trades | Won | Average a lot |
|---|---|---|---|
| All | 1,693 | 55% | −₹108 |
| The breadth and flow rule silent | 924 | 53% | −₹236 |
| The rule agrees | 356 | 64% | +₹333 (since Jul 2025: +₹306) |

- An hour after a jump, NIFTY had gone further on 50% of them.
- **The +₹333 is not proven:** without the ten best trades it is +₹67, the average per day is +₹8, and other jump sizes give anything from +₹28 to +₹519.

**The jump alert** (`backend/jump.py`): one phone message in the minute a jump completes, marked "heads-up, not a BUY". It says how far NIFTY has moved, whether the rule agrees, which option you hold it runs against, today's option price and the record above. At most one every 20 minutes; after the daily STOP, only when it runs against an option you hold. Each jump is followed on paper under the swing desk on Desk TV, so a live record builds up.

## 4ai. One word per option you hold (added 28 Dec 2026)

**What was wrong:** a call had hit its 30% stop and was a SELL. A put was bought a minute later, the position coach took the two for a straddle, and one screen went back to HOLD while the plan card said SELL.

**The pair rule is off for your own positions.** `quant/run_pair_gap.py`, Dec 2020 to Dec 2026, a call and a put bought 0 to 60 minutes apart, real option prices, after costs:

| Bought | As a pair | Each on its own exit | Worst 5% (pair / own exit) |
|---|---|---|---|
| Together | −₹354 | −₹233 | −₹3,186 / −₹2,424 |
| 15 minutes apart | −₹315 | −₹198 | −₹3,225 / −₹2,744 |
| 45 minutes apart | −₹147 | −₹50 | −₹2,958 / −₹2,811 |

The pair rule did worse at all eight gaps, by ₹96 to ₹121 a trade (by ₹27 to ₹94 since Jul 2025). Holding both sides lost money either way. The daily paper straddle has its own rule and is unchanged.

**How it works now**

- **Every option you bought today has one exit** (`backend/day_exit.py`): 30% stop, half the gain once up 15%, NIFTY turning, out by 15:15. Carried options follow the exit plan.
- **A stop that has been hit stays a SELL until you are out**, whatever else you buy.
- **All screens repeat it:** if the coach, the plan card or the exit plan says SELL, Desk TV, the agent floor, the agents page and the exit card all say SELL.
- `tests/test_one_word.py` plays 600 random days of buying and selling through the desks and fails if any two disagree.

## 4aj. The switch on days that turn round (added 30 Dec 2026)

**What was wrong:** NIFTY went up to 25,496 at 09:47 and down to 25,027 at 15:02. Your rule was on calls in the morning and turned to puts at 12:15, but no message said "sell the calls, buy the puts": the 2-hour call had fired at 11:48, while your rule was silent, so its puts stayed on paper for the day.

**Tested first.** `quant/run_switch.py`, real NIFTY option prices after costs, the exit of the 2-hour call, 3 or more days to expiry:

| When your rule turns round during the day (09:46–14:06) | Days | Won | A lot | Since Jul 2025 |
|---|---|---|---|---|
| Buy the new side | 23 | 70% | +₹555 | 10 days, +₹723 |
| Keep the old side | 23 | 22% | −₹1,030 | 10 days, −₹1,385 |
| The day's first signal of your rule, bought on its own | 474 | 49% | −₹264 | 196 days, −₹265 |

- **23 days is a small record.** Without its two best days the average is +₹311. Bought 1 to 10 minutes later it made ₹710 to ₹944; when the turn had to last 2 or 3 minutes first, ₹329 and ₹77. Two other ideas (the 2-hour reading turning, and both turning) did not hold up after July 2025 and are not used.
- With under 3 days to expiry the new side lost ₹305 a lot, so then the desk only says what to sell.

**Options against the market are a SELL half an hour earlier.** A reading of 0.50 or more between 11:16 and 11:45: an option against it won 38% and lost ₹452 a lot (448 days; ₹120 with no reading). It is no BUY yet.

**How it works now**

- **One message at the first turn of the day:** `SWITCH to PUTS: SELL ..., then BUY ...`, one lot, with target, stop and exit time (`backend/trend_call.py`). MOVE STOP and SELL follow by phone.
- **After your daily STOP, with under 3 days left, or when you already hold the new side:** only what to sell.
- **An option you buy against the turn** gets its own SELL within a minute or two.
- **The plan card repeats the phone.** A BUY stays on the card for its ten minutes, also when your rule is silent for a moment. The agent floor no longer says BUY CALLS while the card says wait.
- **Phone alerts:** a SELL or SWITCH that fails to go out is tried again for five minutes. BUY alerts kept back by the STOP are counted apart, no longer as "failed".

## 5. Strategies traders teach, where they fail, and the fix

From public sources (Zerodha Varsity, Zerodha's *In The Money*, TradingView, Groww, StockCharts, and Quantsapp's public one-year NIFTY futures backtests with costs).

| Strategy | Where it loses | What helps (to test) |
|---|---|---|
| First 5-minute candle break (2R) | Quiet days, gap-ups of 0.4%+; negative without its 25 best trades | Skip big gap-ups; reverse once after a failed break before 11:00 |
| 15-min opening range breakout | Choppy days that break and swing back (−₹2.5 L); net −₹55.8k | Fade a close back inside the range within 30 minutes |
| Long-window ORB (9:15–11:15, 3-min) | The short side; option buying in 2025 | Long-only on spot; shorts only below the previous day's low |
| Previous day high/low break | Choppy and quiet days, gap-ups | Fade a failed break (15-min close back inside) |
| Gap-and-go | Big gap-downs, VIX above 14.5 | Fade the gap instead: **full-gap fade was net positive (+₹47.7k)** |
| CPR narrow / wide | Quiet days, whipsaws | Narrow CPR: trade the break; wide: fade it |
| EMA 9/21 crossover | Sideways markets, quiet days | 15-min with an ATR buffer and the 200-SMA filter (**+₹32.4k net**); stop crossovers after 3 before noon |
| 9 EMA × VWAP | Quiet days, weekly expiry | VWAP slope filter (needs futures volume) |
| VWAP + RSI fade | Trend days (−₹2 L) | After two stopped fades, trade with the move |
| Supertrend (10,3) intraday | Quiet days, expiry | The slower Heikin-Ashi version held overnight was net positive (+₹84k) |
| 5 EMA alert candle | Trend days; the worst result reviewed (−₹3.95 L) | Reverse when stopped |
| Inside bar / NR7 | False breaks, high VIX | Fade the failed break |
| Bollinger squeeze / re-entry | Choppy (squeeze) and trend (re-entry) days | Wider stops; skip expanding bands |
| MACD 1-min scalp | Costs on quiet days (−₹1.68 L) | 15-min with ADX 25+ |
| 9:20 short straddle | Choppy days stop both legs | Move the other leg's stop to cost (the only net-positive straddle version) |
| 3 PM breakout | No verifiable record | Only in the day's direction |

**Common lessons**
- **Quiet days kill breakouts; trend days kill fades.** No live rule reliably tells them apart in advance. The ADX "switch regimes" router lost money in its public test.
- **Costs turn many systems negative**, so trade less often and hold for bigger moves.
- **Validate every filter out of sample.** Most public results cover one year only.

## 6. Risk on every trade

- **Before entry,** each trade has a stop and a target. The Audit tab shows risk (₹ to the stop), reward (₹ to the target), R:R and capital.
- **Position size** comes from the account, not from a guess: capital per lot (above), the desk's money limits, and daily loss caps.
- **Exits protect profit:** trailing stops, breakeven moves, momentum exits and time stops, all tested in the backtester.

## 7. Data and schedule

- **NIFTY 50 1-minute database:** every minute since 3 Jan 2022, in one SQLite file (`nifty50_1m.sqlite` on the `charts` branch), updated after every close.
  - The view `nifty50_1m` has day, time, open, high, low and close.
  - The table `days` has one row per session, with NSE's official close.
- **Engine:** runs through market hours on GitHub Actions and publishes to the dashboard about every 15 seconds. It skips exchange holidays.
- **Macro read:** `macro.json` every minute (world prices about every 2 minutes from Yahoo Finance, India from Upstox). The weights and tested rates are in `docs/models/macro_model.json` and `docs/models/macro_intraday.json`. Re-measure with `python quant/run_macro_research.py` and `python quant/run_macro_intraday.py <nifty50_1m.sqlite> docs/models/macro_intraday.json`.
- **Research:** every Saturday (workflow `research`), or on demand from GitHub → Actions → research → Run workflow.

## 8. Words used on the dashboard

| Term | Meaning |
|---|---|
| **Profit factor (PF)** | Money won ÷ money lost; above 1 makes money. |
| **Win rate** | Share of trades that made money. |
| **Drawdown** | The fall from the account's high point. |
| **R:R** | Reward ÷ risk planned at entry. |
| **ATR** | The market's typical candle size; used to set stops. |
| **EMA** | Exponential moving average. |
| **VWAP** | Session average price. |
| **ITM option** | An option already in profit at the strike: it moves almost like the index and loses less time value. |
| **Paper** | Simulated trades with real prices, no money. |
| **Practice (sandbox)** | Upstox's practice exchange. |
| **Live** | Real orders. |

---

*Research and paper trading. Not investment advice. Past results do not promise future returns.*

Older documentation of the research-team tools: [docs/legacy-research-team.md](docs/legacy-research-team.md).

/* Charts: NIFTY and your INDmoney options on real 1-minute exchange candles (backend/option_charts.py), with the chart strategies drawn
   on them, your own buys and sells, and where each option starts making money. Indicators are the same arithmetic as
   quant/run_chart_strategies.py (tests/test_chart_strategies.py checks the two agree), whose 2022-2026 record sits beside each one.
   Charting: TradingView's open-source Lightweight Charts, loaded when the tab is first opened. Nothing here places an order. */
const CHX = (() => {
  /* ------------------------------------------------------------------------------------------------ indicators (pure) */
  function ema(x, n) { const a = 2 / (n + 1), o = new Array(x.length); if (!x.length) return o; o[0] = x[0]; for (let i = 1; i < x.length; i++) o[i] = a * x[i] + (1 - a) * o[i - 1]; return o; }
  function rsi(c, n = 14) {
    const o = new Array(c.length).fill(50); let g = 0, l = 0;
    for (let i = 1; i < c.length; i++) {
      const d = c[i] - c[i - 1], up = Math.max(d, 0), dn = Math.max(-d, 0);
      if (i <= n) { g += up / n; l += dn / n; } else { g = (g * (n - 1) + up) / n; l = (l * (n - 1) + dn) / n; }
      if (i >= n) o[i] = l === 0 ? 100 : 100 - 100 / (1 + g / l);
    }
    return o;
  }
  function supertrend(h, l, c, n = 10, k = 3) {
    const N = c.length, trend = new Array(N).fill(1), line = new Array(N).fill(null); let atr = 0, ub = 0, lb = 0;
    for (let i = 0; i < N; i++) {
      const pc = i ? c[i - 1] : c[0], tr = Math.max(h[i] - l[i], Math.abs(h[i] - pc), Math.abs(l[i] - pc));
      atr = i ? (atr * (n - 1) + tr) / n : tr;
      const mid = (h[i] + l[i]) / 2, bu = mid + k * atr, bl = mid - k * atr;
      if (i === 0) { ub = bu; lb = bl; line[i] = lb; continue; }
      ub = (bu < ub || c[i - 1] > ub) ? bu : ub; lb = (bl > lb || c[i - 1] < lb) ? bl : lb;
      trend[i] = c[i] > ub ? 1 : c[i] < lb ? -1 : trend[i - 1];
      line[i] = trend[i] > 0 ? lb : ub;
    }
    return { trend, line };
  }
  function macd(c) { const a = ema(c, 12), b = ema(c, 26), m = a.map((x, i) => x - b[i]); return { m, s: ema(m, 9) }; }
  function bollinger(c, n = 20, k = 2) {
    const mid = new Array(c.length).fill(null), up = mid.slice(), lo = mid.slice();
    for (let i = n - 1; i < c.length; i++) {
      let s = 0; for (let j = i - n + 1; j <= i; j++) s += c[j]; const mu = s / n;
      let v = 0; for (let j = i - n + 1; j <= i; j++) v += (c[j] - mu) ** 2; const sd = Math.sqrt(v / n);
      mid[i] = mu; up[i] = mu + k * sd; lo[i] = mu - k * sd;
    }
    return { mid, up, lo };
  }
  function crosses(a, b) {
    const B = Array.isArray(b) ? b : a.map(() => b), s = new Array(a.length).fill(0);
    for (let i = 1; i < a.length; i++) {
      if (a[i] == null || a[i - 1] == null || B[i] == null || B[i - 1] == null) continue;
      if (a[i] > B[i] && a[i - 1] <= B[i - 1]) s[i] = 1; else if (a[i] < B[i] && a[i - 1] >= B[i - 1]) s[i] = -1;
    }
    return s;
  }
  function sessionAvg(c, m) { const o = []; let t = 0, n = 0; for (let i = 0; i < c.length; i++) { if (m[i] === 0 || i === 0) { t = 0; n = 0; } t += c[i]; n++; o.push(t / n); } return o; }
  /* bars: [{t, o, h, l, c, v, m: minute of the day the bar starts (0 = 09:15), day}] -> +1 / -1 / 0 per bar, and the lines to draw */
  function strategy(name, bars) {
    const o = bars.map((b) => b.o), h = bars.map((b) => b.h), l = bars.map((b) => b.l), c = bars.map((b) => b.c), m = bars.map((b) => b.m);
    const z = () => new Array(bars.length).fill(0);
    let sig = z(), lines = [], pane = { kind: 'rsi', rsi: rsi(c) };
    if (name === 'ema_9_21') { const a = ema(c, 9), b = ema(c, 21); sig = crosses(a, b); lines = [['EMA 9', a, '#29d3ee'], ['EMA 21', b, '#ffb64a']]; }
    else if (name === 'rsi_30_70') { const r = pane.rsi; sig = z(); crosses(r, 30).forEach((x, i) => { if (x > 0) sig[i] = 1; }); crosses(r, 70).forEach((x, i) => { if (x < 0) sig[i] = -1; }); pane.lines = [30, 70]; }
    else if (name === 'rsi_60_40') { const r = pane.rsi; sig = z(); crosses(r, 60).forEach((x, i) => { if (x > 0) sig[i] = 1; }); crosses(r, 40).forEach((x, i) => { if (x < 0) sig[i] = -1; }); pane.lines = [40, 60]; }
    else if (name === 'supertrend') { const st = supertrend(h, l, c); sig = st.trend.map((t, i) => (i && t !== st.trend[i - 1] ? t : 0)); lines = [['Supertrend', st.line, '#c792ff']]; }
    else if (name === 'macd') { const x = macd(c); sig = crosses(x.m, x.s); pane = { kind: 'macd', m: x.m, s: x.s }; }
    else if (name === 'bollinger') { const b = bollinger(c), U = b.up.map((v) => (v == null ? 1e12 : v)), D = b.lo.map((v) => (v == null ? -1e12 : v)); sig = z(); crosses(c, U).forEach((x, i) => { if (x > 0) sig[i] = 1; }); crosses(c, D).forEach((x, i) => { if (x < 0) sig[i] = -1; }); lines = [['Upper', b.up, '#5b7bb0'], ['Middle', b.mid, '#3d5a8a'], ['Lower', b.lo, '#5b7bb0']]; }
    else if (name === 'orb_15') {
      sig = z(); let hi = null, lo = null, done = false;
      const H = [], L = [];
      for (let i = 0; i < bars.length; i++) {
        if (m[i] === 0) { hi = h[i]; lo = l[i]; done = false; } else if (m[i] < 15) { hi = Math.max(hi, h[i]); lo = Math.min(lo, l[i]); }
        else if (!done && hi != null) { if (c[i] > hi) { sig[i] = 1; done = true; } else if (c[i] < lo) { sig[i] = -1; done = true; } }
        H.push(m[i] >= 15 ? hi : null); L.push(m[i] >= 15 ? lo : null);
      }
      lines = [['Range high', H, '#2de3a5'], ['Range low', L, '#ff5f75']];
    } else if (name === 'mix') {
      const e9 = ema(c, 9), e21 = ema(c, 21), r = pane.rsi, av = sessionAvg(c, m);
      const bull = c.map((x, i) => e9[i] > e21[i] && r[i] > 55 && x > av[i]), bear = c.map((x, i) => e9[i] < e21[i] && r[i] < 45 && x < av[i]);
      sig = z(); for (let i = 1; i < c.length; i++) { if (bull[i] && !bull[i - 1]) sig[i] = 1; else if (bear[i] && !bear[i - 1]) sig[i] = -1; }
      lines = [['EMA 9', e9, '#29d3ee'], ['EMA 21', e21, '#ffb64a'], ['Average price', av, '#8b98b5']]; pane.lines = [45, 55];
    } else if (name === 'vwap') {
      const v = bars.map((b) => b.v || 0); let tp = 0, tv = 0; const vw = [];
      for (let i = 0; i < bars.length; i++) { if (m[i] === 0 || i === 0) { tp = 0; tv = 0; } tp += (h[i] + l[i] + c[i]) / 3 * v[i]; tv += v[i]; vw.push(tv ? tp / tv : c[i]); }
      sig = crosses(c, vw); lines = [['VWAP', vw, '#ffd27a']];
    }
    return { sig, lines, pane };
  }
  /* 1-minute candles -> bars of `bar` minutes, grouped from 09:15 as the research does */
  function resample(c1, bar) {
    if (bar === 1) return c1;
    const out = []; let cur = null;
    for (const k of c1) {
      const g = k.day + ':' + Math.floor(k.m / bar);
      if (!cur || cur.g !== g) { cur = { g, t: k.t, o: k.o, h: k.h, l: k.l, c: k.c, v: k.v, m: Math.floor(k.m / bar) * bar, day: k.day }; out.push(cur); }
      else { cur.h = Math.max(cur.h, k.h); cur.l = Math.min(cur.l, k.l); cur.c = k.c; cur.v += k.v; }
    }
    return out;
  }
  /* a series file -> 1-minute candles with IST minute-of-day and day */
  function candles(s) {
    const out = [];
    for (const r of (s && s.c) || []) {
      const t = s.t0 + 60 * r[0], d = new Date((t + 19800) * 1000), m = d.getUTCHours() * 60 + d.getUTCMinutes() - 555;
      out.push({ t, o: r[1], h: r[2], l: r[3], c: r[4], v: r[5] || 0, m, day: d.toISOString().slice(0, 10) });
    }
    return out;
  }
  /* Black-Scholes and where an option breaks even (as payoff.js, kept here so this page stands alone) */
  const erf = (x) => { const s = x < 0 ? -1 : 1, a = Math.abs(x), t = 1 / (1 + 0.3275911 * a); return s * (1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-a * a)); };
  const N = (x) => 0.5 * (1 + erf(x / Math.SQRT2));
  function bs(S, K, Tm, iv, kind) {
    const T = Math.max(Tm, 0) / 375 / 252, intr = Math.max(0, kind === 'CE' ? S - K : K - S);
    if (T <= 0 || !(iv > 0)) return intr;
    const v = iv * Math.sqrt(T), d1 = (Math.log(S / K) + v * v / 2) / v, d2 = d1 - v;
    return kind === 'CE' ? S * N(d1) - K * N(d2) : K * N(-d2) - S * N(-d1);
  }
  const costPerUnit = (paid, lot = 65) => (40 * 1.18 + 0.0015 * paid * lot + 0.0005 * paid * lot) / lot;   /* brokerage + GST, STT, the rest: about Rs 0.8 a unit */
  function breakeven(o) {
    /* o: {kind, K, paid, iv (fraction), minsToExpiry, minsLeftToday, lot}; NIFTY levels where the option is worth what was paid plus charges */
    const need = o.paid + costPerUnit(o.paid, o.lot), sgn = o.kind === 'CE' ? 1 : -1;
    const atExpiry = o.K + sgn * need;
    const Tc = Math.max(0, o.minsToExpiry - o.minsLeftToday);
    let lo = o.K - 3000, hi = o.K + 3000;
    const f = (S) => bs(S, o.K, Tc, o.iv, o.kind) - need;
    if (f(lo) * f(hi) > 0) return { atExpiry, today: null, need };
    for (let i = 0; i < 60; i++) { const mid = (lo + hi) / 2; if (f(lo) * f(mid) <= 0) hi = mid; else lo = mid; }
    return { atExpiry, today: (lo + hi) / 2, need };
  }
  function pnlAt(o, S, minsAhead) { const v = bs(S, o.K, Math.max(0, o.minsToExpiry - minsAhead), o.iv, o.kind); return (v - o.paid - costPerUnit(o.paid, o.lot)) * o.lot; }
  /* IST clock: minutes of trading left today (0 on weekends and after 15:30), and trading minutes from now to 15:30 on expiry day */
  function clock(ms) {
    const d = new Date(ms + 19800e3), hm = d.getUTCHours() * 60 + d.getUTCMinutes(), wd = d.getUTCDay(), trading = wd >= 1 && wd <= 5;
    return { today: d.toISOString().slice(0, 10), hm, left: trading ? Math.max(0, Math.min(375, 930 - hm)) : 0 };
  }
  function minsToExpiry(T, exp) {
    if (!exp || exp < T.today) return 0;
    let days = 0; const a = new Date(T.today + 'T00:00:00Z'), b = new Date(exp + 'T00:00:00Z');
    for (let d = new Date(a.getTime() + 864e5); d <= b; d = new Date(d.getTime() + 864e5)) { const w = d.getUTCDay(); if (w >= 1 && w <= 5) days++; }
    return T.left + 375 * days;
  }
  return { clock, minsToExpiry, ema, rsi, supertrend, macd, bollinger, crosses, sessionAvg, strategy, resample, candles, bs, breakeven, pnlAt, costPerUnit };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = CHX;

/* ------------------------------------------------------------------------------------------------ the page */
if (typeof document !== 'undefined') (() => {
  const LIB = 'https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js';
  const STRATS = [['ema_9_21', 'EMA 9 / 21'], ['supertrend', 'Supertrend'], ['rsi_30_70', 'RSI bounce 30/70'], ['rsi_60_40', 'RSI push 60/40'], ['macd', 'MACD'],
    ['bollinger', 'Bollinger breakout'], ['orb_15', 'Opening range'], ['mix', 'Mix: EMA + RSI + avg'], ['vwap', 'VWAP (options)'], ['heavy', 'Heaviest stocks\' control']];
  const css = `
#t-pro .px{padding:0;overflow:hidden}.px-top{display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding:10px 12px;border-bottom:1px solid var(--line);background:rgba(6,14,28,.6)}
.px-chips{display:flex;gap:6px;flex-wrap:wrap;flex:1;min-width:0}.px-chip{font:600 12px var(--mono,monospace);padding:5px 10px;border-radius:8px;border:1px solid #24375c;background:#0d1a33;color:#cbd6ea;cursor:pointer;white-space:nowrap}
.px-chip.on{border-color:#4f8cff;color:#fff;background:#13305f}.px-chip i{font-style:normal;font-size:9.5px;margin-left:5px;padding:1px 5px;border-radius:4px;background:#1f6b4a;color:#c8ffe6}
.px-ctl{display:flex;gap:6px;align-items:center;flex-wrap:wrap}.px-ctl select,.px-ctl button{background:#0d1a33;border:1px solid #24375c;color:#dbe4f5;border-radius:8px;padding:5px 8px;font:12px inherit;cursor:pointer}
.px-ctl button.on{border-color:#4f8cff;color:#fff}.px-body{display:grid;grid-template-columns:minmax(0,1fr) 300px;min-height:520px}
@media(max-width:900px){.px-body{grid-template-columns:minmax(0,1fr)}}
.px-ch{position:relative;min-width:0;border-right:1px solid var(--line)}.px-c{width:100%}.px-c1{height:400px}.px-c2{height:110px;border-top:1px solid #14203a}.px-c3{height:150px;border-top:1px solid #14203a}
@media(max-width:640px){.px-c1{height:320px}}
.px-lg{position:absolute;left:10px;top:8px;z-index:3;font:11px var(--mono,monospace);color:#9fb0cc;pointer-events:none;display:flex;gap:10px;flex-wrap:wrap}.px-lg b{color:#e8eef9}
.px-lg2{position:absolute;left:10px;z-index:3;font:10.5px var(--mono,monospace);color:#7f90ad;pointer-events:none}
.px-side{padding:10px;display:flex;flex-direction:column;gap:8px;background:rgba(6,14,28,.35)}
.px-box{background:#0b1730;border:1px solid #1d2f52;border-radius:10px;padding:9px 10px}.px-box small{display:block;font-size:10px;letter-spacing:.8px;text-transform:uppercase;color:var(--mut);margin-bottom:5px}
.px-big{font:800 20px var(--mono,monospace);letter-spacing:.5px}.px-big.up{color:#2de3a5}.px-big.down{color:#ff5f75}.px-big.flat{color:#cbd6ea}
.px-t{font-size:12px;color:#b8c7e0;line-height:1.45}.px-t b{color:#e8eef9}.px-k{display:grid;grid-template-columns:1fr auto;gap:2px 8px;font-size:12px;color:#b8c7e0}.px-k b{font:600 12px var(--mono,monospace);color:#e8eef9;text-align:right}
.px-tk{margin-top:6px;padding-top:6px;border-top:1px solid #1d2f52;grid-template-columns:auto 1fr}.px-tk span{white-space:nowrap}.px-pl{margin-top:6px;font-size:11px;color:#b8c7e0}.px-pl summary{cursor:pointer;color:#9fb3d6}.px-tb{margin-top:4px;font:11px/1.45 var(--mono,monospace);color:#cbd6ea}.px-tb>div{padding:3px 0;border-top:1px solid #16243f}.px-tb>div.ok{color:#8ff0bf}.px-tb b{color:#e8eef9}
.px-tag{display:inline-block;font:700 10px var(--mono,monospace);padding:2px 6px;border-radius:5px;margin-left:6px}.px-tag.no{background:#3a1520;color:#ffb3bf}.px-tag.ok{background:#0f3a2a;color:#8ff0bf}
table.px-pl{width:100%;border-collapse:collapse;font:11.5px var(--mono,monospace);color:#cbd6ea}table.px-pl td,table.px-pl th{padding:2px 3px;text-align:right}table.px-pl th{color:var(--mut);font-weight:500;font-size:10px}
table.px-pl td:first-child,table.px-pl th:first-child{text-align:left}table.px-pl .u{color:#8ff0bf}table.px-pl .d{color:#ffb3bf}table.px-pl tr.now td{background:rgba(79,140,255,.12)}
.px-empty{padding:40px 16px;color:var(--mut);font-size:13px;text-align:center}
details.ex{margin:0;padding:8px 12px;border-top:1px solid var(--line);font-size:12px;color:var(--mut)}details.ex summary{cursor:pointer;color:#7f90ad;list-style:none}details.ex summary::-webkit-details-marker{display:none}
details.ex[open] summary{margin-bottom:6px}details.ex p{margin:4px 0;line-height:1.5}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const $ = (i) => document.getElementById(i), el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const rs = (v) => (v == null || isNaN(v) ? '—' : (v < 0 ? '−₹' : '₹') + Math.abs(Math.round(v)).toLocaleString('en-IN')), f0 = (v) => (v == null ? '—' : Math.round(v).toLocaleString('en-IN'));
  const jget = async (f) => { try { return typeof get === 'function' ? await get(f) : null; } catch (e) { return null; } };
  const jraw = async (u) => { try { const r = await fetch(u, { cache: 'no-store' }); return r.ok ? await r.json() : null; } catch (e) { return null; } };
  const P = { sel: 'cx_NIFTY', bar: 1, strat: 'ema_9_21', idx: null, data: {}, audit: null, ob: null, chain: null, rec: null, lib: null, charts: null, key: '' };
  try { const s = JSON.parse(localStorage.getItem('px') || '{}'); Object.assign(P, { bar: s.bar || 1, strat: s.strat || 'ema_9_21', sel: s.sel || 'cx_NIFTY' }); } catch (e) { }
  const save = () => { try { localStorage.setItem('px', JSON.stringify({ bar: P.bar, strat: P.strat, sel: P.sel })); } catch (e) { } };

  function loadLib() {
    if (window.LightweightCharts) return Promise.resolve(window.LightweightCharts);
    if (P.lib) return P.lib;
    P.lib = new Promise((ok, no) => { const s = document.createElement('script'); s.src = LIB; s.onload = () => ok(window.LightweightCharts); s.onerror = no; document.head.appendChild(s); });
    return P.lib;
  }
  function skeleton() {
    const root = $('px'); if (!root || root.dataset.ok) return; root.dataset.ok = '1';
    const top = el('div', 'px-top'), chips = el('div', 'px-chips'); chips.id = 'px-chips';
    const ctl = el('div', 'px-ctl');
    [1, 3, 5].forEach((b) => { const x = el('button', P.bar === b ? 'on' : '', b + 'm'); x.dataset.bar = b; x.onclick = () => { P.bar = b; save(); ctl.querySelectorAll('button[data-bar]').forEach((y) => y.classList.toggle('on', +y.dataset.bar === b)); draw(true); }; ctl.append(x); });
    const sel = el('select'); sel.id = 'px-strat'; STRATS.forEach(([k, n]) => { const o = el('option', '', n); o.value = k; if (k === P.strat) o.selected = true; sel.append(o); });
    sel.onchange = () => { P.strat = sel.value; save(); draw(true); }; ctl.append(sel);
    const strikes = el('select'); strikes.id = 'px-strikes'; strikes.onchange = () => { if (strikes.value) { P.sel = strikes.value; save(); pick(); } }; ctl.append(strikes);
    top.append(chips, ctl);
    const body = el('div', 'px-body'), ch = el('div', 'px-ch');
    ['px-c1', 'px-c2', 'px-c3'].forEach((id) => { const d = el('div', 'px-c ' + id); d.id = id; ch.append(d); });
    const lg = el('div', 'px-lg'); lg.id = 'px-lg'; ch.append(lg);
    const side = el('div', 'px-side'); side.id = 'px-side';
    body.append(ch, side);
    const ex = el('details', 'ex'); ex.innerHTML = '<summary>ⓘ How to read this</summary>' +
      '<p>Real 1-minute exchange candles from Upstox, every 15 seconds. ▲ CALL / ▼ PUT on NIFTY: where the chosen strategy turns up or down (09:30–14:45). On an option: ▲ BUY, ▼ EXIT. B and S dots: your INDmoney buys and sells.</p>' +
      '<p>"Tested" is each strategy\'s record on NIFTY minutes since 2022 (quant/run_chart_strategies.py): how often NIFTY went its way in 30 minutes, and the rough result for one lot of an at-the-money option after the spread, charges and time decay. No strategy here has paid for itself on its own; treat the arrows as a read of the move, not a reason to buy.</p>' +
      '<p>Quantum desk (purple cone): each past day since 2022 is one possible rest-of-day, weighted by how much it looks like today so far (India VIX, gap, move, range, speed). The cone holds the middle 50% (solid) and 90% (dashed) of where NIFTY goes on those days. Every option plan (which strike, enter now or on a pullback, target, stop, how long) is played on every path at real bid and ask with charges; the box shows the best. "On fresh past days": the plan picked on half the days and scored on the other half, because the best of thousands of plans always looks better than it is. BUY only when both are above zero. Its chance of profit is read again by a simulated quantum circuit (amplitude estimation). Every plan is a whole trade: enter (now, or at a NIFTY level by a time), target and stop as option prices with the NIFTY level each is about at, and the exit time: 15:40 on an option that does not expire today (NSE trades those to 15:45), 15:15 on one that does. Tested 2023–2026 on real one-minute option prices (Hugging Face): its BUY days lost (38 trades, 24% won, about −₹178 a lot), and what it expected had almost nothing to do with what the options really paid, so its BUY calls are off until a version makes money on real prices. Its 80% close range held 78% of the time.</p>' +
      '<p>Breakeven: the NIFTY level where your option is worth what you paid plus charges, at expiry and at today\'s close (Black-Scholes on the option\'s own implied volatility). The range is the move the options price in. Nothing here places an order.</p>';
    root.append(top, body, ex);
  }
  function chips() {
    const box = $('px-chips'), sx = $('px-strikes'); if (!box) return;
    const S = (P.idx && P.idx.series) || [];
    const mine = S.filter((s) => s.src === 'yours'), chain = S.filter((s) => s.src === 'chain');
    const open = mine.filter((s) => s.status === 'OPEN'), shut = mine.filter((s) => s.status !== 'OPEN'), chipShut = shut.slice(0, 3), restShut = shut.slice(3);
    const nodes = [], id = (s) => s.file.replace('.json', '');
    const add = (file, label, open) => { const c = el('span', 'px-chip' + (P.sel === file ? ' on' : ''), label); if (open) c.append(el('i', '', 'OPEN')); c.onclick = () => { P.sel = file; save(); pick(); }; nodes.push(c); };
    add('cx_NIFTY', 'NIFTY 50');
    open.concat(chipShut).forEach((s) => add(id(s), s.label.replace(/ · .*/, ''), s.status === 'OPEN'));
    box.replaceChildren(...nodes);
    const opts = [el('option', '', chain.length || restShut.length ? 'More…' : 'Strikes from 09:15')]; opts[0].value = '';
    [['Strikes near the money', chain], ['Your earlier trades', restShut]].forEach(([g, L]) => { if (!L.length) return; const og = el('optgroup'); og.label = g;
      L.forEach((s) => { const o = el('option', '', s.label.replace(/ · .*/, '')); o.value = id(s); if (P.sel === o.value) o.selected = true; og.append(o); }); opts.push(og); });
    sx.replaceChildren(...opts);
  }
  function pick() { chips(); load().then(() => draw(true)); }
  async function load() {
    const want = new Set(['cx_NIFTY', P.sel]);
    await Promise.all([...want].map(async (f) => { const d = await jget(f); if (d) P.data[f] = d; }));
  }
  const ist = (t) => t + 19800;
  function charts(L) {
    if (P.charts) return P.charts;
    const base = { autoSize: true, layout: { background: { type: 'solid', color: '#0a1324' }, textColor: '#8b9cbc', fontFamily: 'JetBrains Mono, monospace', fontSize: 11 },
      grid: { vertLines: { color: '#111d35' }, horzLines: { color: '#111d35' } }, rightPriceScale: { borderColor: '#1d2f52' },
      timeScale: { borderColor: '#1d2f52', timeVisible: true, secondsVisible: false, rightOffset: 4 }, crosshair: { mode: 0 } };
    const c1 = L.createChart($('px-c1'), base), nl = { ...base.layout, attributionLogo: false }, c2 = L.createChart($('px-c2'), { ...base, layout: nl, timeScale: { ...base.timeScale, visible: false } }), c3 = L.createChart($('px-c3'), { ...base, layout: nl });
    let busy = false;
    const sync = (src, dst) => src.timeScale().subscribeVisibleTimeRangeChange((r) => { if (busy || !r) return; busy = true; dst.forEach((d) => { try { d.timeScale().setVisibleRange(r); } catch (e) { } }); busy = false; });
    sync(c1, [c2, c3]); sync(c3, [c1, c2]);
    P.charts = { c1, c2, c3, s: [] };
    return P.charts;
  }
  function clear() { const C = P.charts; if (!C) return; C.s.forEach(([c, s]) => { try { c.removeSeries(s); } catch (e) { } }); C.s = []; }
  const add = (c, kind, opt) => { const s = c[kind](opt); P.charts.s.push([c, s]); return s; };
  function contractOf(meta) {
    if (!meta || meta.src === 'nifty') return null;
    const sid = String(meta.key || '').split('|')[1], au = P.audit || {};
    const ct = (au.contracts || []).find((c) => String(c.sid) === sid);
    const trades = [];
    (au.days || []).forEach((d) => (d.orders || []).forEach((o) => { if (String(o.sid) === sid && o.time) trades.push({ day: d.day, ...o }); }));
    return { ct, trades };
  }
  function optionFacts(meta, last) {
    const ch = P.chain || {}, same = !meta.expiry || !ch.expiry || meta.expiry === ch.expiry, row = same ? (ch.rows || []).find((r) => +r.k === +meta.strike) : null, side = (row || {})[meta.kind === 'CE' ? 'ce' : 'pe'] || {};
    const atm = (ch.rows || []).find((r) => +r.k === +ch.atm) || {}, iv = +(side.iv || ((atm.ce || {}).iv) || 0) / 100;
    const k = contractOf(meta), ct = (k && k.ct) || null, held = ct && ct.status === 'OPEN' && ct.open_qty;
    const paid = held ? +ct.avg_buy : +(side.ask || side.ltp || last || 0);
    const T = CHX.clock(Date.now()), exp = meta.expiry || ch.expiry, toExp = CHX.minsToExpiry(T, exp);
    return { kind: meta.kind, K: +meta.strike, paid, iv, held: !!held, qty: held ? +ct.open_qty : 65, lot: 65, minsToExpiry: toExp, minsLeftToday: Math.min(T.left, toExp), exp, spot: +(ch.spot || 0) };
  }
  function sigOf(bars) {
    if (P.strat !== 'heavy') return CHX.strategy(P.strat, bars);
    const ob = P.ob || {}, sideAt = {}; (ob.log || []).forEach((r) => { sideAt[ob.day + ' ' + r.t] = r.side || 0; });
    let prev = 0;
    const sig = bars.map((b) => { const k = new Date(ist(b.t) * 1000).toISOString().slice(0, 16).replace('T', ' '), s = sideAt[k] == null ? prev : sideAt[k], o = s && s !== prev ? s : 0; prev = s; return o; });
    return { sig, lines: [], pane: { kind: 'rsi', rsi: CHX.rsi(bars.map((b) => b.c)) } };
  }
  const narrow = () => ($('px-c1') || {}).clientWidth < 700;
  function marks(bars, sig, opt) {
    const mk = []; let last = null;
    bars.forEach((b, i) => {
      const s = sig[i]; if (!s) return; const mEnd = b.m + P.bar - 1; if (mEnd < 15 || mEnd > 330) return;
      last = { s, t: b.t };
      const buy = opt ? (opt === 'CE' ? s > 0 : s < 0) : s > 0;
      mk.push({ time: ist(b.t), position: s > 0 ? 'belowBar' : 'aboveBar', color: s > 0 ? '#2de3a5' : '#ff5f75', shape: s > 0 ? 'arrowUp' : 'arrowDown',
        text: narrow() ? '' : opt ? (opt === 'MY' ? (s > 0 ? 'BUY' : 'EXIT') : (buy ? 'BUY' : 'EXIT')) : (s > 0 ? 'CALL' : 'PUT') });
    });
    return { mk, last };
  }
  function lines(chart, bars, R) {
    R.lines.forEach(([n, arr, col]) => { const s = add(chart, 'addLineSeries', { color: col, lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
      s.setData(bars.map((b, i) => (arr[i] == null ? { time: ist(b.t) } : { time: ist(b.t), value: arr[i] }))); });
  }
  function draw(fit) {
    const L = window.LightweightCharts; if (!L || $('t-pro').hidden) return;
    const C = charts(L); clear();
    const S = (P.idx && P.idx.series) || [], meta = S.find((s) => s.file === P.sel + '.json') || { src: 'nifty', label: 'NIFTY 50', key: 'NSE_INDEX|Nifty 50' };
    const isOpt = meta.src !== 'nifty', data = P.data[P.sel], nd = P.data.cx_NIFTY;
    const lg = $('px-lg'), side = $('px-side');
    $('px-c3').style.display = isOpt ? '' : 'none';
    if (!data || !(data.c || []).length) {
      lg.innerHTML = ''; side.replaceChildren(el('div', 'px-empty', P.idx ? 'No candles for this one yet. They start at 09:15.' : 'Candles arrive with the engine\'s next run (the last session first, then live from 09:15).'));
      return;
    }
    const bars = CHX.resample(CHX.candles(data), P.bar), nb = nd ? CHX.resample(CHX.candles(nd), P.bar) : (isOpt ? [] : bars);
    const RN = nb.length ? sigOf(nb) : null, R = isOpt ? sigOf(bars) : RN;
    const cs = add(C.c1, 'addCandlestickSeries', { upColor: '#2de3a5', downColor: '#ff5f75', borderVisible: false, wickUpColor: '#2de3a5', wickDownColor: '#ff5f75', priceLineColor: '#4f8cff' });
    cs.setData(bars.map((b) => ({ time: ist(b.t), open: b.o, high: b.h, low: b.l, close: b.c })));
    if (isOpt) {
      const vs = add(C.c1, 'addHistogramSeries', { priceFormat: { type: 'volume' }, priceScaleId: 'v', lastValueVisible: false, priceLineVisible: false });
      C.c1.priceScale('v').applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } }); vs.setData(bars.map((b) => ({ time: ist(b.t), value: b.v, color: b.c >= b.o ? 'rgba(45,227,165,.28)' : 'rgba(255,95,117,.28)' })));
    }
    lines(C.c1, bars, R);
    const M = marks(bars, R.sig, isOpt ? 'MY' : null), MN = isOpt && RN ? marks(nb, RN.sig, meta.kind) : M;
    const k = contractOf(meta);
    if (k) k.trades.forEach((o) => { const t = Math.floor(Date.parse(`${o.day}T${o.time.length === 5 ? o.time + ':00' : o.time}+05:30`) / 1000);
      if (isNaN(t) || !bars.length || t < bars[0].t || t >= bars[bars.length - 1].t + 60 * P.bar) return;
      const bt = bars.reduce((a, b) => (b.t <= t ? b : a), bars[0]).t;
      M.mk.push({ time: ist(bt), position: o.side === 'BUY' ? 'belowBar' : 'aboveBar', color: o.side === 'BUY' ? '#4f8cff' : '#ffd27a', shape: 'circle', text: `${o.side === 'BUY' ? 'B' : 'S'} ${(+o.price).toFixed(1)}` }); });
    M.mk.sort((a, b) => a.time - b.time); cs.setMarkers(M.mk);
    const F = isOpt ? optionFacts(meta, bars[bars.length - 1].c) : null;
    if (F && F.held) cs.createPriceLine({ price: F.paid, color: '#4f8cff', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: 'your price' });
    /* RSI or MACD under the candles */
    if (R.pane.kind === 'macd') {
      const a = add(C.c2, 'addLineSeries', { color: '#29d3ee', lineWidth: 1, priceLineVisible: false, lastValueVisible: false }), b = add(C.c2, 'addLineSeries', { color: '#ffb64a', lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
      const hst = add(C.c2, 'addHistogramSeries', { priceLineVisible: false, lastValueVisible: false });
      a.setData(bars.map((x, i) => ({ time: ist(x.t), value: R.pane.m[i] }))); b.setData(bars.map((x, i) => ({ time: ist(x.t), value: R.pane.s[i] })));
      hst.setData(bars.map((x, i) => { const v = R.pane.m[i] - R.pane.s[i]; return { time: ist(x.t), value: v, color: v >= 0 ? 'rgba(45,227,165,.45)' : 'rgba(255,95,117,.45)' }; }));
    } else {
      const r = add(C.c2, 'addLineSeries', { color: '#c792ff', lineWidth: 1.2, priceLineVisible: false, lastValueVisible: true });
      r.setData(bars.map((x, i) => ({ time: ist(x.t), value: R.pane.rsi[i] })));
      (R.pane.lines || [30, 70]).forEach((v) => r.createPriceLine({ price: v, color: '#3a4d72', lineWidth: 1, lineStyle: 1, axisLabelVisible: false }));
    }
    /* NIFTY levels: the range the options price in and where your options start making money */
    let tgt = cs;
    if (isOpt && nb.length) {
      tgt = add(C.c3, 'addLineSeries', { color: '#9cc2ff', lineWidth: 1.4, priceLineVisible: false });
      const have = new Set(nb.map((b) => b.t)), pts = nb.map((b) => ({ time: ist(b.t), value: b.c }));
      bars.forEach((b) => { if (!have.has(b.t)) pts.push({ time: ist(b.t) }); });   /* the option's earlier sessions as blank space, so the three panes share one time axis */
      pts.sort((a, b) => a.time - b.time); tgt.setData(pts); tgt.setMarkers(MN.mk);
    }
    const Q = P.q;
    if (Q && Q.ok && Q.day === CHX.clock(Date.now()).today && (Q.cone || []).length && (isOpt ? nb.length : true)) {   /* the quantum desk's cone: where NIFTY ends up on the past days most like today */
      const t0 = Date.parse(Q.day + 'T09:15:00+05:30') / 1000, on = isOpt ? C.c3 : C.c1;
      [[1, 'rgba(199,146,255,.35)', 1, 2], [5, 'rgba(199,146,255,.35)', 1, 2], [2, 'rgba(199,146,255,.65)', 1, 0], [4, 'rgba(199,146,255,.65)', 1, 0], [3, '#c792ff', 1.5, 2]].forEach(([i, col, w, ls]) => {
        add(on, 'addLineSeries', { color: col, lineWidth: w, lineStyle: ls, priceLineVisible: false, lastValueVisible: i === 3, crosshairMarkerVisible: false, title: i === 3 ? 'Q mid' : '' })
          .setData(Q.cone.map((r) => ({ time: ist(t0 + r[0] * 60), value: r[i] }))); });
    }
    const ep = (P.chain || {}).epm || {}, rg = (ep.ranges || {}).session;
    if (rg && (isOpt ? nb.length : true)) rg.forEach((v, i) => tgt.createPriceLine({ price: v, color: '#5b6b8a', lineWidth: 1, lineStyle: 1, axisLabelVisible: true, title: i ? 'range high' : 'range low' }));
    const BE = [];
    const held = isOpt ? (F && F.K && F.paid ? [[meta, F]] : []) : S.filter((s) => s.src === 'yours' && s.status === 'OPEN').map((s) => [s, optionFacts(s, null)]).filter(([, f]) => f.held && f.paid);
    held.forEach(([m, f]) => { const be = CHX.breakeven(f); BE.push([m, f, be]); if (isOpt && !nb.length) return;
      const nm = isOpt ? '' : m.label.replace(/ · .*/, '').replace('NIFTY ', '') + ' ';
      tgt.createPriceLine({ price: be.atExpiry, color: '#ffd27a', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: nm + 'breakeven at expiry' });
      if (be.today) tgt.createPriceLine({ price: be.today, color: '#ff9f43', lineWidth: 1, lineStyle: 0, axisLabelVisible: true, title: nm + 'breakeven ' + (f.minsLeftToday ? 'today' : 'now') }); });
    if (fit) { C.c1.timeScale().fitContent(); try { const r = C.c1.timeScale().getVisibleRange(); if (r) { C.c2.timeScale().setVisibleRange(r); C.c3.timeScale().setVisibleRange(r); } } catch (e) { } }
    const last = bars[bars.length - 1], prev = bars.length > 1 ? bars[bars.length - 2] : last, d = last.c - prev.c;
    lg.innerHTML = `<b>${meta.label.replace(/ · .*/, '')}</b><span>${P.bar}m</span><span>${last.c.toFixed(2)}</span><span style="color:${d >= 0 ? '#2de3a5' : '#ff5f75'}">${(d >= 0 ? '+' : '') + d.toFixed(2)}</span>` +
      R.lines.map(([n, , c]) => `<span style="color:${c}">${n}</span>`).join('');
    side.replaceChildren(...sidePanel(meta, isOpt, MN.last || M.last, isOpt ? M.last : null, nb.length ? nb : bars, last, BE));
  }
  const hhmm = (t) => new Date((t + 19800) * 1000).toISOString().slice(11, 16);
  const sameDay = (t) => new Date((t + 19800) * 1000).toISOString().slice(0, 10) === CHX.clock(Date.now()).today;
  function qBox(meta, isOpt) {
    const Q = P.q; if (!Q || Q.day !== CHX.clock(Date.now()).today) return null;
    const b = el('div', 'px-box'); b.append(el('small', '', `Quantum desk · ${Q.at || ''}`));
    if (!Q.ok) { b.append(el('div', 'px-t', Q.why || 'waiting')); return b; }
    const mine = isOpt ? (Q.plans || []).find((p) => p.legs.length === 1 && +p.legs[0].strike === +meta.strike && p.legs[0].kind === meta.kind) : null;
    const held = isOpt ? (Q.held || []).find((h) => h.name === `${Math.round(meta.strike)} ${meta.kind}`) : null, top = (Q.plans || [])[0] || {};
    const p = held || mine || top, buy = held ? held.ev > 0 : mine ? mine.ev > 0 && mine.ev_check > 0 && !Q.locked : Q.verdict === 'BUY';
    b.append(el('div', 'px-big ' + (buy ? 'up' : 'flat'), held ? (buy ? '◆ HOLD' : '▼ SELL') : buy ? '▲ BUY' : '◆ WAIT'));
    b.append(el('div', 'px-t', held || mine ? p.words : Q.best));
    if (Q.locked && !held) { const l = el('div', 'px-t'); l.style.color = '#ffb3bf'; l.textContent = `BUY calls off: ${Q.locked}.`; b.append(l); }
    const k = el('div', 'px-k'), c = Q.circuit;
    [['Average result', rs(p.ev)], held ? null : ['On fresh past days', rs(mine ? p.ev_check : Q.check)], ['Chance of profit', Math.round(p.p_profit * 100) + '%'], ['Worst 1 in 20', rs(p.worst5)],
      ['Close, 8 in 10 days', `${f0(Q.close[0])} – ${f0(Q.close[2])}`], ['Past days used', String(Q.days_used)]].filter(Boolean).forEach(([a, v]) => k.append(el('span', '', a), el('b', '', v)));
    if (c && !held && !mine) k.append(el('span', '', 'Quantum circuit'), el('b', '', `${Math.round(c.p * 100)}% (count ${Math.round(c.exact * 100)}%)`));
    b.append(k);
    if (!held && p.ticket) b.append(qTicket(p));
    const pl = (Q.plans || []).filter((x) => x.ticket);
    if (pl.length) {
      const d = el('details', 'px-pl'), t = el('div', 'px-tb');
      d.append(el('summary', '', `All ${pl.length} plans · exit by ${Q.exit_by || '15:40'}`));
      t.innerHTML = pl.map((x) => {
        const T = x.ticket, e = T.entry, ok = x.ev > 0 && x.ev_check > 0, px = (v) => '₹' + v.toFixed(1);
        return `<div class="${ok ? 'ok' : ''}"><b>${x.name}</b> · win ${Math.round(x.p_profit * 100)}% · avg ${rs(x.ev)} · fresh ${rs(x.ev_check)}<br>` +
          `${e.how === 'dip' ? `NIFTY ${f0(e.nifty)} by ${e.within}` : 'now'} → ${px(e.pay)} · T ${T.target.px ? px(T.target.px) : '—'} · S ${T.stop.px ? px(T.stop.px) : '—'} · out ${T.exit_by}</div>`;
      }).join('');
      d.append(t); b.append(d);
    }
    const R = (P.qrec || {}).buy_signal;
    if (R && R.n) { const r = el('div', 'px-t'); r.style.marginTop = '6px'; r.innerHTML = `Tested ${P.qrec.period[0].slice(0, 4)}–${P.qrec.period[1].slice(0, 4)} on ${P.qrec.prices === 'real' ? 'real option prices' : 'model prices'}, its BUY days: <b>${R.n}</b> trades · win <b>${R.win_pct}%</b> · avg <b>${rs(R.avg_rs)}</b><span class="px-tag ${R.avg_rs > 0 ? 'ok' : 'no'}">${R.avg_rs > 0 ? 'WORKS' : 'NO EDGE'}</span>`; b.append(r); }
    const pp = Q.paper;
    if (pp) { const t = pp.ticket, rc = pp.record || {}, r = el('div', 'px-t');
      r.innerHTML = `Paper: ${t ? `<b>${t.name}</b> ${t.status.toLowerCase()}${t.pnl_rs != null ? ' ' + rs(t.pnl_rs) : t.pnl_now != null ? ' · ' + rs(t.pnl_now) + ' now' : ''}` : 'no trade today'} · record ${rc.trades || 0} trades, ${rs(rc.total_rs || 0)}`; b.append(r); }
    return b;
  }
  function qTicket(p) {   /* one plan's whole trade, in prices: how to get in, where to take profit, where to cut, when to be out */
    const T = p.ticket, e = T.entry, k = el('div', 'px-k px-tk'), nf = (o) => o && o.nifty ? ` (NIFTY ≈ ${f0(o.nifty)})` : '';
    [['Enter', e.how === 'dip' ? `NIFTY ${f0(e.nifty)} by ${e.within} → ₹${e.pay.toFixed(2)}` : `now → ₹${e.pay.toFixed(2)}`],
      ['Target', T.target.px ? `₹${T.target.px.toFixed(2)}${nf(T.target)}` : 'none: ride to exit'],
      ['Stop', T.stop.px ? `₹${T.stop.px.toFixed(2)}${nf(T.stop)}` : 'none: exit by time'],
      ['Exit by', T.exit_by + (T.hold_min ? ` (≤ ${T.hold_min} min)` : '')], ['One lot', T.lot_cost ? '₹' + T.lot_cost.toLocaleString('en-IN') : '—']]
      .forEach(([a, v]) => k.append(el('span', '', a), el('b', '', v)));
    return k;
  }
  function sidePanel(meta, isOpt, nSig, oSig, nbars, last, BE) {
    const out = [], qb = qBox(meta, isOpt);
    if (qb) out.push(qb);
    const b1 = el('div', 'px-box'); b1.append(el('small', '', isOpt ? 'NIFTY · the strategy says' : 'The strategy says'));
    const fresh = nSig && nbars.length && nSig.t >= nbars[Math.max(0, nbars.length - Math.ceil(30 / P.bar))].t && sameDay(nSig.t), s = fresh ? nSig.s : 0;
    let big = s > 0 ? '▲ CALLS' : s < 0 ? '▼ PUTS' : '◆ WAIT';
    if (isOpt && s) big = (meta.kind === 'CE' ? s > 0 : s < 0) ? '▲ GOOD FOR THIS' : '▼ AGAINST THIS';
    b1.append(el('div', 'px-big ' + (s > 0 ? 'up' : s < 0 ? 'down' : 'flat'), big));
    if (nSig) b1.append(el('div', 'px-t', `last ${nSig.s > 0 ? 'up' : 'down'} turn ${hhmm(nSig.t)}${sameDay(nSig.t) ? '' : ' (last session)'}`));
    if (oSig) b1.append(el('div', 'px-t', `this option's own chart: ${oSig.s > 0 ? '▲ BUY' : '▼ EXIT'} ${hhmm(oSig.t)}${sameDay(oSig.t) ? '' : ' (last session)'}`));
    const RC = (P.rec || {}).record || {}, rec = RC[P.strat === 'heavy' ? `heavy@${P.bar}m+heavy` : `${P.strat}@${P.bar}m`];
    if (rec) {
      const r = el('div', 'px-t'); r.style.marginTop = '6px';
      r.innerHTML = `Tested ${(rec.period || ['2022'])[0].slice(0, 4)}–${(rec.period || ['', '2026'])[1].slice(0, 4)}: right <b>${rec.p30_right_pct}%</b> in 30 min · <b>${rec.p30_avg_pts >= 0 ? '+' : ''}${rec.p30_avg_pts}</b> pts · 1 lot <b>${rs(rec.p30_rough_rs)}</b><span class="px-tag ${rec.works ? 'ok' : 'no'}">${rec.works ? 'WORKS' : 'NO EDGE'}</span>`;
      b1.append(r);
      const hv = P.strat !== 'heavy' && RC[`${P.strat}@${P.bar}m+heavy`];
      if (hv) { const r2 = el('div', 'px-t'); r2.innerHTML = `when the heaviest stocks agree: <b>${hv.p30_right_pct}%</b> · 1 lot ${rs(hv.p30_rough_rs)}`; b1.append(r2); }
    } else if (P.strat === 'vwap') b1.append(el('div', 'px-t', 'For options (NIFTY has no volume). Not tested.'));
    out.push(b1);
    const fl = (P.ob || {}).floor;
    if (fl) {
      const b2 = el('div', 'px-box'); b2.append(el('small', '', `The floor · ${fl.level.level.toLowerCase()} · ${fl.at || ''}`));
      const ag = Object.fromEntries((fl.agents || []).map((a) => [a.id, a])), k = el('div', 'px-k');
      [['Order books', ag.book], ['Stocks', ag.stocks], ['Volume', ag.volume], ['News', ag.news], ['Your rule', ag.strategist]].forEach(([n, a]) => { if (!a) return; k.append(el('span', '', n)); const v = el('b', '', a.verdict); v.style.color = a.tone > 0 ? '#2de3a5' : a.tone < 0 ? '#ff5f75' : ''; k.append(v); });
      b2.append(k);
      ((fl.strategist || {}).exit_watch || []).slice(0, 2).forEach((x) => { const w = el('div', 'px-t', '⚠ ' + x.text); w.style.cssText = 'margin-top:5px;color:#ffd27a'; b2.append(w); });
      out.push(b2);
    }
    BE.forEach(([m, F, be]) => {
      const b3 = el('div', 'px-box'), nm = m.label.replace(/ · .*/, '');
      b3.append(el('small', '', F.held ? `Your ${nm} · ${F.qty} qty` : `${nm} · 1 lot at the ask`));
      const dir = F.kind === 'CE' ? 'above' : 'below', k = el('div', 'px-k'), when = F.minsLeftToday ? 'today' : 'now';
      [['Paid', '₹' + F.paid.toFixed(2)], ['Now', isOpt ? '₹' + last.c.toFixed(2) : '—'], [`Profit ${when} if NIFTY ${dir}`, be.today ? f0(be.today) : '—'], [`Profit at expiry if ${dir}`, f0(be.atExpiry)],
        ['Range priced today', ((P.chain || {}).epm || {}).ranges ? P.chain.epm.ranges.session.map(f0).join(' – ') : '—']].forEach(([a, b]) => { if (!isOpt && a === 'Now') return; k.append(el('span', '', a), el('b', '', b)); });
      b3.append(k);
      const nc = P.data.cx_NIFTY && P.data.cx_NIFTY.c.length ? P.data.cx_NIFTY.c[P.data.cx_NIFTY.c.length - 1][4] : 0, spot = nc || F.spot;
      if (spot) {
        const t = el('table', 'px-pl'), q = F.held ? F.qty / F.lot : 1, r0 = Math.round(spot / 50) * 50, bx = be.today || be.atExpiry;
        let lo = Math.floor((Math.min(spot, bx) - 100) / 50) * 50, hi = Math.ceil((Math.max(spot, bx) + 100) / 50) * 50, step = 50;
        while ((hi - lo) / step > 8) step += 50;
        t.innerHTML = `<tr><th>NIFTY</th><th>${F.minsLeftToday ? 'at 15:30' : 'now'}</th><th>at expiry</th></tr>`;
        for (let S = lo; S <= hi; S += step) {
          const dd = Math.abs(S - r0) < step / 2 ? 0 : 1, a = CHX.pnlAt(F, S, F.minsLeftToday) * q, b = CHX.pnlAt(F, S, F.minsToExpiry) * q, tr = el('tr', dd === 0 ? 'now' : '');
          [[f0(S), ''], [rs(a), a >= 0 ? 'u' : 'd'], [rs(b), b >= 0 ? 'u' : 'd']].forEach(([v, c]) => tr.append(el('td', c, v))); t.append(tr);
        }
        b3.append(t);
      }
      out.push(b3);
    });
    return out;
  }
  async function refresh(first) {
    if ($('t-pro').hidden) return;
    const [idx, ch, ob, q] = await Promise.all([jget('cx_index'), jget('fno_chain'), jget('order_books'), jget('quantum')]);
    if (idx) P.idx = idx; if (ch) P.chain = ch; if (ob) P.ob = ob; if (q) P.q = q;
    if (first || !P.audit || Date.now() - (P.auditAt || 0) > 120000) { const a = await jget('audit_trail'); if (a) { P.audit = a; P.auditAt = Date.now(); } }
    const base = typeof RAWB !== 'undefined' ? RAWB.replace('/docs/data/', '/docs/models/') : 'models/';
    if (!P.rec) P.rec = await jraw(base + 'strategy_record.json') || await jraw('models/strategy_record.json');
    if (!P.qrec) P.qrec = await jraw(base + 'quantum_real_record.json') || await jraw('models/quantum_real_record.json') || await jraw(base + 'quantum_record.json');
    if (P.idx && !(P.idx.series || []).some((s) => s.file === P.sel + '.json')) P.sel = 'cx_NIFTY';
    chips(); await load();
    const k = [P.sel, P.bar, P.strat, (P.data[P.sel] || {}).at, (P.ob || {}).at, (P.q || {}).at].join('|');
    if (k !== P.key || first) { P.key = k; draw(first); }
  }
  async function open() {
    skeleton();
    try { await loadLib(); } catch (e) { $('px-side').replaceChildren(el('div', 'px-empty', 'The chart library could not load. Check the connection and reopen the tab.')); return; }
    await refresh(true);
  }
  window.CHXopen = open;
  setInterval(() => refresh(false), 20000);
  if (location.hash === '#pro' && !$('t-pro').hidden) open();
})();

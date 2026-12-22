/* Desk TV · Your NIFTY positions: the payoff in detail, and the 50-point strategy finder.
   Everything is computed here in the browser from two files the engine already publishes every few seconds:
     broker.json     your INDmoney F&O positions (read-only)        fno_chain.json   the live NIFTY option chain (bid, ask, IV)
   Pricing: Black-Scholes on each option's own implied volatility, off the NIFTY future, in trading time (the same as backend/epm.py).
   Odds: NIFTY at expiry drawn from a log-normal at 0.71 of the implied volatility (NIFTY has delivered about 0.71 of the priced move:
   quant/results/ivrank.json), plus the measured frequencies of 25-300 point moves in docs/models/move_odds.json (quant/run_move_odds.py).
   A suggestion screen only: nothing here places an order. */
const PFM = (() => {
  const DAY_MIN = 375, YEAR_DAYS = 252, LOT = 65, REAL = 0.71;
  const erf = (x) => {                                     /* Abramowitz-Stegun 7.1.26, error under 1.5e-7 */
    const s = x < 0 ? -1 : 1, a = Math.abs(x), t = 1 / (1 + 0.3275911 * a);
    return s * (1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-a * a));
  };
  const ncdf = (x) => 0.5 * (1 + erf(x / Math.SQRT2));
  const years = (m) => Math.max(m, 1) / DAY_MIN / YEAR_DAYS;
  const intrinsic = (S, K, kind) => Math.max(0, kind === 'CE' ? S - K : K - S);
  function bs(S, K, T, sig, kind) {
    if (T <= 0 || sig <= 0) return intrinsic(S, K, kind);
    const v = sig * Math.sqrt(T), d1 = (Math.log(S / K) + v * v / 2) / v, d2 = d1 - v;
    return kind === 'CE' ? S * ncdf(d1) - K * ncdf(d2) : K * ncdf(-d2) - S * ncdf(-d1);
  }
  /* one order's charges: Rs 20, exchange 0.03503%, SEBI, STT 0.15% on a sale, stamp 0.003% on a buy, GST 18% (backend/audit_trail.py) */
  function charges(side, value) {
    const brok = 20, txn = 0.0003503 * value, sebi = 0.000001 * value;
    return brok + txn + sebi + (side === 'SELL' ? 0.0015 * value : 0.00003 * value) + 0.18 * (brok + txn + sebi);
  }
  /* a leg's value at NIFTY X, `ahead` trading minutes from now; basis = future minus spot; adj = market minus model now, fading to expiry */
  function val(l, X, ahead, basis) {
    const T = l.T - ahead;
    if (T <= 0) return intrinsic(X, l.strike, l.kind);
    return Math.max(0, bs(X + basis, l.strike, years(T), l.iv, l.kind) + (l.adj || 0) * T / l.T);
  }
  const pnl = (legs, X, ahead, basis) => legs.reduce((a, l) => a + l.qty * (val(l, X, ahead, basis) - l.avg), 0);
  /* where a P&L curve crosses zero, between lo and hi, step 1 point, interpolated */
  function roots(f, lo, hi, step = 1) {
    const out = []; let px = lo, pv = f(lo);
    for (let x = lo + step; x <= hi; x += step) {
      const v = f(x);
      if ((pv < 0 && v >= 0) || (pv >= 0 && v < 0)) out.push(px + (x - px) * (0 - pv) / (v - pv));
      px = x; pv = v;
    }
    return out;
  }
  /* the normal grid for NIFTY at a horizon: [level, weight] */
  function dist(S, sig, mins, n = 241) {
    const T = years(mins), v = sig * Math.sqrt(T), out = []; let tot = 0;
    for (let i = 0; i < n; i++) { const z = -6 + 12 * i / (n - 1), w = Math.exp(-z * z / 2); out.push([S * Math.exp(v * z - v * v / 2), w]); tot += w; }
    return out.map(([x, w]) => [x, w / tot]);
  }
  const probAbove = (S, L, sig, mins) => { const v = sig * Math.sqrt(years(mins)); return v > 0 ? ncdf((Math.log(S / L) - v * v / 2) / v) : (S > L ? 1 : 0); };

  /* the whole analysis of a set of legs. ctx: {spot, basis, left (minutes left today), atmIv (fraction), real} */
  function analyse(legs, ctx) {
    const { spot, basis, left } = ctx, sig = (ctx.real || REAL) * ctx.atmIv;
    const Tend = Math.min(...legs.map((l) => l.T));                       // the nearest expiry among the legs
    const now = (X) => pnl(legs, X, 0, basis), close = (X) => pnl(legs, X, Math.min(left, Tend), basis), exp = (X) => pnl(legs, X, Tend, basis);
    const lo = Math.max(1, spot - 4000), hi = spot + 4000;
    const be = roots(exp, lo, hi), beNow = roots(now, lo, hi), beClose = left > 0 ? roots(close, lo, hi) : [];
    const slopeUp = exp(hi + 100) - exp(hi);
    let mx = exp(1), mn = exp(1);                                          // below spot the payoff is bounded: NIFTY cannot go under 0
    for (let x = Math.max(1, spot - 8000); x <= hi; x += 5) { const v = exp(x); if (v > mx) mx = v; if (v < mn) mn = v; }
    const maxProfit = slopeUp > 0.5 ? Infinity : mx, maxLoss = slopeUp < -0.5 ? -Infinity : mn;
    /* odds at expiry and at today's close (log-normal at the delivered volatility) and the market's own (at implied) */
    const C0 = spot + basis, D = dist(C0, sig, Tend), Dm = dist(C0, ctx.atmIv, Tend);        // centred on the future: the market's fair centre
    const pProfit = D.reduce((a, [x, w]) => a + (exp(x) > 0 ? w : 0), 0), pMarket = Dm.reduce((a, [x, w]) => a + (exp(x) > 0 ? w : 0), 0);
    const ev = D.reduce((a, [x, w]) => a + w * exp(x), 0);
    const Dc = left > 0 ? dist(C0, sig, Math.min(left, Tend)) : null, pClose = Dc ? Dc.reduce((a, [x, w]) => a + (close(x) > 0 ? w : 0), 0) : null;
    /* greeks of the whole position, in rupees */
    const g = (f) => legs.reduce((a, l) => a + l.qty * f(l), 0);
    const delta = g((l) => (val(l, spot + 1, 0, basis) - val(l, spot - 1, 0, basis)) / 2);
    const delta50 = g((l) => (val(l, spot + 51, 0, basis) - val(l, spot + 49, 0, basis)) / 2);
    const theta = g((l) => val(l, spot, Math.min(DAY_MIN, l.T), basis) - val(l, spot, 0, basis));
    const vega = g((l) => { const u = { ...l, iv: l.iv + 0.01 }; return val(u, spot, 0, basis) - val(l, spot, 0, basis); });
    /* if NIFTY stays where it is: today's close, each session's close, expiry */
    const stay = []; for (let m = left, i = 0; m <= Tend + 0.1 && i < 6; m += DAY_MIN, i++) stay.push({ ahead: Math.min(m, Tend), pnl: pnl(legs, spot, Math.min(m, Tend), basis) });
    if (!stay.length || stay[stay.length - 1].ahead < Tend) stay.push({ ahead: Tend, pnl: exp(spot) });
    return { now, close, exp, Tend, be, beNow, beClose, maxProfit, maxLoss, pProfit, pMarket, pClose, ev, delta, delta50, theta, vega, stay, sig,
             unreal: now(spot) };
  }
  /* the NIFTY level at which one leg's price reaches `px` now (for the exit plan's stop and target) */
  function levelFor(l, px, ctx) {
    let a = ctx.spot - 3000, b = ctx.spot + 3000;
    const f = (x) => val(l, x, 0, ctx.basis) - px, up = l.kind === 'CE';
    if ((f(a) - 0) * (f(b) - 0) > 0) return null;
    for (let i = 0; i < 60; i++) { const m = (a + b) / 2; if ((f(m) > 0) === up) b = m; else a = m; }
    return (a + b) / 2;
  }
  /* measured odds of a move of `pts` your way: interpolated in docs/models/move_odds.json (2025-26 rows) */
  function moveOdds(M, hm, sessions, pts, what = 'finish_pct') {
    if (!M || !M.recent) return null;
    if (pts <= 0) return null;
    const ents = [...new Set(M.recent.map((r) => r.entry))], tm = (s) => +s.slice(0, 2) * 60 + +s.slice(3, 5);
    const en = ents.reduce((b, e) => Math.abs(tm(e) - tm(hm)) < Math.abs(tm(b) - tm(hm)) ? e : b, ents[0]);
    const rows = M.recent.filter((r) => r.entry === en && r.sessions_after === Math.max(0, Math.min(4, sessions))).sort((a, b) => a.pts - b.pts);
    if (!rows.length) return null;
    const pts0 = [{ pts: 0, finish_pct: 50, touch_pct: 100 }, ...rows];
    for (let i = 1; i < pts0.length; i++) if (pts <= pts0[i].pts) { const a = pts0[i - 1], b = pts0[i], t = (pts - a.pts) / (b.pts - a.pts); return a[what] + t * (b[what] - a[what]); }
    return null;                                                          // beyond the table: see moveCap for an upper bound
  }
  /* the largest measured distance and its odds: an upper bound for anything further */
  function moveCap(M, hm, sessions, what = 'finish_pct') {
    if (!M || !M.recent) return null;
    const far = Math.max(...M.recent.map((r) => r.pts)), v = moveOdds(M, hm, sessions, far, what);
    return v == null ? null : { pts: far, pct: v };
  }
  /* The 50-point finder: structures whose breakeven is within `within` points of spot, priced at the real bid and ask.
     Debit spreads (breakeven at expiry) and single options bought to sell by today's close (breakeven at 15:30 today). */
  function finder(chain, ctx, opts) {
    const within = opts.within || 50, rows = {}, out = { UP: [], DOWN: [] };
    (chain.rows || []).forEach((r) => { rows[+r.k] = r; });
    const atm = +chain.atm, lot = +(chain.lot || LOT), T = ctx.T, left = ctx.left, sig = (ctx.real || REAL) * ctx.atmIv;
    const q = (k, kind, side) => { const o = (rows[k] || {})[kind.toLowerCase()] || {}; const p = side === 'B' ? (o.ask || o.ltp) : (o.bid || o.ltp); return p ? +p : null; };
    const ivOf = (k, kind) => { const o = (rows[k] || {})[kind.toLowerCase()] || {}; return ((o.epm || {}).iv || o.iv || ctx.atmIv * 100) / 100; };
    const D = dist(ctx.spot + ctx.basis, sig, T);
    ['UP', 'DOWN'].forEach((dir) => {
      const kind = dir === 'UP' ? 'CE' : 'PE', s = dir === 'UP' ? 1 : -1;
      for (const off of [-200, -150, -100, -50, 0, 50]) {
        const K1 = atm + s * off;
        for (const w of [50, 100, 150, 200]) {
          const K2 = K1 + s * w, b = q(K1, kind, 'B'), sl = q(K2, kind, 'S');
          if (!b || !sl) continue;
          const debit = b - sl;
          if (debit <= 0.5 || debit >= w - 0.5) continue;
          const chg = charges('BUY', b * lot) + charges('SELL', sl * lot) + charges('SELL', w * lot) + charges('BUY', 0.05 * lot);   // in, and out at the best case
          const be = K1 + s * (debit + chg / lot), need = s * (be - ctx.spot);
          if (need > within) continue;
          const legs = [{ kind, strike: K1, qty: lot, avg: b, iv: ivOf(K1, kind), T, adj: 0 }, { kind, strike: K2, qty: -lot, avg: sl, iv: ivOf(K2, kind), T, adj: 0 }];
          const pay = (x) => lot * (Math.min(w, Math.max(0, s * (x - K1))) - debit) - chg;
          const p = D.reduce((a, [x, wt]) => a + (pay(x) > 0 ? wt : 0), 0), ev = D.reduce((a, [x, wt]) => a + wt * pay(x), 0);
          const money = b * lot + charges('BUY', b * lot) - sl * lot + charges('SELL', sl * lot);
          out[dir].push({ type: 'spread', dir, kind, buy: K1, sell: K2, width: w, buy_px: b, sell_px: sl, debit, be, need, money, chg,
            max_profit: (w - debit) * lot - chg, max_loss: -(debit * lot + chg), p_profit: p, ev, legs,
            odds: oddsFor(opts, opts.sessions, need), lots: opts.bp != null ? Math.max(0, Math.min(2, Math.floor(0.9 * opts.bp / money))) : null,
            name: `BUY ${fmt(K1)} ${kind} · SELL ${fmt(K2)} ${kind}` });
        }
      }
      /* a single option, sold by today's close: its breakeven at 15:30 today */
      if (left >= 30) {
        for (const off of [-100, -50, 0]) {
          const K = atm + s * off, b = q(K, kind, 'B');
          if (!b) continue;
          const l = { kind, strike: K, qty: lot, avg: b, iv: ivOf(K, kind), T, adj: 0 };
          const chg = charges('BUY', b * lot) + charges('SELL', b * lot);
          const f = (x) => lot * (val(l, x, left, ctx.basis) - b) - chg;
          const r = roots(f, ctx.spot - 600, ctx.spot + 600);
          const be = r.length ? r.reduce((a, x) => (Math.abs(x - ctx.spot) < Math.abs(a - ctx.spot) ? x : a), r[0]) : null;
          if (be == null) continue;
          const need = s * (be - ctx.spot);
          if (need > within) continue;
          const Dc = dist(ctx.spot + ctx.basis * left / T, sig, left), p = Dc.reduce((a, [x, wt]) => a + (f(x) > 0 ? wt : 0), 0), ev = Dc.reduce((a, [x, wt]) => a + wt * f(x), 0);
          out[dir].push({ type: 'intraday', dir, kind, buy: K, buy_px: b, be, need, money: b * lot + charges('BUY', b * lot), chg, p_profit: p, ev,
            max_loss: -(b * lot + chg), loss_50: f(ctx.spot - s * 50), gain_100: f(ctx.spot + s * 100), legs: [l],
            odds: oddsFor(opts, 0, need), lots: opts.bp != null ? Math.max(0, Math.min(2, Math.floor(0.9 * opts.bp / (b * lot)))) : null,
            name: `BUY ${fmt(K)} ${kind} · sell by 15:15 today` });
        }
      }
      /* one pick per band, best first by the model's expected rupees at the delivered volatility, then the chance of profit:
         move = needs NIFTY 10-50 points your way; hold = profits if NIFTY just holds (within 10 points); cushion = profits even if NIFTY
         moves 10-150 points against you (a smaller win for a higher chance); intraday = one option, sold by today's close */
      const by = (a, b) => (b.ev - a.ev) || (b.p_profit - a.p_profit), all = out[dir].sort(by);
      const band = (c) => c.type === 'intraday' ? 'intraday' : c.need > 10 ? 'move' : c.need >= -10 ? 'hold' : c.need >= -150 ? 'cushion' : null;
      all.forEach((c) => { c.band = band(c); });
      out[dir] = ['move', 'hold', 'cushion', 'intraday'].map((b) => all.find((c) => c.band === b)).filter(Boolean);
      out.all = (out.all || 0) + all.length;
    });
    return out;
  }
  /* measured odds for a breakeven `need` points away (negative = already in your favour) */
  function oddsFor(opts, sessions, need) {
    if (!opts.odds) return null;
    if (need > 0) return { pct: moveOdds(opts.odds, opts.hm, sessions, need), kind: 'reach' };
    const against = moveOdds(opts.odds, opts.hm, sessions, Math.max(1, -need));
    return against == null ? null : { pct: 100 - against, kind: 'hold' };
  }
  const fmt = (v) => Math.round(v).toLocaleString('en-IN');
  return { DAY_MIN, LOT, REAL, bs, years, charges, val, pnl, roots, dist, probAbove, analyse, levelFor, moveOdds, moveCap, finder, intrinsic };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = PFM;

/* ---------------------------------------------------------------- the card */
if (typeof document !== 'undefined') (() => {
  const css = `
.pf{padding:14px 16px 14px;border-bottom:1px solid #1a2a48;background:radial-gradient(900px 260px at 100% -40%,rgba(79,140,255,.10),transparent),rgba(6,14,28,.55)}
.pf-top{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap;justify-content:space-between}.pf-at{font-size:11.5px;color:var(--mut)}
.pf-read{font-size:13px;line-height:1.55;color:#d6e0f2;margin:6px 0 8px}.pf-read b{color:#fff}
.pf-g{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:14px}@media(max-width:900px){.pf-g{grid-template-columns:minmax(0,1fr)}}
.pf-cv{position:relative;background:rgba(4,10,22,.6);border:1px solid #1d2f52;border-radius:12px;padding:6px}.pf-cv canvas{display:block;width:100%;height:300px}
@media(max-width:600px){.pf-cv canvas{height:240px}}
.pf-tip{position:absolute;pointer-events:none;background:rgba(8,16,32,.95);border:1px solid #2c3b58;border-radius:8px;padding:6px 8px;font:12px var(--mono,monospace);color:#e8eef9;white-space:nowrap;display:none;z-index:2}
.pf-leg{display:flex;flex-wrap:wrap;gap:10px;font-size:11.5px;color:var(--mut);margin:6px 2px 0}.pf-leg i{display:inline-block;width:18px;height:0;border-top:3px solid;vertical-align:middle;margin-right:5px}
.pf-k{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr));gap:7px}
.pf-k>div{background:rgba(13,26,51,.75);border:1px solid #1d2f52;border-radius:10px;padding:7px 9px}.pf-k small{display:block;font-size:10.5px;letter-spacing:.8px;text-transform:uppercase;color:var(--mut)}
.pf-k b{font:700 15px var(--mono,monospace);color:#e8eef9}.pf-k b.up{color:var(--green)}.pf-k b.down{color:var(--red)}.pf-k em{display:block;font-style:normal;font-size:11.5px;color:#b8c7e0;margin-top:2px;line-height:1.35}
.pf-t{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}.pf-t th{font-size:10.5px;letter-spacing:.6px;text-transform:uppercase;color:var(--mut);text-align:right;padding:4px 6px;border-bottom:1px solid #1d2f52;font-weight:600}
.pf-t th:first-child,.pf-t td:first-child{text-align:left}.pf-t td{white-space:nowrap;text-align:right;padding:4px 6px;border-bottom:1px solid rgba(29,47,82,.5);font-family:var(--mono,monospace);color:#d6e0f2}
.pf-t td.up{color:var(--green)}.pf-t td.down{color:var(--red)}.pf-t tr.now td{background:rgba(79,140,255,.08)}.pf-tw{overflow-x:auto}
.pf-sec{margin-top:12px}.pf-sec>summary{cursor:pointer;font-size:12.5px;color:#8fb4ff;font-weight:600;padding:4px 0}
.pf-f{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));gap:10px;margin-top:6px}
.pf-side{border:1px solid #1d2f52;border-radius:12px;padding:9px 10px;background:rgba(10,20,40,.5)}.pf-side.lean{border-color:#ffcf5a55;box-shadow:0 0 0 1px #ffcf5a22 inset}
.pf-side h4{margin:0 0 6px;font-size:12.5px;letter-spacing:.6px;text-transform:uppercase;color:#cbd6ea}.pf-side h4 .tag{font-size:10.5px;color:#ffcf5a;margin-left:6px}
.pf-c{border-top:1px solid rgba(29,47,82,.6);padding:7px 0}.pf-c:first-of-type{border-top:none}.pf-c b{font:700 13px var(--mono,monospace);color:#e8eef9}
.pf-c .bl{font-size:10.5px;letter-spacing:.7px;text-transform:uppercase;color:#ffcf5a;margin-bottom:2px}.pf-c .q{font-size:12px;color:#b8c7e0;line-height:1.5;margin-top:2px}.pf-c .q span{white-space:normal}@media(min-width:700px){.pf-c .q span{white-space:nowrap}}.pf-c button{margin-top:5px;font-size:11.5px;padding:3px 9px;border-radius:999px;border:1px solid #3a4d72;background:transparent;color:#a9c4ff;cursor:pointer}
.pf-c button.on{background:#a184ff33;border-color:#a184ff;color:#e3d9ff}.pf-c.best{background:rgba(255,207,90,.05);border-radius:8px;padding:7px 6px}
.pf-honest{font-size:12px;line-height:1.55;color:#cbd6ea;background:rgba(255,182,74,.06);border:1px solid rgba(255,182,74,.25);border-radius:10px;padding:8px 10px;margin-top:8px}
.pf-foot{font-size:11px;color:var(--dim);margin-top:8px}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  /* small helpers of our own (brain.js keeps its helpers private) */
  const IST = () => new Date(Date.now() + (new Date().getTimezoneOffset() + 330) * 60000);
  const jfetch = async (u) => { try { const r = await fetch(u + '?t=' + Date.now(), { cache: 'no-store' }); return r.ok ? await r.json() : null; } catch (e) { return null; } };
  const RAWM = typeof RAWB !== 'undefined' ? RAWB.replace('/docs/data/', '/docs/models/') : 'models/';
  const MONS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const dmy = (s) => { const d = String(s || ''); return d.length >= 10 ? +d.slice(8, 10) + ' ' + MONS[+d.slice(5, 7) - 1] : d; };
  const PF = { sel: null, key: '', odds: null, oddsTried: false, A: null, view: null };
  const f0 = (v) => Math.round(v).toLocaleString('en-IN'), pts = (v) => (v >= 0 ? '+' : '−') + f0(Math.abs(v)) + ' pts';
  const rs = (v) => v === Infinity ? 'Unlimited' : v === -Infinity ? 'Unlimited' : inr(Math.round(v));
  const pct = (p) => p == null ? '—' : Math.round(p * 100) + '%';
  const hmNow = () => { const d = IST(); return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); };
  function sessionsTo(exp) {
    const d = IST(), t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate())), e = new Date(exp + 'T00:00:00Z'); let n = 0;
    for (let x = new Date(t.getTime() + 864e5); x <= e; x = new Date(x.getTime() + 864e5)) if (x.getUTCDay() % 6) n++;
    return n;
  }
  function minsTo(exp, left) { return left + DAYM * sessionsTo(exp); }
  const DAYM = 375;
  /* the context: spot, future basis, minutes, at-the-money IV, from the chain */
  function ctxOf() {
    if (typeof OC === 'undefined' || !OC || !OC.rows || !OC.epm || !OC.epm.ok) return null;
    const m = OC.epm, sp = +(OC.spot || m.spot);
    return { spot: sp, basis: (+m.forward || sp) - +(m.spot || sp), left: +m.minutes_left || 0, T: +m.minutes_to_expiry, atmIv: (+m.atm_iv || 13) / 100, expiry: OC.expiry, real: PFM.REAL, at: OC.at };
  }
  /* your open NIFTY option positions as legs */
  function legsOf(ctx) {
    const B = S.im; if (!B || !B.ok) return { legs: [], note: B ? 'INDmoney is not answering right now.' : 'Connect INDmoney to see your positions here.' };
    const rows = {}; (OC.rows || []).forEach((r) => { rows[+r.k] = r; });
    const ex = {}; ((S.ex || {}).positions || []).forEach((p) => { ex[String(p.security_id)] = p; });
    const legs = (B.open || []).filter((p) => String(p.symbol || 'NIFTY').toUpperCase().startsWith('NIFTY') && (p.kind === 'CE' || p.kind === 'PE')).map((p) => {
      const qty = p.buy_qty != null && p.sell_qty != null && (p.buy_qty || p.sell_qty) ? (+p.buy_qty - +p.sell_qty) : +p.qty;
      const o = (rows[+p.strike] || {})[p.kind.toLowerCase()] || {}, same = p.expiry === ctx.expiry;
      const T = same ? ctx.T : minsTo(p.expiry, ctx.left), iv = (((o.epm || {}).iv || o.iv) && same ? ((o.epm || {}).iv || o.iv) : ctx.atmIv * 100) / 100;
      const ltp = +(p.ltp || o.ltp || 0), l = { kind: p.kind, strike: +p.strike, expiry: p.expiry, qty, avg: +p.avg, ltp, iv, T, sid: String(p.security_id), name: p.name, adj: 0, pnl: p.pnl, plan: ex[String(p.security_id)] };
      l.adj = ltp ? ltp - PFM.val({ ...l, adj: 0 }, ctx.spot, 0, ctx.basis) : 0;
      return l;
    }).filter((l) => l.qty);
    return { legs, note: legs.length ? '' : 'No open NIFTY option positions right now.' };
  }
  function kindName(legs) {
    const L = legs.filter((l) => l.qty > 0), Sx = legs.filter((l) => l.qty < 0), c = L.filter((l) => l.kind === 'CE'), p = L.filter((l) => l.kind === 'PE');
    if (!Sx.length && c.length && p.length) return c.every((x) => p.every((y) => x.strike === y.strike)) ? 'a long straddle (bought call and put at the same strike)' : 'a long strangle (a bought call and a bought put): it needs a big move either way';
    if (!Sx.length && c.length) return 'bought calls: they need NIFTY up';
    if (!Sx.length && p.length) return 'bought puts: they need NIFTY down';
    if (Sx.length && L.length) return 'a spread (bought and sold options)';
    return 'sold options: they gain when NIFTY stays still and lose on a big move';
  }

  const keyOf = () => [typeof OC !== 'undefined' && OC && OC.at, S.im && S.im.at, S.ex && S.ex.at, S.tc && S.tc.at, PF.sel, !!PF.odds].join('|');
  function draw() {
    const box = $('tv-pf'); if (!box) return;
    PF.key = keyOf();
    const ctx = ctxOf();
    if (!ctx) { box.replaceChildren(E('div', 'tv-k', 'Your NIFTY positions · payoff'), E('div', 'tt-sub', 'Waiting for the live option chain (fno_chain.json).')); return; }
    const { legs, note } = legsOf(ctx), M = PF.odds, hm = hmNow(), sess = sessionsTo(ctx.expiry);
    const tc = S.tc || {}, V = tc.view || {}, bp = S.im && S.im.ok ? +S.im.buying_power : null;
    const F = PFM.finder(OC, ctx, { within: 50, odds: M, hm, sessions: sess, bp });
    const sel = PF.sel != null ? [...F.UP, ...F.DOWN].find((c) => c.name === PF.sel) : null;
    if (PF.sel && !sel) PF.sel = null;
    const A = legs.length ? PFM.analyse(legs, ctx) : null, Aw = sel ? PFM.analyse([...legs, ...sel.legs.map((l) => ({ ...l }))], ctx) : null;
    PF.A = A; PF.Aw = Aw; PF.ctx = ctx; PF.legs = legs; PF.selC = sel;
    const els = [];
    const top = E('div', 'pf-top'); top.append(E('span', 'tv-k', 'Your NIFTY positions · the payoff in detail'), E('span', 'pf-at', `NIFTY ${fnum(ctx.spot, 1)} · chain ${ctx.at || ''} IST · expiry ${dmy(ctx.expiry)} (${sess ? sess + ' session' + (sess > 1 ? 's' : '') + ' after today' : 'today'})`));
    els.push(top);
    if (A) {
      const near = (arr) => arr.map((x) => `${f0(x)} (${pts(x - ctx.spot)})`).join(' or ');
      const up = A.be.filter((x) => x > ctx.spot), dn = A.be.filter((x) => x < ctx.spot);
      const oddsUp = up.length && M ? PFM.moveOdds(M, hm, sess, up[0] - ctx.spot) : null, oddsDn = dn.length && M ? PFM.moveOdds(M, hm, sess, ctx.spot - dn[dn.length - 1]) : null;
      const r = E('div', 'pf-read');
      r.innerHTML = `You hold <b>${kindName(legs)}</b>. It is at <b class="${A.unreal >= 0 ? 'up' : 'down'}">${rs(A.unreal)}</b> now. At expiry it makes money only ${A.be.length ? `if NIFTY ends ${dn.length ? `below <b>${f0(dn[dn.length - 1])}</b> (${pts(dn[dn.length - 1] - ctx.spot)})` : ''}${dn.length && up.length ? ' or ' : ''}${up.length ? `above <b>${f0(up[0])}</b> (${pts(up[0] - ctx.spot)})` : ''}` : 'never (no breakeven in range)'}.`
        + (() => {
          if (!M || !A.be.length) return '';
          const cap = PFM.moveCap(M, hm, sess), ses = sess ? `${sess} session${sess === 1 ? '' : 's'} later` : 'by the close';
          const meas = [], far = [];
          if (dn.length) (oddsDn != null ? meas.push(`down on ${Math.round(oddsDn)}%`) : far.push('down'));
          if (up.length) (oddsUp != null ? meas.push(`up on ${Math.round(oddsUp)}%`) : far.push('up'));
          let t = meas.length ? ` Since 2025, from this time of day, NIFTY ended that far ${meas.join(' and ')} of days, ${ses}.` : '';
          if (far.length && cap) t += ` ${meas.length ? 'The other side is' : 'Both are'} further than anything measured: since 2025 NIFTY ended even ${cap.pts} points one chosen way on only ${Math.round(cap.pct)}% of days, ${ses}.`;
          return t;
        })()
        + ` If NIFTY does not move, time decay costs about <b>${inr(Math.round(-A.theta))}</b> a session.`
        + (A.beClose.length ? ` Back to ₹0 by today's close needs NIFTY at ${near(A.beClose)}.` : (ctx.left > 0 ? ' No NIFTY level brings it back to ₹0 by today\'s close.' : ''));
      els.push(r);
    } else els.push(E('div', 'pf-read', note));
    /* chart + key numbers */
    const g = E('div', 'pf-g'), L = E('div', ''), R = E('div', '');
    const cvw = E('div', 'pf-cv'), cv = E('canvas', ''), tip = E('div', 'pf-tip'); cv.id = 'pf-cv'; cvw.append(cv, tip); L.append(cvw);
    const lg = E('div', 'pf-leg');
    const li = (c, t, dash) => { const s = E('span', ''), i = E('i', ''); i.style.borderTopColor = c; if (dash) i.style.borderTopStyle = dash; s.append(i, document.createTextNode(t)); return s; };
    lg.append(li('#2de3a5', 'P&L at expiry'), li('#8fb4ff', 'P&L now', 'dashed'), li('#ffb64a', 'P&L at today\'s close', 'dotted'));
    if (sel) lg.append(li('#a184ff', 'at expiry, with ' + sel.name));
    lg.append(li('rgba(255,207,90,.6)', 'agents\' 8-in-10 close range'));
    L.append(lg);
    if (A) {
      const K = E('div', 'pf-k'), t = (k, v, cls, em) => { const d = E('div', ''); d.append(E('small', '', k), E('b', cls || '', v)); if (em) d.append(E('em', '', em)); K.append(d); };
      t('Unrealised P&L', rs(A.unreal), A.unreal >= 0 ? 'up' : 'down', `INDmoney says ${inr(Math.round(legs.reduce((a, l) => a + (+l.pnl || 0), 0)))}`);
      t('Max profit', rs(A.maxProfit), 'up', 'at expiry'); t('Max loss', rs(A.maxLoss), 'down', 'at expiry, all premium paid');
      t('Breakeven at expiry', A.be.length ? A.be.map(f0).join(' | ') : '—', '', A.be.map((x) => pts(x - ctx.spot)).join(' | '));
      t('Chance of profit at expiry', pct(A.pProfit), '', `the market prices ${pct(A.pMarket)}; NIFTY has moved about ${Math.round(PFM.REAL * 100)}% of the priced move`);
      t('Expected P&L at expiry', rs(A.ev), A.ev >= 0 ? 'up' : 'down', 'average over NIFTY\'s likely closes (model)');
      t('Time decay', inr(Math.round(A.theta)) + ' a session', 'down', 'if NIFTY stays where it is');
      const flat = Math.abs(A.delta) < 0.1 * legs.reduce((a, l) => a + Math.abs(l.qty), 0) * 0.5;
      t('Delta', inr(Math.round(A.delta)) + ' a point', flat ? '' : A.delta >= 0 ? 'up' : 'down', `${flat ? 'about flat: it barely moves with NIFTY here' : (A.delta >= 0 ? 'gains' : 'loses') + ' as NIFTY rises'} · at +50 pts: ${inr(Math.round(A.delta50))} a point`);
      t('Vega', inr(Math.round(A.vega)) + ' per IV point', '', 'if the options get dearer by 1 point');
      if (tc.close && tc.close.p50 && ctx.left > 0) {
        const c = tc.close, a = A.close(c.p50), b1 = A.close(c.p10), b2 = A.close(c.p90);
        t('At the agents\' predicted close', rs(a), a >= 0 ? 'up' : 'down', `NIFTY ${f0(c.p50)} · 8 in 10: ${rs(Math.min(b1, b2))} to ${rs(Math.max(b1, b2))}`);
      }
      R.append(K);
    }
    g.append(L, R); els.push(g);
    if (A) {
      /* scenario table */
      const tw = E('div', 'pf-tw'), tb = E('table', 'pf-t'), th = E('tr', '');
      ['NIFTY move', 'Level', 'P&L now', 'At today\'s close', 'At expiry'].concat(sel ? ['Expiry, with the trade'] : []).forEach((h) => th.append(E('th', '', h)));
      tb.append(th);
      [-300, -200, -100, -50, 0, 50, 100, 200, 300].forEach((mv) => {
        const x = ctx.spot + mv, tr = E('tr', mv === 0 ? 'now' : ''), c = (v) => E('td', v >= 0 ? 'up' : 'down', rs(v));
        tr.append(E('td', '', mv ? pts(mv) : 'stays'), E('td', '', f0(x)), c(A.now(x)), ctx.left > 0 ? c(A.close(x)) : E('td', '', '—'), c(A.exp(x)));
        if (Aw) tr.append(c(Aw.exp(x)));
        tb.append(tr);
      });
      tw.append(tb);
      /* if NIFTY does not move */
      const sv = E('div', 'tt-sub', 'If NIFTY stays at ' + f0(ctx.spot) + ': ' + A.stay.map((s, i) => `${s.ahead >= A.Tend ? 'at expiry' : i === 0 ? 'today\'s close' : `close +${i} session${i > 1 ? 's' : ''}`} ${rs(s.pnl)}`).join(' · '));
      /* the legs */
      const lt = E('table', 'pf-t'), lh = E('tr', '');
      ['Leg', 'Qty', 'Avg', 'Now', 'P&L', 'IV', 'Delta', 'Decay / session', 'Exit plan → NIFTY level now'].forEach((h) => lh.append(E('th', '', h)));
      lt.append(lh);
      legs.forEach((l) => {
        const d = (PFM.val(l, ctx.spot + 1, 0, ctx.basis) - PFM.val(l, ctx.spot - 1, 0, ctx.basis)) / 2, th_ = l.qty * (PFM.val(l, ctx.spot, Math.min(375, l.T), ctx.basis) - PFM.val(l, ctx.spot, 0, ctx.basis));
        const p = l.plan || {}, stl = p.stop ? PFM.levelFor(l, +p.stop, ctx) : null, tgl = p.target ? PFM.levelFor(l, +p.target, ctx) : null;
        const tr = E('tr', ''), pl = l.qty * (l.ltp - l.avg);
        tr.append(E('td', '', `NIFTY ${f0(l.strike)} ${l.kind} ${dmy(l.expiry)}`), E('td', '', (l.qty > 0 ? '' : 'sold ') + f0(Math.abs(l.qty)) + ` (${Math.abs(l.qty) / 65} lot${Math.abs(l.qty) === 65 ? '' : 's'})`), E('td', '', fnum(l.avg, 2)), E('td', '', fnum(l.ltp, 2)),
          E('td', pl >= 0 ? 'up' : 'down', rs(pl)), E('td', '', (l.iv * 100).toFixed(1) + '%'), E('td', '', d.toFixed(2)), E('td', 'down', rs(th_)),
          E('td', '', [stl ? `stop ${fnum(p.stop, 2)} ≈ NIFTY ${f0(stl)}` : p.stop ? `stop ${fnum(p.stop, 2)}` : '', tgl ? `target ${fnum(p.target, 2)} ≈ ${f0(tgl)}` : ''].filter(Boolean).join(' · ') || '—'));
        lt.append(tr);
      });
      const lw = E('div', 'pf-tw'); lw.append(lt);
      const dt = E('details', 'pf-sec'); dt.open = PF.openScen !== false; dt.ontoggle = () => { PF.openScen = dt.open; };
      dt.append(E('summary', '', 'What-if table, time decay and each leg'), tw, sv, lw);
      els.push(dt);
    }
    /* the 50-point finder */
    const fd = E('details', 'pf-sec'); fd.open = PF.openFind !== false; fd.ontoggle = () => { PF.openFind = fd.open; };
    fd.append(E('summary', '', 'Breakeven within 50 points: the structures that need the smallest move'));
    const lean = V.p_up > 0.5 ? 'UP' : V.p_up < 0.5 ? 'DOWN' : null, ff = E('div', 'pf-f');
    ['UP', 'DOWN'].forEach((dir) => {
      const side = E('div', 'pf-side' + (lean === dir && V.strength !== 'none' ? ' lean' : '')), h = E('h4', '', dir === 'UP' ? 'If NIFTY goes up · calls' : 'If NIFTY goes down · puts');
      if (lean === dir) h.append(E('span', 'tag', V.strength === 'none' ? `agents ${V.right_in_100} in 100: no edge` : `the agents' ${V.strength}: ${V.right_in_100} in 100`));
      side.append(h);
      const C = F[dir];
      if (!C.length) side.append(E('div', 'tt-sub', 'Nothing on the chain right now with a breakeven within 50 points.'));
      const BL = { move: 'Needs a small move your way', hold: 'Profits if NIFTY just holds', cushion: 'Cushion: profits even on a small move against you', intraday: 'Intraday: one option, out by today\'s close' };
      C.forEach((c, i) => {
        const d = E('div', 'pf-c');
        d.append(E('div', 'bl', BL[c.band] || ''), E('b', '', c.name));
        const q = E('div', 'q'), sp = (t) => { const s = E('span', '', t); q.append(s, document.createTextNode(' · ')); };
        if (c.type === 'spread') {
          sp(`net ${fnum(c.debit, 2)} (buy ${fnum(c.buy_px, 2)}, sell ${fnum(c.sell_px, 2)})`);
          sp(`breakeven ${f0(c.be)} (${c.need <= 0 ? `already ${f0(-c.need)} pts in your favour` : `NIFTY ${pts(c.need * (dir === 'UP' ? 1 : -1))} by expiry`})`);
          sp(`max profit ${rs(c.max_profit)} ${dir === 'UP' ? 'above' : 'below'} ${f0(c.sell)}`); sp(`max loss ${rs(c.max_loss)} ${dir === 'UP' ? 'below' : 'above'} ${f0(c.buy)}`);
        } else {
          sp(`near ${fnum(c.buy_px, 2)}`); sp(`breakeven by 15:30 today ${f0(c.be)} (${pts(c.need * (dir === 'UP' ? 1 : -1))})`);
          sp(`NIFTY ${pts(dir === 'UP' ? 100 : -100)}: ${rs(c.gain_100)}`); sp(`NIFTY ${pts(dir === 'UP' ? -50 : 50)}: ${rs(c.loss_50)}`);
        }
        sp(`chance of profit ${pct(c.p_profit)} (model)`);
        if (c.odds && c.odds.pct != null) sp(c.odds.kind === 'reach' ? `NIFTY ended ${f0(c.need)}+ pts that way on ${Math.round(c.odds.pct)}% of days (2025–26)` : `NIFTY did not end ${f0(-c.need)}+ pts against on ${Math.round(c.odds.pct)}% of days (2025–26)`);
        sp(`model expectation ${rs(c.ev)} a lot`);
        sp(`1 lot needs ${inr(Math.round(c.money))}` + (c.lots == null ? '' : c.lots ? ` · fits your money: ${c.lots} lot${c.lots > 1 ? 's' : ''}` : ' · more than 90% of your buying power'));
        q.lastChild && q.lastChild.nodeType === 3 && q.removeChild(q.lastChild);
        d.append(q);
        { const bt = E('button', PF.sel === c.name ? 'on' : '', PF.sel === c.name ? 'Shown on the chart · hide' : (legs.length ? 'Show with your positions' : 'Show on the chart')); bt.onclick = () => { PF.sel = PF.sel === c.name ? null : c.name; draw(); }; d.append(bt); }
        side.append(d);
      });
      ff.append(side);
    });
    fd.append(ff);
    const hon = E('div', 'pf-honest');
    const o50 = M ? PFM.moveOdds(M, hm, sess, 50) : null, o50c = M ? PFM.moveOdds(M, hm, 0, 50) : null, t50 = M ? PFM.moveOdds(M, hm, 0, 50, 'touch_pct') : null;
    hon.textContent = `How to read this: a breakeven close to spot does not change the odds; it swaps the big win for a higher chance of a small one, and the money you can lose is capped by the debit.`
      + (o50 != null ? ` Since 2025, from this time of day NIFTY finished at least 50 points one chosen way on ${Math.round(o50)}% of days by this expiry${o50c != null ? `, and ${Math.round(o50c)}% by the same day's close (it touched +50 on the way on ${Math.round(t50)}%)` : ''}.` : '')
      + ` So without a real edge from the agents (now ${V.right_in_100 != null ? V.right_in_100 + ' in 100' : 'unknown'}), every line here is close to a coin flip after charges: the "model expectation" is the honest number to watch.`
      + ` A spread needs the buy order placed first; INDmoney may block a little margin for the sold leg beyond the net cost shown. The spreads are sized from your F&O buying power${bp != null ? ` (${inr(Math.round(bp))})` : ''}.`;
    fd.append(hon);
    els.push(fd, E('div', 'pf-foot', 'Priced from the live chain at its bid and ask, with full charges (brokerage, exchange, SEBI, STT, stamp, GST). Odds: a log-normal at 0.71 of implied volatility and measured 2025–26 frequencies (quant/run_move_odds.py). A suggestion only: nothing is ordered for you; you place it on INDmoney. Not investment advice.'));
    box.replaceChildren(...els);
    chart(); hook();
  }

  /* the payoff chart: expiry (green above zero, red below, filled), now (dashed blue), today's close (dotted amber), with the trade (violet) */
  function chart(hx) {
    const cv = $('pf-cv'), ctx = PF.ctx, A = PF.A, Aw = PF.Aw; if (!cv || !ctx) return;
    const dpr = window.devicePixelRatio || 1, W = cv.clientWidth || 600, H = cv.clientHeight || 300;
    if (cv.width !== Math.round(W * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
    const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
    const curves = [];
    if (A) curves.push(['exp', A.exp], ['now', A.now]); if (A && ctx.left > 0) curves.push(['close', A.close]);
    if (Aw) curves.push(['with', Aw.exp]);
    if (!curves.length && PF.selC) { const B = PFM.analyse(PF.selC.legs, ctx); PF.Aw = B; curves.push(['with', B.exp]); }
    if (!curves.length) { g.fillStyle = '#8b9bb8'; g.font = '13px sans-serif'; g.fillText('No positions to draw. Pick a structure below to see its payoff.', 14, H / 2); return; }
    const bes = [...(A ? A.be : []), ...(PF.Aw ? PF.Aw.be : [])];
    const span = Math.min(1600, Math.max(600, ...bes.map((b) => Math.abs(b - ctx.spot) + 250)));
    const x0 = ctx.spot - span, x1 = ctx.spot + span, N = 220, xs = []; for (let i = 0; i <= N; i++) xs.push(x0 + (x1 - x0) * i / N);
    const ys = curves.map(([k, f]) => [k, xs.map(f)]);
    let lo = Math.min(0, ...ys.flatMap((y) => y[1])), hi = Math.max(0, ...ys.flatMap((y) => y[1]));
    const pad = (hi - lo) * 0.08 || 1000; lo -= pad; hi += pad;
    const L = 62, Rr = 10, T = 14, B = 26, pw = W - L - Rr, ph = H - T - B;
    const X = (v) => L + (v - x0) / (x1 - x0) * pw, Y = (v) => T + (hi - v) / (hi - lo) * ph;
    /* agents' close range and the delivered expected move to expiry */
    const tc = S.tc || {};
    if (tc.close && tc.close.p10 && ctx.left > 0) { g.fillStyle = 'rgba(255,207,90,.08)'; g.fillRect(X(tc.close.p10), T, X(tc.close.p90) - X(tc.close.p10), ph); }
    /* grid and axes */
    g.strokeStyle = 'rgba(120,155,210,.12)'; g.lineWidth = 1; g.font = '11px JetBrains Mono,monospace'; g.fillStyle = '#8b9bb8';
    for (let i = 0; i <= 4; i++) { const v = lo + (hi - lo) * i / 4, y = Y(v); g.beginPath(); g.moveTo(L, y); g.lineTo(W - Rr, y); g.stroke(); g.fillText((v < 0 ? '−₹' : '₹') + (Math.abs(v) >= 1e5 ? (Math.abs(v) / 1e5).toFixed(1) + 'L' : (Math.abs(v) / 1e3).toFixed(0) + 'k'), 4, y + 4); }
    const nx = W < 500 ? 3 : 5; for (let i = 0; i <= nx; i++) { const v = x0 + (x1 - x0) * i / nx; g.fillText(f0(v), Math.min(W - 48, Math.max(L - 10, X(v) - 20)), H - 8); }
    g.strokeStyle = 'rgba(233,238,248,.35)'; g.beginPath(); g.moveTo(L, Y(0)); g.lineTo(W - Rr, Y(0)); g.stroke();
    /* expiry: filled green above zero, red below */
    const ex = ys.find((y) => y[0] === 'exp');
    if (ex) {
      ['up', 'dn'].forEach((s) => {
        g.beginPath(); g.moveTo(X(xs[0]), Y(0));
        xs.forEach((x, i) => g.lineTo(X(x), Y(s === 'up' ? Math.max(0, ex[1][i]) : Math.min(0, ex[1][i]))));
        g.lineTo(X(xs[N]), Y(0)); g.closePath(); g.fillStyle = s === 'up' ? 'rgba(45,227,165,.10)' : 'rgba(255,95,117,.10)'; g.fill();
      });
      for (let i = 1; i <= N; i++) { const a = ex[1][i - 1], b = ex[1][i]; g.strokeStyle = (a + b) / 2 >= 0 ? '#2de3a5' : '#ff5f75'; g.lineWidth = 2.4; g.beginPath(); g.moveTo(X(xs[i - 1]), Y(a)); g.lineTo(X(xs[i]), Y(b)); g.stroke(); }
    }
    const line = (k, col, dash, w) => { const y = ys.find((q) => q[0] === k); if (!y) return; g.setLineDash(dash); g.strokeStyle = col; g.lineWidth = w; g.beginPath(); xs.forEach((x, i) => (i ? g.lineTo(X(x), Y(y[1][i])) : g.moveTo(X(x), Y(y[1][i])))); g.stroke(); g.setLineDash([]); };
    line('close', '#ffb64a', [2, 4], 1.8); line('now', '#8fb4ff', [7, 5], 1.8); line('with', '#a184ff', [], 2.4);
    /* spot, breakevens */
    g.strokeStyle = 'rgba(233,238,248,.5)'; g.setLineDash([4, 4]); g.beginPath(); g.moveTo(X(ctx.spot), T); g.lineTo(X(ctx.spot), T + ph); g.stroke(); g.setLineDash([]);
    g.fillStyle = '#e8eef9'; g.fillText(f0(ctx.spot), Math.min(W - 50, X(ctx.spot) + 4), T + 10);
    const dot = (x, col, hollow) => { if (x < x0 || x > x1) return; g.beginPath(); g.arc(X(x), Y(0), 4.5, 0, 2 * Math.PI); if (hollow) { g.strokeStyle = col; g.lineWidth = 2; g.stroke(); } else { g.fillStyle = col; g.fill(); } };
    if (A) { A.be.forEach((b) => dot(b, '#e8eef9')); A.beNow.forEach((b) => dot(b, '#8fb4ff', true)); }
    if (PF.Aw) PF.Aw.be.forEach((b) => dot(b, '#a184ff'));
    /* hover */
    const tip = cv.parentNode.querySelector('.pf-tip');
    if (hx != null && hx >= L && hx <= W - Rr) {
      const lv = x0 + (hx - L) / pw * (x1 - x0);
      g.strokeStyle = 'rgba(233,238,248,.35)'; g.beginPath(); g.moveTo(hx, T); g.lineTo(hx, T + ph); g.stroke();
      const parts = [`NIFTY ${f0(lv)} (${pts(lv - ctx.spot)})`];
      if (A) { parts.push(`now ${rs(A.now(lv))}`); if (ctx.left > 0) parts.push(`today's close ${rs(A.close(lv))}`); parts.push(`expiry ${rs(A.exp(lv))}`); }
      if (PF.Aw) parts.push(`with the trade, expiry ${rs(PF.Aw.exp(lv))}`);
      tip.innerHTML = parts.join('<br>'); tip.style.display = 'block';
      const tw = tip.offsetWidth; tip.style.left = Math.min(W - tw - 4, Math.max(4, hx + 12)) + 'px'; tip.style.top = '10px';
    } else if (tip) tip.style.display = 'none';
    PF.geom = { L, W, Rr };
  }
  function hook() {
    const cv = $('pf-cv'); if (!cv || cv.dataset.h) return; cv.dataset.h = '1';
    const mv = (e) => { const r = cv.getBoundingClientRect(), t = e.touches ? e.touches[0] : e; chart(t.clientX - r.left); };
    cv.addEventListener('mousemove', mv); cv.addEventListener('touchstart', mv, { passive: true }); cv.addEventListener('touchmove', mv, { passive: true });
    cv.addEventListener('mouseleave', () => chart());
  }
  async function tick() {
    if ($('t-co').hidden) return;
    if (!PF.odds && !PF.oddsTried) { PF.oddsTried = true; PF.odds = await jfetch(RAWM + 'move_odds.json') || await jfetch('models/move_odds.json'); }
    if (keyOf() === PF.key) return; draw();
  }
  window.addEventListener('resize', () => { if (!$('t-co').hidden) chart(); });
  setInterval(tick, 4000); setTimeout(tick, 1600);
  window.pfDraw = () => { PF.key = ''; tick(); };
})();

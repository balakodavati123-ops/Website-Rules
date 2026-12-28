/*! agents.js · Balaji Trading Desk · the Agents tab: who watches which corner of the market, live (21 Dec 2026).
 * One picture of the whole floor. Outer ring: the swarm's 93 market agents, one per order book (50 NIFTY stocks by sector, the NIFTY
 * future, 21 calls and 21 puts around the money); each dot's colour is its vote (green buyers / rising, red sellers / falling), its size
 * its weight. Middle: the four groups they report to. Inner ring: the analysts that read the market as a whole (the swarm's coordinator,
 * your rule, the order-book analyst, breadth, option writers, volume, news, gamma, overnight) and the four gatekeepers of your own
 * positions (coach, exit plan, way out, daily loss limit). Centre: NIFTY and the desk's one call. Dots travel along the lines the way the
 * data does. Tap any agent: what it watches, what it sees now, what it concludes, how it decides and its scored record. The feed on the
 * right lists every change of mind as it happens. With ⚡ Live prices on this device the outer ring re-votes on every tick (docs/live.js);
 * without it, the engine's minute-by-minute reads. Display only: nothing here places an order.
 */
(function () {
  'use strict';
  if (typeof document === 'undefined') return;
  const G = '#2de3a5', R = '#ff5f75', B = '#4f8cff', A = '#ffd27a', M = '#8ea3c4', FG = '#e8eef9', BG = '#060a13', V = '#a184ff';
  const css = document.createElement('style');
  css.textContent = `#eye{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:12px}@media(max-width:900px){#eye{grid-template-columns:1fr}}
.eye-cv{width:100%;display:block;background:radial-gradient(circle at 50% 50%,#0b1630 0,#060a13 70%);border:1px solid #1d2f52;border-radius:12px;cursor:pointer;touch-action:manipulation}
.eye-side{display:flex;flex-direction:column;gap:10px;min-width:0}.eye-p{background:rgba(13,26,51,.78);border:1px solid #1d2f52;border-radius:10px;padding:10px 12px;font-size:12.5px;color:#cbd6ea;line-height:1.5}
.eye-p h3{margin:0 0 4px;font-size:14px;color:${FG}}.eye-p small{display:block;font-size:10.5px;letter-spacing:.8px;text-transform:uppercase;color:var(--mut,#8ea3c4);margin:7px 0 2px}
.eye-p .v{font:800 13px var(--mono,monospace)}.eye-p .up{color:${G}}.eye-p .down{color:${R}}.eye-p .mut{color:var(--mut,#8ea3c4)}
.eye-f{max-height:360px;overflow:auto;font:11.5px var(--mono,monospace)}.eye-f div{padding:3px 0;border-top:1px solid rgba(29,47,82,.6)}.eye-f div:first-child{border-top:0}
.eye-f i{font-style:normal;color:var(--mut,#8ea3c4);margin-right:6px}.eye-f .up{color:#8ff0bf}.eye-f .down{color:#ffb3bf}.eye-f .gk{color:${A}}
.eye-lg{display:flex;flex-wrap:wrap;gap:10px;font-size:11px;color:var(--mut,#8ea3c4);margin-top:6px}.eye-lg span::before{content:'';display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:4px;vertical-align:-1px;background:var(--c)}
.eye-how summary{cursor:pointer;color:#9cc2ff;font-size:12px}.eye-how p{margin:6px 0 0}`;
  document.head.appendChild(css);

  const E = { d: {}, at: 0, rec: null, recAt: 0, sel: 'core', nodes: [], links: [], parts: [], feed: [], prev: {}, raf: 0, cv: null, W: 0, H: 0, dpr: 1, last: 0, shown: false };
  const gl = {                                                               /* globals of the other scripts */
    N50: () => (window.B50 ? window.B50.N50 : null), OC: () => (typeof OC !== 'undefined' ? OC : null), S: () => (typeof S !== 'undefined' ? S : null),
    LIVE: () => (typeof LIVE !== 'undefined' ? LIVE : null), SWD: () => (window.B50 ? window.B50.SWD : null) };
  const live = () => !!(window.liveOn && window.liveOn());
  const ist = () => new Date(Date.now() + 330 * 60000).toISOString().slice(11, 19);
  const sg = (v, d = 2) => (v == null ? '—' : (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(d));
  const pct = (v) => (v == null ? '—' : Math.round(v * 100) + '%');
  const inr = (v) => (v == null ? '—' : (v >= 0 ? '+' : '−') + '₹' + Math.abs(Math.round(v)).toLocaleString('en-IN'));
  const col = (v, a = 1) => { if (v == null) return `rgba(90,107,136,${a})`; const k = Math.min(1, Math.abs(v)), c = v >= 0 ? [45, 227, 165] : [255, 95, 117];
    return Math.abs(v) < 0.08 ? `rgba(120,140,175,${a})` : `rgba(${c[0]},${c[1]},${c[2]},${(0.35 + 0.65 * k) * a})`; };
  const toneCol = (t) => (t > 0 ? G : t < 0 ? R : B);

  async function load() {
    const get_ = window.get || (typeof get !== 'undefined' ? get : null); if (!get_) return;
    const [ob, pc, ex, wo, lg, ov, sw] = await Promise.all(['order_books', 'positions_coach', 'exit_plan', 'way_out', 'loss_guard', 'overnight', 'swarm'].map((f) => get_(f).catch(() => null)));
    Object.assign(E.d, { ob, pc, ex, wo, lg, ov, sw });
    if (Date.now() - E.recAt > 120000) { E.recAt = Date.now(); E.rec = await get_('swarm_record').catch(() => null); }
    if (typeof window.n50Load === 'function') await window.n50Load();
    if (!gl.OC() && typeof window.fnoLoad === 'function') await window.fnoLoad();
    E.at = Date.now();
  }

  /* ------------------------------------------------------------ what each agent knows now */
  function swarmNow() { const s = gl.SWD() || E.d.sw; return window.swarmLive ? window.swarmLive(s) : s; }
  function analysts() {
    const fl = ((E.d.ob || {}).floor || {}), fa = Object.fromEntries((fl.agents || []).map((a) => [a.id, a])), SW = swarmNow() || {}, card = SW.card || {}, sc = card.swarm || {};
    const out = [];
    out.push({ id: 'swarm', name: 'Swarm coordinator', watches: 'all 93 market agents', tone: SW.side === 'UP' ? 1 : SW.side === 'DOWN' ? -1 : 0,
      verdict: `${SW.side || '—'} ${SW.consensus != null ? sg(SW.consensus) : ''}`, text: Object.entries(SW.groups || {}).map(([g, x]) => `${g} ${sg(x.vote)}`).join(' · '),
      how: 'Averages each group of agents (stocks, future, calls, puts) and weighs the groups 40/20/20/20 into one reading: UP or DOWN at ±0.20, else NO SIDE. Every minute its call is scored against NIFTY 15 minutes later.',
      rec: sc.calls ? `${sc.calls} calls since ${card.since}: ${sc.hit_pct}% right, ${sg(sc.pts, 1)} NIFTY points in its calls' direction. Not proven: it sends no alerts.` : 'No scored calls yet.' });
    const v = window.FLW && window.FLW.verdict ? window.FLW.verdict() : null;
    out.push({ id: 'rule', name: 'Your rule (strategist)', watches: '50-stock breadth + option flow', tone: v ? (v.cls === 'up' || v.cls === 'lean-up' ? 1 : v.cls === 'down' || v.cls === 'lean-down' ? -1 : 0) : (fa.strategist || {}).tone || 0,
      verdict: v ? v.word : (fa.strategist || {}).verdict || '—', text: v ? v.short : (fa.strategist || {}).text || '',
      how: 'Your breadth-and-flow rule: calls when 60%+ of NIFTY\'s weight is up with the heavy ten and put writers adding; puts on the mirror. The one voice for every BUY on the desk.', rec: '' });
    const OBL = window.ob50Live ? window.ob50Live(null, window.n50Live ? window.n50Live(gl.N50()) : gl.N50()) : null, bk = fa.book || {};
    out.push({ id: 'book', name: 'Order-book analyst', watches: 'the heavy ten + all 50 books', tone: OBL && OBL.n ? (OBL.book > 0.05 ? 1 : OBL.book < -0.05 ? -1 : 0) : bk.tone || 0,
      verdict: OBL && OBL.n ? `${OBL.book >= 0 ? 'buyers' : 'sellers'} ahead ${Math.abs(Math.round(OBL.book * 100))}%` : bk.verdict || '—',
      text: OBL && OBL.n ? `all 50, live: buyers ahead in ${pct(OBL.buy_w)} of the weight, ${pct(OBL.vwap_w)} above VWAP. Minute read: ${bk.verdict || '—'}` : bk.text || '',
      how: 'Adds up who is waiting to buy and who is waiting to sell in every stock\'s order book, weighted by its weight in NIFTY, plus where each trades against its VWAP.', rec: 'Recorded every minute since 18 Dec 2026; no history to test it on yet, so it is context.' });
    const N = (window.n50Live ? window.n50Live(gl.N50()) : gl.N50()) || {}, ss = N.summary || {};
    out.push({ id: 'breadth', name: 'Breadth agent', watches: 'all 50 stocks\' moves', tone: ss.pts > 5 ? 1 : ss.pts < -5 ? -1 : 0, verdict: ss.seen ? `${ss.up}▲ ${ss.down}▼ · ${sg(ss.pts, 1)} pts` : '—',
      text: ss.mood ? `${ss.mood}. Lifting: ${(ss.leaders || []).slice(0, 3).join(', ')}. Dragging: ${(ss.laggards || []).slice(0, 3).join(', ')}.${ss.narrow ? ' ' + ss.narrow : ''}` : '',
      how: 'Each stock\'s move times its weight in NIFTY = the points it adds or takes away. A narrow move (few stocks, heavy weights) is easier to reverse.', rec: '' });
    const Wm = typeof window.wmCalc === 'function' ? window.wmCalc(window.ocLiveChain ? window.ocLiveChain(gl.OC()) : gl.OC()) : null;
    out.push({ id: 'writers', name: 'Option writers', watches: 'open interest by strike', tone: Wm ? (Wm.pd > Wm.cd ? 1 : Wm.cd > Wm.pd ? -1 : 0) : 0,
      verdict: Wm ? `walls ${Math.round(Wm.pw)} – ${Math.round(Wm.cw)}` : '—', text: Wm ? `PCR ${Wm.pcr ? Wm.pcr.toFixed(2) : '—'} · today put OI ${sg(Wm.pd / 1e5, 1)}L, call OI ${sg(Wm.cd / 1e5, 1)}L · max pain ${Math.round(Wm.pain)}` : '',
      how: 'Option sellers bet on where NIFTY will not go: the biggest put open interest below is support, the biggest call open interest above is resistance. Fresh put writing leans up, fresh call writing leans down.', rec: '' });
    [['volume', 'Volume agent', 'traded volume'], ['news', 'News agent', 'headlines and filings'], ['gamma', 'Gamma agent', 'expiry and option speed']].forEach(([id, nm, w]) => {
      const a = fa[id] || {}; out.push({ id, name: nm, watches: w, tone: a.tone || 0, verdict: a.verdict || '—', text: (a.text || '') + (a.headline ? ` · latest: ${a.headline}` : ''), how: {
        volume: 'Compares this 5-minute volume in the NIFTY future with the usual for this time of day, and whether it trades up or down.',
        news: 'Reads every market headline and NSE filing, scores its tone and matches it to the company.',
        gamma: 'On and before expiry: how fast the at-the-money options move for a 50-point NIFTY move.' }[id], rec: '' }); });
    const O = E.d.ov || {}, oe = O.est || {}, ovv = O.view || {};
    out.push({ id: 'overnight', name: 'Overnight watch', watches: 'GIFT NIFTY, the world, your carried options', tone: oe.pct > 0.1 ? 1 : oe.pct < -0.1 ? -1 : 0,
      verdict: oe.pct != null ? `open ${sg(oe.pct)}% likely` : '—', text: ovv.likely_rs != null ? `your options ${inr(ovv.likely_rs)} at the open (${inr(ovv.low_rs)} to ${inr(ovv.high_rs)})` : (O.gift ? `GIFT ${sg(O.gift.pct)}%` : ''),
      how: 'From 15:30 to 09:15: estimates the next open from GIFT NIFTY and world markets (tested on 293 days: side right 71 in 100) and prices your carried options at it.', rec: '' });
    /* the gatekeepers of your own positions */
    const sw = (k) => (typeof sellWord === 'function' ? sellWord(k) : null), pc = E.d.pc || {}, legs = (pc.legs || []).map((l) => { const w = l.action !== 'SELL' && sw(l.key); return w ? { ...l, action: 'SELL', why: w.why } : l; });
    out.push({ id: 'coach', gk: 1, name: 'Position coach', watches: 'each option you hold', tone: legs.some((l) => l.action === 'SELL') ? -1 : legs.length ? 0 : 0,
      verdict: legs.length ? legs.map((l) => `${l.action} ${l.name}`).join(' · ') : 'nothing held', text: legs.map((l) => `${l.name}: ${l.why || ''}`).join(' | '),
      how: 'One instruction per option you hold, every 15 seconds: BUY / SELL / HOLD from its own exit and the market around it. Pushes to your phone when it changes.', rec: '' });
    const held = new Set(legs.map((l) => l.key)), xp = ((E.d.ex || {}).positions || []).filter((p) => held.has(p.key));
    out.push({ id: 'exit', gk: 1, name: 'Exit plan', watches: 'stops and targets', tone: xp.some((p) => (p.advice || {}).action === 'SELL' || sw(p.key)) ? -1 : 0,
      verdict: xp.length ? xp.map((p) => `${sw(p.key) ? 'SELL' : (p.advice || {}).action || 'HOLD'} ${String(p.name || '').replace(/^NIFTY \S+ /, '')}`).join(' · ') : 'nothing held',
      text: xp.map((p) => `${String(p.name || '').replace(/^NIFTY \S+ /, '')}: stop ₹${p.stop != null ? p.stop : '—'}${p.target ? ', target ₹' + p.target : ''}`).join(' | '),
      how: 'For an option you bought today: sell 30% below your price, when half of its best gain is gone, when NIFTY turns against it, or by 15:15. For one carried overnight: its tested stop and time stop. A SELL stays a SELL until it is sold; buying more does not reset it.', rec: '' });
    const wo = E.d.wo || {};
    out.push({ id: 'wayout', gk: 1, name: 'Way out', watches: 'positions held at a loss', tone: wo.on ? -1 : 0, verdict: wo.on ? `${inr(wo.pnl)} after charges` : 'off',
      text: wo.on ? `final call ${wo.final_day} 14:30 · worst ${inr(wo.worst)} ${wo.worst_at || ''}` : 'Starts when your options are ₹5,000 under what you paid.',
      how: 'Follows losing positions to their exit: SELL NOW as the loss shrinks to each ₹5,000 step, SELL NOW when a bounce fades, FINAL CALL the day before expiry.', rec: '' });
    const lg = E.d.lg || {}, lgOk = lg.day && lg.pnl != null;
    out.push({ id: 'loss', gk: 1, name: 'Daily loss limit', watches: 'today\'s P&L', tone: lg.stopped ? -1 : lgOk && lg.pnl < 0 ? -0.5 : lgOk ? 1 : 0,
      verdict: !lgOk ? '—' : lg.stopped ? `STOP at ${lg.stopped}` : lg.pnl >= 0 ? `${inr(lg.pnl)} today` : `${inr(lg.pnl)} of ₹${Math.round((lg.limit || 5000) / 1000)}k`,
      text: lgOk ? `${lg.day}: ${lg.stopped ? 'BUY alerts held for the rest of the day' : '₹' + Math.max(0, Math.round(lg.left || 0)).toLocaleString('en-IN') + ' left before the STOP'}` : '',
      how: 'Your ₹5,000 a day: a warning at 70%, one STOP at the limit, then every BUY alert is held back until tomorrow. Also LOCK IT and BACK NEAR COST.', rec: '' });
    return out;
  }
  function marketAgents() {
    const SW = swarmNow() || {}, N = gl.N50() || {}, sec = {}, w = {};
    (N.stocks || []).forEach((s) => { sec[s.sym] = s.sector; w[s.sym] = s.w0 || s.w; });
    const order = (N.sectors || []).map((x) => x.sector), ag = (SW.agents || []).slice();
    const st = ag.filter((a) => a.g === 'stocks').sort((a, b) => (order.indexOf(sec[a.id]) - order.indexOf(sec[b.id])) || ((w[b.id] || 0) - (w[a.id] || 0)));
    const k = (a) => parseFloat(a.id) || 0;
    return { stocks: st.map((a) => ({ ...a, w: w[a.id] || a.w || 1, sector: sec[a.id] })), future: ag.filter((a) => a.g === 'future'),
      calls: ag.filter((a) => a.g === 'calls').sort((a, b) => k(a) - k(b)), puts: ag.filter((a) => a.g === 'puts').sort((a, b) => k(a) - k(b)), SW };
  }

  /* ------------------------------------------------------------ layout */
  function layout() {
    const cv = E.cv, W = cv.clientWidth, H = Math.round(Math.min(W < 600 ? W * 1.15 : W * 0.78, 820));
    E.dpr = window.devicePixelRatio || 1; cv.width = W * E.dpr; cv.height = H * E.dpr; cv.style.height = H + 'px'; E.W = W; E.H = H;
    const m = Math.min(W, H), cx = W / 2, cy = H / 2, at = (r, a) => [cx + r * m * Math.cos(a), cy + r * m * Math.sin(a)];
    const MA = marketAgents(), AN = analysts(), nodes = [], links = [];
    const core = { id: 'core', kind: 'core', x: cx, y: cy, r: m * 0.085 }; nodes.push(core);
    const groups = [['stocks', MA.stocks], ['future', MA.future], ['calls', MA.calls], ['puts', MA.puts]], gap = 2;
    const slots = groups.reduce((a, [, xs]) => a + xs.length, 0) + gap * groups.length, step = (2 * Math.PI) / Math.max(1, slots);
    let s = 0; const hubs = {};
    groups.forEach(([g, xs]) => {
      if (!xs.length) { s += gap; return; }
      const a0 = -Math.PI / 2 + s * step, a1 = a0 + (xs.length - 1) * step, am = (a0 + a1) / 2, [hx, hy] = at(0.36, am);
      const hub = { id: 'hub:' + g, kind: 'hub', g, x: hx, y: hy, r: m * 0.03, n: xs.length }; nodes.push(hub); hubs[g] = hub;
      xs.forEach((a, i) => { const [x, y] = at(0.452, a0 + i * step); const rr = g === 'stocks' ? Math.max(2.5, Math.sqrt(a.w) * m * 0.0045) : g === 'future' ? m * 0.014 : Math.max(2.2, m * 0.0085 * (0.5 + (a.w || 0.5)));
        const n = { id: a.id, kind: 'agent', g, x, y, r: rr, a }; nodes.push(n); links.push({ a: n, b: hub, kind: 'in' }); });
      s += xs.length + gap;
    });
    AN.forEach((an, i) => { const ang = -Math.PI / 2 + (i + 0.5) * (2 * Math.PI / AN.length), [x, y] = at(0.255, ang);
      const n = { id: an.id, kind: 'analyst', x, y, r: m * 0.031, an }; nodes.push(n);
      links.push(an.gk ? { a: core, b: n, kind: 'out' } : { a: n, b: core, kind: 'in' }); });
    const nd = (id) => nodes.find((x) => x.id === id);
    Object.values(hubs).forEach((h) => { if (nd('swarm')) links.push({ a: h, b: nd('swarm'), kind: 'in' }); });
    if (hubs.stocks) ['rule', 'breadth', 'book'].forEach((id) => nd(id) && links.push({ a: hubs.stocks, b: nd(id), kind: 'in' }));
    ['calls', 'puts'].forEach((g) => hubs[g] && ['rule', 'writers'].forEach((id) => nd(id) && links.push({ a: hubs[g], b: nd(id), kind: 'in' })));
    E.nodes = nodes; E.links = links; E.SW = MA.SW;
    if (!E.nodes.find((x) => x.id === E.sel)) E.sel = 'core';
  }
  function refresh() {                                                       /* new numbers into the existing picture */
    const MA = marketAgents(), AN = Object.fromEntries(analysts().map((a) => [a.id, a])), by = {};
    [...MA.stocks, ...MA.future, ...MA.calls, ...MA.puts].forEach((a) => { by[a.id] = a; });
    let missing = 0;
    E.nodes.forEach((n) => { if (n.kind === 'agent') { const a = by[n.id]; if (a) { if (n.a && n.a.v !== a.v) n.flash = 1; n.a = { ...n.a, ...a }; } else missing++; }
      if (n.kind === 'analyst' && AN[n.id]) n.an = AN[n.id]; });
    const cnt = MA.stocks.length + MA.future.length + MA.calls.length + MA.puts.length;
    if (missing || cnt !== E.nodes.filter((n) => n.kind === 'agent').length) layout();
    E.SW = MA.SW; feed(MA, AN); side();
  }

  /* ------------------------------------------------------------ the feed: every change of mind */
  function push(cls, txt) { E.feed.unshift([ist(), cls, txt]); E.feed.length = Math.min(E.feed.length, 120); }
  function feed(MA, AN) {
    const P = E.prev, first = !P.ready, big = new Set((gl.N50() ? gl.N50().stocks : []).filter((s) => (s.w0 || s.w) >= 2.5).map((s) => s.sym));
    const C = gl.OC(), atm = C && C.atm;
    const side = (v) => (v >= 0.3 ? 1 : v <= -0.3 ? -1 : 0);
    [...MA.stocks.filter((a) => big.has(a.id)), ...MA.future, ...MA.calls, ...MA.puts].forEach((a) => {
      if (a.g !== 'stocks' && a.g !== 'future' && atm && Math.abs((parseFloat(a.id) || 0) - atm) > 100) return;
      const s = side(a.v), k = 'a:' + a.id;
      if (!first && P[k] !== undefined && P[k] !== s && s !== 0) push(s > 0 ? 'up' : 'down', `${a.id} agent → ${s > 0 ? (a.g === 'puts' ? 'put sellers / NIFTY up' : 'buyers') : (a.g === 'puts' ? 'put buyers / NIFTY down' : 'sellers')} (vote ${sg(a.v)}${a.b != null ? `, book ${sg(a.b)}` : ''})`);
      P[k] = s;
    });
    Object.entries((MA.SW || {}).groups || {}).forEach(([g, x]) => { const s = x.vote >= 0.2 ? 1 : x.vote <= -0.2 ? -1 : 0, k = 'g:' + g;
      if (!first && P[k] !== undefined && P[k] !== s) push(s > 0 ? 'up' : s < 0 ? 'down' : '', `${g} group → ${s > 0 ? 'UP' : s < 0 ? 'DOWN' : 'no side'} (${sg(x.vote)})`); P[k] = s; });
    Object.values(AN).forEach((a) => { const k = 'n:' + a.id, v = String(a.verdict || '');
      const norm = a.id === 'breadth' ? v.replace(/·.*$/, '').trim() : a.id === 'loss' || a.id === 'wayout' ? (a.tone < 0 ? 'neg' : 'ok') + (v.includes('STOP') ? 'STOP' : '') : v.replace(/[−+]?\d+(\.\d+)?%?/g, '#');
      if (!first && P[k] !== undefined && P[k] !== norm) push(a.gk ? 'gk' : a.tone > 0 ? 'up' : a.tone < 0 ? 'down' : '', `${a.name}: ${v}`);
      P[k] = norm; });
    if (first) { P.ready = true; push('', `Watching ${E.nodes.filter((n) => n.kind === 'agent').length} market agents and ${Object.keys(AN).length} analysts and gatekeepers.`); }
  }

  /* ------------------------------------------------------------ the side panel */
  function side() {
    const box = document.getElementById('eye-side'); if (!box) return;
    const n = E.nodes.find((x) => x.id === E.sel) || E.nodes[0]; if (!n) return;
    const card = document.getElementById('eye-card-p'), fd = document.getElementById('eye-feed');
    card.innerHTML = describe(n);
    fd.innerHTML = E.feed.slice(0, 60).map(([t, c, x]) => `<div class="${c}"><i>${t}</i>${x}</div>`).join('') || '<div class="mut">Changes of mind appear here as they happen.</div>';
  }
  function describe(n) {
    const L = gl.LIVE(), nf = (L && L['Nifty 50']) || null, S_ = gl.S(), mn = ((S_ && S_.macro) || {}).nifty || {};
    if (n.kind === 'core') {
      const v = window.FLW && window.FLW.verdict ? window.FLW.verdict() : null, px = nf ? nf[0] : mn.last, ch = nf ? nf[1] : mn.chg_pct;
      return `<h3>NIFTY 50 · ${px ? px.toLocaleString('en-IN', { maximumFractionDigits: 2 }) : '—'} <span class="v ${ch >= 0 ? 'up' : 'down'}">${ch != null ? sg(ch) + '%' : ''}</span></h3>` +
        `<small>The desk's one call</small><div class="v ${v && v.cls.includes('up') ? 'up' : v && v.cls.includes('down') ? 'down' : ''}">${v ? v.word : '—'}</div><div class="mut">${v ? v.short : ''}</div>` +
        `<small>How the floor works</small>The outer ring reads every order book; the groups report to the swarm coordinator; the analysts read the market as a whole; your rule makes the one call; the four gatekeepers (gold lines) guard what you hold. Tap any dot.`;
    }
    if (n.kind === 'hub') {
      const x = ((E.SW || {}).groups || {})[n.g] || {}, nm = { stocks: '50 stocks', future: 'NIFTY future', calls: 'Calls (21 strikes)', puts: 'Puts (21 strikes)' }[n.g];
      return `<h3>${nm} · group</h3><small>Group vote</small><div class="v ${x.vote >= 0 ? 'up' : 'down'}">${sg(x.vote)}</div><div class="mut">${x.up || 0} agents for UP, ${x.down || 0} for DOWN of ${x.n || 0}</div>` +
        `<small>How it decides</small>${n.g === 'calls' || n.g === 'puts' ? 'Each strike weighs more the nearer it is to NIFTY (e^(−distance/150)).' : n.g === 'stocks' ? 'Each stock weighs by its weight in NIFTY.' : 'One agent.'} The weighted average of its agents' votes goes to the swarm coordinator.`;
    }
    if (n.kind === 'analyst') {
      const a = n.an || {};
      return `<h3>${a.name}</h3><div class="mut">watches ${a.watches}</div><small>Concludes now</small><div class="v ${a.tone > 0 ? 'up' : a.tone < 0 ? 'down' : ''}">${a.verdict || '—'}</div>` +
        (a.text ? `<small>Sees</small>${a.text}` : '') + `<small>How it decides</small>${a.how || ''}` + (a.rec ? `<small>Record</small>${a.rec}` : '');
    }
    const a = n.a || {}, rec = ((E.rec || {}).agents || {})[a.id], N = gl.N50(), st = N && (N.stocks || []).find((s) => s.sym === a.id);
    let sees = '', what = '';
    const key = st ? st.key : a.g === 'future' ? (N || {}).fut_key : (() => { const C = gl.OC(), r = C && (C.rows || []).find((x) => Math.round(x.k) === parseInt(a.id, 10)); const sd = a.g === 'calls' ? 'ce' : 'pe'; return r && r[sd] && r[sd].key; })();
    const b = window.bookOf ? window.bookOf(key) : null;
    if (b) sees = `price ${b.px.toLocaleString('en-IN')}${b.chg != null ? ` (${sg(b.chg)}% today)` : ''} · waiting to buy ${b.tbq.toLocaleString('en-IN')}, to sell ${b.tsq.toLocaleString('en-IN')}${b.atp ? ` · ${b.vwap > 0 ? 'above' : 'below'} VWAP ${b.atp.toFixed(2)}` : ''}`;
    else if (st) sees = `price ${st.px} (${sg(st.chg)}% today, ${sg(st.pts, 1)} NIFTY pts)${a.b != null ? ` · order book ${sg(a.b)}` : ''}`;
    else if (a.b != null) sees = `order book ${sg(a.b)} (best five bids against offers)`;
    if (a.g === 'stocks') what = `${st ? st.name : a.id}'s whole order book and its price, ${st ? `${(st.w0 || st.w).toFixed(2)}% of NIFTY, ${st.sector}` : ''}`;
    else if (a.g === 'future') what = 'the NIFTY future\'s whole order book and its price';
    else what = `NIFTY ${a.id} ${a.g === 'calls' ? 'call' : 'put'}: its best five bids and offers and its price`;
    const word = a.v >= 0.3 ? (a.g === 'puts' ? 'DOWN: put buyers piling in' : 'UP: buyers ahead / rising') : a.v <= -0.3 ? (a.g === 'puts' ? 'UP: puts being sold' : 'DOWN: sellers ahead / falling') : 'no strong view';
    return `<h3>${a.id} agent</h3><div class="mut">watches ${what}</div>` + (sees ? `<small>Sees${b ? ' (live)' : ''}</small>${sees}` : '') +
      `<small>Concludes</small><div class="v ${a.v >= 0 ? 'up' : 'down'}">vote ${sg(a.v)} · ${a.g === 'puts' && Math.abs(a.v) >= 0.3 ? (a.v <= -0.3 ? 'DOWN' : 'UP') : word}</div>` +
      `<small>How it decides</small>Half its order book ((buy − sell) / (buy + sell)), half its price over the last 5 minutes${a.g === 'puts' ? ', turned around: a put whose buyers pile in votes NIFTY DOWN' : ''}. ±0.3 is a view.` +
      `<small>Record</small>${rec && rec[0] ? `${rec[0]} calls since ${(E.rec || {}).since}: ${Math.round(rec[1] / rec[0] * 1000) / 10}% right, ${sg(rec[2], 1)} NIFTY pts in its calls' direction` : 'not enough scored calls yet'}`;
  }

  /* ------------------------------------------------------------ drawing */
  function draw(ts) {
    E.raf = 0; if (!E.shown) return;
    const cv = E.cv, x = cv.getContext('2d'), dt = Math.min(0.1, (ts - (E.last || ts)) / 1000); E.last = ts;
    x.setTransform(E.dpr, 0, 0, E.dpr, 0, 0); x.clearRect(0, 0, E.W, E.H);
    const m = Math.min(E.W, E.H), cx = E.W / 2, cy = E.H / 2;
    x.strokeStyle = 'rgba(79,140,255,.10)'; x.lineWidth = 1; [0.255, 0.36, 0.452].forEach((r) => { x.beginPath(); x.arc(cx, cy, r * m, 0, 7); x.stroke(); });
    E.links.forEach((l) => {
      const v = l.a.kind === 'agent' ? (l.a.a || {}).v : l.a.kind === 'hub' ? (((E.SW || {}).groups || {})[l.a.g] || {}).vote : null;
      const gk = l.kind === 'out', strong = v != null && Math.abs(v) >= 0.3;
      x.strokeStyle = gk ? 'rgba(255,210,122,.35)' : l.a.kind === 'agent' ? col(v, strong ? 0.35 : 0.08) : col(v, 0.3); x.lineWidth = gk ? 1.4 : l.a.kind === 'agent' ? 0.7 : 1.3;
      x.beginPath(); x.moveTo(l.a.x, l.a.y); x.lineTo(l.b.x, l.b.y); x.stroke();
      const rate = gk ? 0.5 : l.a.kind === 'agent' ? (strong ? 0.25 + Math.abs(v) : 0) : 0.6 + Math.abs(v || 0);   /* data travelling toward the centre */
      l.t = (l.t || Math.random()) + dt * rate * 0.5; if (l.t > 1) l.t -= 1;
      if (rate > 0) { const px = l.a.x + (l.b.x - l.a.x) * l.t, py = l.a.y + (l.b.y - l.a.y) * l.t; x.fillStyle = gk ? A : col(v, 1); x.beginPath(); x.arc(px, py, l.a.kind === 'agent' ? 1.6 : 2.4, 0, 7); x.fill(); }
    });
    const font = (s, w = 600) => `${w} ${s}px ui-monospace, Menlo, Consolas, monospace`, placed = [];
    const room = (lx, ly, w) => { if (placed.some((p) => Math.abs(p[0] - lx) < (p[2] + w) / 2 + 10 && Math.abs(p[1] - ly) < 12)) return false; placed.push([lx, ly, w]); return true; };
    E.nodes.forEach((n) => {
      const sel = n.id === E.sel;
      if (n.kind === 'agent') {
        const v = (n.a || {}).v; x.fillStyle = col(v, 1); x.beginPath(); x.arc(n.x, n.y, n.r, 0, 7); x.fill();
        if (n.flash) { x.strokeStyle = `rgba(255,255,255,${n.flash})`; x.lineWidth = 1.5; x.beginPath(); x.arc(n.x, n.y, n.r + 3 * (1 - n.flash) + 1, 0, 7); x.stroke(); n.flash = Math.max(0, n.flash - dt * 1.5); }
        if (sel) { x.strokeStyle = FG; x.lineWidth = 2; x.beginPath(); x.arc(n.x, n.y, n.r + 3, 0, 7); x.stroke(); }
        if (n.g === 'stocks' && (n.a.w || 0) >= 2.5 && m > 500) { const ang = Math.atan2(n.y - cy, n.x - cx), lx = cx + Math.cos(ang) * (0.452 * m + n.r + 7), ly = cy + Math.sin(ang) * (0.452 * m + n.r + 7);
          x.font = font(9.5); const tw = x.measureText(n.id).width, al = Math.cos(ang) > 0.2 ? 'left' : Math.cos(ang) < -0.2 ? 'right' : 'center', mx = al === 'left' ? lx + tw / 2 : al === 'right' ? lx - tw / 2 : lx;
          if (room(mx, ly, tw)) { x.fillStyle = M; x.textAlign = al; x.textBaseline = 'middle'; x.fillText(n.id, lx, ly); } }
      } else if (n.kind === 'hub') {
        const v = (((E.SW || {}).groups || {})[n.g] || {}).vote; x.fillStyle = '#0d1a33'; x.strokeStyle = col(v, 1); x.lineWidth = sel ? 3 : 2; x.beginPath(); x.arc(n.x, n.y, n.r, 0, 7); x.fill(); x.stroke();
        x.fillStyle = FG; x.font = font(m > 500 ? 10 : 8.5, 700); x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText({ stocks: '50 STK', future: 'FUT', calls: 'CALLS', puts: 'PUTS' }[n.g], n.x, n.y - (m > 500 ? 5 : 4));
        x.fillStyle = col(v, 1); x.font = font(m > 500 ? 10 : 8.5, 800); x.fillText(sg(v), n.x, n.y + (m > 500 ? 7 : 5));
      } else if (n.kind === 'analyst') {
        const a = n.an || {}, c = a.gk ? A : toneCol(a.tone); x.fillStyle = '#0d1a33'; x.strokeStyle = c; x.lineWidth = sel ? 3 : 1.8;
        x.beginPath(); x.arc(n.x, n.y, n.r, 0, 7); x.fill(); x.stroke();
        x.fillStyle = c; x.globalAlpha = 0.18 + 0.12 * Math.sin(ts / 400 + n.x); x.beginPath(); x.arc(n.x, n.y, n.r, 0, 7); x.fill(); x.globalAlpha = 1;
        const short = { swarm: 'SWARM', rule: 'RULE', book: 'BOOKS', breadth: 'BREADTH', writers: 'WRITERS', volume: 'VOLUME', news: 'NEWS', gamma: 'GAMMA', overnight: 'NIGHT', coach: 'COACH', exit: 'EXIT', wayout: 'WAY OUT', loss: 'LIMIT' }[n.id] || n.id;
        x.fillStyle = FG; x.font = font(m > 500 ? 9.5 : 7.5, 700); x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(short, n.x, n.y);
        if (m > 560) { x.font = font(9); let vt = String(a.verdict || ''); if (vt.length > 15) vt = vt.slice(0, 14) + '…'; const tw = x.measureText(vt).width;
          const vy = [n.y + n.r + 9, n.y - n.r - 9].find((yy) => room(n.x, yy, tw)); if (vy != null) { x.fillStyle = c; x.fillText(vt, n.x, vy); } }
      } else {
        const L = gl.LIVE(), nf = L && L['Nifty 50'], S_ = gl.S(), mn = ((S_ && S_.macro) || {}).nifty || {}, px = nf ? nf[0] : mn.last, ch = nf ? nf[1] : mn.chg_pct;
        const v = window.FLW && window.FLW.verdict ? window.FLW.verdict() : null, cc = v && v.cls.includes('up') ? G : v && v.cls.includes('down') ? R : B;
        const gr = x.createRadialGradient(n.x, n.y, n.r * 0.2, n.x, n.y, n.r * 1.6); gr.addColorStop(0, 'rgba(79,140,255,.35)'); gr.addColorStop(1, 'rgba(79,140,255,0)');
        x.fillStyle = gr; x.beginPath(); x.arc(n.x, n.y, n.r * 1.6, 0, 7); x.fill();
        x.fillStyle = '#0b1630'; x.strokeStyle = cc; x.lineWidth = sel ? 3.5 : 2.5; x.beginPath(); x.arc(n.x, n.y, n.r, 0, 7); x.fill(); x.stroke();
        x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillStyle = M; x.font = font(m > 500 ? 10 : 8); x.fillText('NIFTY', n.x, n.y - n.r * 0.45);
        x.fillStyle = FG; x.font = font(m > 500 ? 15 : 11, 800); x.fillText(px ? Math.round(px).toLocaleString('en-IN') : '—', n.x, n.y - n.r * 0.05);
        x.fillStyle = ch >= 0 ? G : R; x.font = font(m > 500 ? 11 : 8.5, 700); x.fillText(ch != null ? sg(ch) + '%' : '', n.x, n.y + n.r * 0.3);
        x.fillStyle = cc; x.font = font(m > 500 ? 9 : 7, 800); x.fillText(v ? v.word.slice(0, 16) : '', n.x, n.y + n.r * 0.62);
      }
    });
    E.raf = requestAnimationFrame(draw);
  }
  function pick(ev) {
    const r = E.cv.getBoundingClientRect(), px = ev.clientX - r.left, py = ev.clientY - r.top;
    let best = null, bd = 1e9;
    E.nodes.forEach((n) => { const d = Math.hypot(n.x - px, n.y - py) - n.r; if (d < bd) { bd = d; best = n; } });
    if (best && bd < 14) { E.sel = best.id; side(); }
  }
  function mount() {
    const box = document.getElementById('eye'); if (!box || box.dataset.on) return;
    box.dataset.on = 1;
    box.innerHTML = `<div><canvas class="eye-cv" id="eye-cv"></canvas><div class="eye-lg"><span style="--c:${G}">buyers / rising</span><span style="--c:${R}">sellers / falling</span><span style="--c:#788cb0">no view</span>` +
      `<span style="--c:${A}">gatekeepers of your positions</span><span style="--c:${B}">analyst, neutral</span><span style="--c:#fff">ring = it just changed its mind</span></div>` +
      `<details class="eye-how"><summary>How to read this</summary><p>Outer ring, clockwise from the top: the 50 NIFTY stocks by sector (bigger dot = more weight), the NIFTY future, then the calls and the puts from the lowest strike to the highest. ` +
      `Each is one agent watching one order book. Their dots move along the lines to their group, the groups to the swarm coordinator, and the analysts to NIFTY in the centre. ` +
      `Gold lines go out from the centre to the four gatekeepers that guard what you hold. The record of each agent is scored against NIFTY 15 minutes later; none of these readings is proven yet, and only your rule makes BUY calls.</p></details></div>` +
      `<div class="eye-side" id="eye-side"><div class="eye-p" id="eye-card-p"></div><div class="eye-p"><small style="margin-top:0">Feed · changes of mind</small><div class="eye-f" id="eye-feed"></div></div></div>`;
    E.cv = document.getElementById('eye-cv');
    E.cv.addEventListener('click', pick);
    window.addEventListener('resize', () => { if (E.shown) { layout(); } });
  }
  async function show() {
    mount(); E.shown = true;
    if (!E.nodes.length) layout();
    if (Date.now() - E.at > 15000) { await load(); layout(); }
    refresh(); note();
    if (!E.raf) E.raf = requestAnimationFrame(draw);
  }
  function note() { const el = document.getElementById('eye-note'), sw = gl.SWD() || E.d.sw || {}, at = String(sw.at || ''); if (el && window.liveBadge) el.innerHTML = window.liveBadge((sw.day && sw.day !== new Date(Date.now() + 330 * 60000).toISOString().slice(0, 10) ? sw.day + ' ' : '') + (at.slice(11, 19) || at)); }
  function tick() { if (!E.shown) return; refresh(); note(); }
  setInterval(async () => {
    const sec = document.getElementById('t-eye'); E.shown = !!(sec && !sec.hidden);
    if (!E.shown) { if (E.raf) { cancelAnimationFrame(E.raf); E.raf = 0; } return; }
    if (Date.now() - E.at > 15000) { await load(); refresh(); note(); }
    else if (!live()) { refresh(); note(); }
    if (!E.raf) E.raf = requestAnimationFrame(draw);
  }, 3000);
  window.EYE = { show, tick, _E: E };
})();

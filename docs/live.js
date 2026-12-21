/*! live.js · Balaji Trading Desk · every panel on live ticks (21 Dec 2026).
 * Your device's own Upstox feed (⚡ Live prices on this device) already streams NIFTY and the option chain every second. This file adds
 * the 50 NIFTY stocks and the NIFTY future to the same feed in full mode (price, the best five bids and offers, total buy and sell
 * quantity, VWAP, day high and low) and works out again, every second, what the engine publishes once a minute: each stock's move and
 * NIFTY points, the sectors, the 50 order books, the option writers' map and the swarm's 93 votes. Without the device feed the panels
 * show the engine's last published numbers and say how old they are (GitHub serves those about once a minute).
 * Reads globals from index.html (WS, WSfull, FULL, LIVE, liveAt, OC, ocSide) and brain.js (N50, OB50, SWD, n50Load). Display only.
 */
(function () {
  'use strict';
  if (typeof window === 'undefined') return;
  const H = {}, KEEP_MS = 7 * 60000, MOVE = { stocks: 0.0015, future: 0.0015, calls: 0.03, puts: 0.03 };   // the swarm's own scales (backend/swarm.py)
  const GL = {                                                                                        // globals of the other scripts, read when needed
    FULL: () => (typeof FULL !== 'undefined' ? FULL : undefined), WS: () => (typeof WS !== 'undefined' ? WS : undefined),
    WSfull: () => (typeof WSfull !== 'undefined' ? WSfull : undefined), liveAt: () => (typeof liveAt !== 'undefined' ? liveAt : 0),
    N50: () => (window.B50 ? window.B50.N50 : undefined), OC: () => (typeof OC !== 'undefined' ? OC : undefined),
    LIVE: () => (typeof LIVE !== 'undefined' ? LIVE : undefined), ocSide: () => (typeof ocSide !== 'undefined' ? ocSide : undefined) };
  const g = (n) => GL[n]();
  const r2 = (x) => Math.round(x * 100) / 100, r3 = (x) => Math.round(x * 1000) / 1000;
  const imb = (a, b) => { a = +a || 0; b = +b || 0; return a + b > 0 ? (a - b) / (a + b) : null; };
  const full = (k) => { const F = g('FULL'); return k && F ? F[k] : null; };

  function on() { const ws = g('WS'), at = g('liveAt'); return !!(ws && ws.readyState === 1 && at && Date.now() - at < 5000); }
  function keys() {
    const D = g('N50'), k = [];
    ((D && D.stocks) || []).forEach((s) => s.key && k.push(s.key));
    if (D && D.fut_key) k.push(D.fut_key);
    return k;
  }
  function subscribe() {
    const ws = g('WS'), done = g('WSfull');
    if (!ws || ws.readyState !== 1 || !done) return;
    const add = keys().filter((k) => !done.has(k));
    if (!add.length) return;
    ws.send(new TextEncoder().encode(JSON.stringify({ guid: 'n' + Date.now(), method: 'sub', data: { mode: 'full', instrumentKeys: add } })));
    add.forEach((k) => done.add(k));
  }
  function remember() {                                                        // a price every 5 seconds per instrument, for the 5-minute move
    const F = g('FULL'); if (!F) return;
    const t = Date.now();
    Object.entries(F).forEach(([k, f]) => {
      if (!f || !f.ltp) return;
      const h = H[k] || (H[k] = []);
      if (!h.length || t - h[h.length - 1][0] >= 5000) h.push([t, f.ltp]);
      while (h.length && t - h[0][0] > KEEP_MS) h.shift();
    });
  }
  function past5(k) { const h = H[k]; if (!h || !h.length) return null; const t = Date.now() - 5 * 60000; let p = null; for (const x of h) { if (x[0] <= t) p = x[1]; else break; } return p; }

  /* The 50 stocks, recomputed from the ticks (same arithmetic as backend/nifty50.py) */
  function n50Live(D) {
    if (!D || !D.stocks || !on()) return D;
    const prev = +D.nifty_prev || null; let n = 0;
    const st = D.stocks.map((s) => {
      const f = full(s.key); if (!f || !f.ltp || !f.cp) return s;
      n++;
      const chg = (f.ltp / f.cp - 1) * 100;
      return { ...s, px: f.ltp, chg: r2(chg), pts: prev && s.w0 ? Math.round(s.w0 / 100 * chg / 100 * prev * 10) / 10 : s.pts, hi: f.hi || Math.max(s.hi || 0, f.ltp),
        lo: f.lo || Math.min(s.lo || 1e12, f.ltp), vol: f.vtt || s.vol, live: 1 };
    });
    if (n < 10) return D;
    const up = st.filter((s) => s.chg > 0.05).length, dn = st.filter((s) => s.chg < -0.05).length, W = st.reduce((a, s) => a + (+s.w || 0), 0) || 100;
    const wchg = r2(st.reduce((a, s) => a + s.w * s.chg, 0) / W), pts = Math.round(st.reduce((a, s) => a + (s.pts || 0), 0) * 10) / 10;
    const mood = up >= 35 ? 'Broad rally: most stocks are rising' : up >= 30 ? 'Most stocks rising' : dn >= 35 ? 'Broad sell-off: most stocks are falling' : dn >= 30 ? 'Most stocks falling' : 'Mixed: no clear majority';
    const narrow = wchg > 0.15 && up < 25 ? `NIFTY is up on a few heavyweights while only ${up} of ${st.length} stocks rise: a narrow move, easier to reverse.` :
      wchg < -0.15 && dn < 25 ? `NIFTY is down on a few heavyweights while only ${dn} of ${st.length} stocks fall: a narrow move, easier to reverse.` : '';
    const lead = st.slice().sort((a, b) => (b.pts || 0) - (a.pts || 0));
    const sec = {};
    st.forEach((s) => { const x = sec[s.sector] || (sec[s.sector] = { sector: s.sector, w: 0, pts: 0, up: 0, n: 0, wc: 0 }); x.w += s.w; x.pts += s.pts || 0; x.up += s.chg > 0.05 ? 1 : 0; x.n++; x.wc += s.w * s.chg; });
    const sectors = (D.sectors || []).map((x) => { const y = sec[x.sector]; return y ? { ...x, pts: Math.round(y.pts * 10) / 10, up: y.up, n: y.n, chg: y.w ? r2(y.wc / y.w) : 0 } : x; });
    return { ...D, stocks: st, sectors, live: n, at: new Date(Date.now() + 330 * 60000).toISOString().slice(11, 19),
      summary: { ...D.summary, up, down: dn, flat: st.length - up - dn, seen: st.length, weighted_chg: wchg, pts, mood, narrow,
        leaders: lead.slice(0, 5).map((s) => s.sym), laggards: lead.slice().reverse().slice(0, 5).map((s) => s.sym) } };
  }

  /* One stock's order book from the ticks: whole book, best five, VWAP side */
  function bookOf(key) {
    const f = full(key); if (!f || !f.ltp) return null;
    const b5 = (f.b || []).reduce((a, x) => a + x[0], 0), a5 = (f.a || []).reduce((a, x) => a + x[0], 0);
    return { px: f.ltp, chg: f.cp ? r2((f.ltp / f.cp - 1) * 100) : null, book: f.tbq || f.tsq ? r3(imb(f.tbq, f.tsq)) : null, top5: r3(imb(b5, a5)),
      vwap: f.atp ? (f.ltp > f.atp ? 1 : f.ltp < f.atp ? -1 : 0) : null, atp: f.atp || null, tbq: f.tbq || 0, tsq: f.tsq || 0, bids: f.b || [], asks: f.a || [] };
  }
  /* All 50 order books, weighted (backend/order_books.py read50) */
  function ob50Live(OB, D) {
    if (!on() || !D || !D.stocks) return OB;
    const prev = +D.nifty_prev || null, st = [];
    D.stocks.forEach((s) => { const b = bookOf(s.key); if (!b || b.chg == null) return; const w = s.w0 || s.w;
      st.push({ sym: s.sym, w, chg: b.chg, pts: prev ? Math.round(w / 100 * b.chg / 100 * prev * 10) / 10 : null, book: b.book, top5: b.top5, vwap: b.vwap || 0 }); });
    if (st.length < 40) return OB;
    const W = st.reduce((a, x) => a + x.w, 0), wavg = (k) => { const xs = st.filter((x) => x[k] != null); const s = xs.reduce((a, x) => a + x.w, 0); return s ? r3(xs.reduce((a, x) => a + x.w * x[k], 0) / s) : null; };
    const share = (f) => r3(st.filter(f).reduce((a, x) => a + x.w, 0) / W);
    return { n: st.length, book: wavg('book'), top5: wavg('top5'), buy_w: share((x) => (x.book || 0) > 0), up_w: share((x) => x.chg > 0), vwap_w: share((x) => x.vwap > 0),
      pts_up: Math.round(st.reduce((a, x) => a + Math.max(0, x.pts || 0), 0) * 10) / 10, pts_down: Math.round(st.reduce((a, x) => a + Math.min(0, x.pts || 0), 0) * 10) / 10,
      stocks: st.sort((a, b) => b.w - a.w), live: true };
  }
  /* The option chain with every strike's live price, depth, volume and open-interest change */
  function ocLiveChain(C) {
    const side = g('ocSide'), L = g('LIVE');
    if (!C || !C.rows || !on() || typeof side !== 'function') return C;
    const sp = L && L['Nifty 50'] && L['Nifty 50'][0];
    return { ...C, spot: sp || C.spot, rows: C.rows.map((r) => ({ ...r, ce: r.ce ? side(r.ce) : r.ce, pe: r.pe ? side(r.pe) : r.pe })), live: true };
  }
  /* The swarm's 93 votes from the ticks (backend/swarm.py vote(): half the order book, half the 5-minute move, turned toward NIFTY) */
  function swarmLive(SW) {
    if (!on()) return SW;
    SW = SW || {};
    const D = g('N50'), C = g('OC'), L = g('LIVE'), out = [];
    const vote = (id, grp, key, w, book, sign) => {
      const f = full(key); if (!f || !f.ltp) return;
      const p = past5(key), parts = [];
      if (book != null) parts.push(book);
      if (p) parts.push(Math.tanh((f.ltp / p - 1) / MOVE[grp]));
      if (!parts.length) return;
      out.push({ id, g: grp, w, v: r3(sign * parts.reduce((a, x) => a + x, 0) / parts.length), b: book != null ? r3(book) : null, live: 1 });
    };
    ((D && D.stocks) || []).forEach((s) => { const f = full(s.key); if (f) vote(s.sym, 'stocks', s.key, s.w0 || s.w, imb(f.tbq, f.tsq), 1); });
    if (D && D.fut_key) { const f = full(D.fut_key); if (f) vote('NIFTY FUT', 'future', D.fut_key, 1, imb(f.tbq, f.tsq), 1); }
    const sp = (L && L['Nifty 50'] && L['Nifty 50'][0]) || (C && C.spot);
    ((C && C.rows) || []).forEach((r) => {
      const prox = sp ? Math.exp(-Math.abs(r.k - sp) / 150) : 1;
      [['ce', 'calls', 1], ['pe', 'puts', -1]].forEach(([s, grp, sign]) => { const k = r[s] && r[s].key, f = full(k); if (!f) return;
        vote(`${Math.round(r.k)} ${s.toUpperCase()}`, grp, k, prox, imb((f.b || []).reduce((a, x) => a + x[0], 0), (f.a || []).reduce((a, x) => a + x[0], 0)), sign); });
    });
    if (out.length < 30) return SW.agents ? SW : null;
    const Wg = SW.weights || { stocks: 0.4, future: 0.2, calls: 0.2, puts: 0.2 }, groups = {};
    Object.keys(Wg).forEach((k) => { const xs = out.filter((a) => a.g === k), sw = xs.reduce((a, x) => a + x.w, 0); if (!xs.length || !sw) return;
      groups[k] = { vote: r3(xs.reduce((a, x) => a + x.w * x.v, 0) / sw), n: xs.length, up: xs.filter((x) => x.v >= 0.3).length, down: xs.filter((x) => x.v <= -0.3).length }; });
    const tw = Object.keys(groups).reduce((a, k) => a + Wg[k], 0), cons = tw ? r3(Object.keys(groups).reduce((a, k) => a + Wg[k] * groups[k].vote, 0) / tw) : null;
    return { ...SW, agents: out, groups, consensus: cons, side: cons == null ? null : cons >= 0.2 ? 'UP' : cons <= -0.2 ? 'DOWN' : 'NO SIDE', n_agents: out.length, live: true };
  }
  /* Freshness, said plainly on every panel */
  function badge(pubAt) {
    if (on()) { const a = (Date.now() - g('liveAt')) / 1000; return `<span class="lvb on" title="Prices from your device's own Upstox feed: every tick, redrawn every second.">● LIVE ticks · ${a < 1 ? 'now' : a.toFixed(0) + ' s'}</span>`; }
    const hint = (typeof localStorage !== 'undefined' && localStorage.getItem('uptok')) ? 'the live feed is reconnecting' : 'turn on ⚡ Live prices on this device for every tick';
    return `<span class="lvb" title="The engine publishes these about once a minute; ${hint}.">published ${pubAt || '—'}${pubAt ? ' IST' : ''} · ${hint}</span>`;
  }
  const css = document.createElement('style');
  css.textContent = `.lvb{display:inline-block;font:700 10.5px var(--mono,monospace);letter-spacing:.4px;padding:2px 8px;border-radius:999px;border:1px solid #2c3b58;color:#9fb0cc;margin-left:6px;vertical-align:middle;text-transform:none}
.lvb.on{color:#04140d;background:#2de3a5;border-color:#2de3a5;animation:lvbp 1.2s ease-in-out infinite}@keyframes lvbp{50%{box-shadow:0 0 10px rgba(45,227,165,.6)}}
.n50-dp{margin-top:8px;display:grid;grid-template-columns:1fr 1fr;gap:6px;font:11.5px var(--mono,monospace)}.n50-dp table{width:100%;border-collapse:collapse}.n50-dp td{padding:1px 4px;text-align:right}
.n50-dp .bq{color:#8ff0bf}.n50-dp .aq{color:#ffb3bf}.n50-dp small{grid-column:1/-1;color:var(--mut);font-size:10.5px}.n50-dp .bar{height:5px;background:#1b2438;border-radius:3px;overflow:hidden;grid-column:1/-1}.n50-dp .bar i{display:block;height:100%;background:#2de3a5}`;
  document.head.appendChild(css);

  Object.assign(window, { liveOn: on, n50Live, ob50Live, bookOf, ocLiveChain, swarmLive, liveBadge: badge });
  let n50asked = 0;
  setInterval(() => {
    subscribe(); remember();
    const hid = (id) => { const el = document.getElementById(id); return !el || el.hidden; };
    if (!g('N50') && Date.now() - n50asked > 60000 && typeof window.n50Load === 'function') { n50asked = Date.now(); window.n50Load(); }
    if (!on()) return;
    try { if (!hid('t-n50') && typeof window.n50Draw === 'function') window.n50Draw(); } catch (e) { }
    try { if (!hid('t-oc') && typeof window.wmDraw === 'function') window.wmDraw(); } catch (e) { }
    try { if (!hid('t-co') && typeof window.BOOKS_DRAW === 'function') window.BOOKS_DRAW(); } catch (e) { }
    try { if (!hid('t-eye') && window.EYE) window.EYE.tick(); } catch (e) { }
  }, 1000);
})();

/* Desk TV · The ten heaviest NIFTY stocks: are buyers or sellers in control? Their order books, recorded every minute, and the expiry-day
   gamma watch (paper only). Reads order_books.json, written once a minute by backend/order_books.py in the engine.
   A suggestion screen only: nothing here places an order, and no desk buys on the watch. */
(() => {
  if (typeof document === 'undefined') return;
  const css = `
.ob{padding:12px 16px;border-bottom:1px solid #1a2a48;background:rgba(6,14,28,.55)}
.ob-top{display:flex;gap:10px;align-items:center;flex-wrap:wrap;justify-content:space-between}.ob-at{font-size:11.5px;color:var(--mut)}
.ob-h{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:6px 0 6px}
.ob-b{font:800 15px var(--mono,monospace);letter-spacing:1px;padding:5px 12px;border-radius:9px;border:1px solid #2c3b58;color:#cbd6ea;background:rgba(13,26,51,.8)}
.ob-b.up{color:#04140d;background:#2de3a5;border-color:#2de3a5}.ob-b.down{color:#fff;background:#ff5f75;border-color:#ff5f75}.ob-b.old{opacity:.6}
.ob-why{font-size:12.5px;color:#d6e0f2;line-height:1.5;flex:1;min-width:220px}
.ob-g{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:9px}
.ob-g>div{background:rgba(13,26,51,.75);border:1px solid #1d2f52;border-radius:10px;padding:8px 10px;min-width:0}
.ob-g small{display:block;font-size:10.5px;letter-spacing:.8px;text-transform:uppercase;color:var(--mut);margin-bottom:4px}
.ob-tb{width:100%;border-collapse:collapse;font:11.5px var(--mono,monospace);color:#cbd6ea}.ob-tb th{font-weight:600;color:var(--mut);text-align:right;padding:2px 4px;font-size:10.5px}
.ob-tb th:first-child,.ob-tb td:first-child{text-align:left}.ob-tb td{text-align:right;padding:2px 4px;border-top:1px solid rgba(29,47,82,.6);white-space:nowrap}
.ob-tb .u{color:#8ff0bf}.ob-tb .d{color:#ffb3bf}.ob-tw{overflow-x:auto}
.ob-t{font-size:12px;color:#b8c7e0;line-height:1.5}.ob-t b{color:#e8eef9}
.ob-sp{width:100%;height:54px;display:block;margin:4px 0}
.ob-tk{font-size:12px;color:#d6e0f2;line-height:1.5;padding:5px 0;border-top:1px solid rgba(29,47,82,.6)}.ob-tk:first-of-type{border-top:0}
.ob-foot{font-size:11px;color:var(--dim);margin-top:7px;line-height:1.5}
.af{display:flex;gap:8px;align-items:stretch;flex-wrap:wrap;margin:8px 0 10px}
.af-lv{font:800 12px var(--mono,monospace);letter-spacing:1.2px;padding:6px 10px;border-radius:9px;border:1px solid #2c3b58;color:#9fb0cc;display:flex;align-items:center;gap:6px}
.af-lv.hot{color:#1a1200;background:#ffd27a;border-color:#ffd27a;box-shadow:0 0 14px rgba(255,210,122,.45);animation:afp 1.6s ease-in-out infinite}
@keyframes afp{50%{box-shadow:0 0 4px rgba(255,210,122,.2)}}
.af-a{flex:1 1 120px;min-width:110px;background:rgba(13,26,51,.75);border:1px solid #1d2f52;border-radius:9px;padding:5px 9px}
.af-a small{display:block;font-size:9.5px;letter-spacing:.8px;text-transform:uppercase;color:var(--mut)}.af-a b{font:700 12.5px var(--mono,monospace);color:#dbe4f5}
.af-a.up{border-color:#1f6b4a}.af-a.up b{color:#2de3a5}.af-a.down{border-color:#6b2433}.af-a.down b{color:#ff5f75}.af-a .ob-note{font-size:11px;color:#9fb0cc;margin-top:3px}
.af-p{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 8px}.af-p span{font:700 11.5px var(--mono,monospace);padding:5px 9px;border-radius:8px;border:1px solid #1d2f52;background:#0d1a33;color:#dbe4f5}
.af-p span.sell{background:#4a1220;border-color:#ff5f75;color:#ffd0d8;animation:afp 1.2s ease-in-out infinite}.af-p span.hold{border-color:#1f6b4a}.af-p span.near{border-color:#ffd27a;color:#ffe7ae}
.af-p span i{font-style:normal;font-weight:500;color:#9fb0cc;margin-left:6px}@keyframes afp{50%{box-shadow:0 0 0 3px rgba(255,95,117,.25)}}
.af-s{display:flex;gap:5px;flex-wrap:wrap;margin:-2px 0 8px}.af-s span{font:600 10.5px var(--mono,monospace);padding:2px 7px;border-radius:6px;background:#0d1a33;border:1px solid #1d2f52;color:#9fb0cc}
.af-s span.up{color:#8ff0bf;border-color:#1f6b4a}.af-s span.down{color:#ffb3bf;border-color:#6b2433}
.af-x{font-size:12.5px;color:#1a1200;background:#ffd27a;border-radius:8px;padding:6px 10px;margin:0 0 8px;font-weight:600}
@media(max-width:640px){.ob-tb{font-size:10.5px}.ob-tb td,.ob-tb th{padding:2px 2px}}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const pct = (v) => (v == null ? '—' : Math.round(100 * v) + '%'), sg = (v, d = 2) => (v == null ? '—' : (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(d));
  const rs = (v) => (v == null ? '—' : (v < 0 ? '−₹' : '₹') + Math.abs(Math.round(v)).toLocaleString('en-IN'));
  const ist = () => { const d = new Date(Date.now() + 5.5 * 3600e3); return { day: d.toISOString().slice(0, 10), hm: d.toISOString().slice(11, 16), wd: d.getUTCDay() }; };
  const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' '), dmy = (d) => (String(d || '').length >= 10 ? +String(d).slice(8, 10) + ' ' + MON[+String(d).slice(5, 7) - 1] : '');
  const B = { d: null, key: '' };

  function spark(log) {
    const pts = (log || []).filter((r) => r.up_w != null);
    const sv = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); sv.setAttribute('viewBox', '0 0 375 54'); sv.setAttribute('preserveAspectRatio', 'none'); sv.setAttribute('class', 'ob-sp');
    if (pts.length < 2) return sv;
    const x = (t) => { const [h, m] = t.split(':').map(Number); return Math.max(0, Math.min(375, h * 60 + m - 555)); };
    const line = (k, col) => { const p = document.createElementNS(sv.namespaceURI, 'polyline'); p.setAttribute('points', pts.map((r) => `${x(r.t)},${(52 - 50 * (r[k] || 0)).toFixed(1)}`).join(' ')); p.setAttribute('fill', 'none'); p.setAttribute('stroke', col); p.setAttribute('stroke-width', '1.6'); sv.append(p); };
    const mid = document.createElementNS(sv.namespaceURI, 'line'); [['x1', 0], ['x2', 375], ['y1', 22], ['y2', 22]].forEach(([a, v]) => mid.setAttribute(a, v)); mid.setAttribute('stroke', '#2a3d60'); mid.setAttribute('stroke-dasharray', '3 3'); sv.append(mid);
    const w1 = document.createElementNS(sv.namespaceURI, 'rect'); w1.setAttribute('x', 165); w1.setAttribute('width', 120); w1.setAttribute('y', 0); w1.setAttribute('height', 54); w1.setAttribute('fill', 'rgba(255,210,122,.07)'); sv.append(w1);
    line('up_w', '#2de3a5'); line('down_w', '#ff5f75');
    return sv;
  }

  function watchBox(W, S) {
    const box = el('div', '');
    box.append(el('small', '', 'Expiry gamma watch · paper only, being tested'));
    if (!W || !W.next_expiry) { box.append(el('div', 'ob-t', 'Starts with the engine\'s first minute on a market day.')); return box; }
    const tks = Object.values(W.tickets || {});
    const wait = Object.values(W.waiting || {}).join(' · ');
    box.append(el('div', 'ob-t' + (W.expiry_today ? '' : ' ob-note'), W.expiry_today ? (wait ? wait + (tks.length ? '' : '.') : 'Both plays noted: followed to 15:15.') : `Next expiry ${dmy(W.next_expiry)}: from 12:00 the first time the ten heaviest show buyers or sellers in control (checked every 5 minutes) it notes 1 lot of the cheap option (out of the money, ₹10 or less) and the at-the-money option on that side, and follows them to 15:15. A second note is made for a strong signal between 12:30 and 13:00.`));
    tks.forEach((t) => {
      const d = el('div', 'ob-tk');
      d.innerHTML = `<b>${t.play === 'strong_1230' ? 'Strong signal, 12:30–13:00' : 'First signal, 12:00–14:00'}</b> · ${t.side > 0 ? 'buyers' : 'sellers'} at ${t.at} (NIFTY ${t.nifty ? Math.round(t.nifty).toLocaleString('en-IN') : '—'})<br>` +
        Object.entries(t.legs || {}).map(([k, g]) => `${k === 'cheap' ? 'Cheap' : 'At the money'}: NIFTY ${Math.round(g.strike)} ${g.kind} at ₹${(+g.paid).toFixed(2)} (1 lot ${rs(g.cost_rs)}) · now ₹${g.last_bid != null ? (+g.last_bid).toFixed(2) : '—'} · best <b>${(+g.best_x).toFixed(1)}×</b>` +
          (Object.keys(g.hits || {}).length ? ` · reached ${Object.entries(g.hits).map(([m, h]) => `${m}× at ${h}`).join(', ')}` : '') + (g.closed ? ` · 15:15 ${(+g.closed.x).toFixed(1)}× (${rs(g.closed.held_rs)} held, ${rs(g.closed.sold_2x_rs)} if sold at 2×, after charges)` : '')).join('<br>');
      box.append(d);
    });
    const rows = Object.values(S || {}).filter((r) => r.tickets);
    if (rows.length) {
      const r = el('div', 'ob-t'); r.style.marginTop = '5px';
      r.innerHTML = '<b>Record so far (paper, 1 lot, after charges):</b><br>' + rows.map((x) => `${x.play.split(' (')[0]}, ${x.option.split(':')[0]}: ${x.tickets} expiry day${x.tickets > 1 ? 's' : ''}, 2× on ${x.reached_2x}, 10× on ${x.reached_10x} · held ${rs(x.held_to_1515_rs)} · sold at 2× ${rs(x.sold_2x_else_1515_rs)}`).join('<br>');
      box.append(r);
    } else box.append(Object.assign(el('div', 'ob-t', 'Record: none yet. The first expiry day scored is Tuesday 15 Dec 2026.'), { style: 'margin-top:5px' }));
    return box;
  }

  function floor(F) {
    const out = [];
    if (!F || !F.agents) return out;
    const hot = F.level && F.level.level === 'CLOSE WATCH', bar = el('div', 'af');
    const lv = el('div', 'af-lv' + (hot ? ' hot' : ''), hot ? '◉ CLOSE WATCH' : '○ NORMAL'); lv.title = ((F.level || {}).why || []).join(' · ') || 'Nothing unusual: read once a minute';
    bar.append(lv);
    F.agents.forEach((a) => {
      const t = el('div', 'af-a' + (a.tone > 0 ? ' up' : a.tone < 0 ? ' down' : '')); t.title = a.text || '';
      t.append(el('small', '', a.name), el('b', '', a.verdict || '—'), el('div', 'ob-note', a.text || ''));
      bar.append(t);
    });
    const Q = B.q;
    if (Q && Q.day === (B.d || {}).day) {                                     /* the quantum desk: the best entry and exit plan across the past days most like today */
      const T2 = window.TREND && window.TREND.data(), a = T2 && T2.day === Q.day && T2.active, r = T2 && T2.day === Q.day && T2.reading;   /* its BUY is the 2-hour call (docs/trend.js) */
      const t = el('div', 'af-a' + (a ? (a.side === 'PUT' ? ' down' : ' up') : ''));
      t.title = a ? (a.paper ? `NIFTY likely ${a.side === 'PUT' ? 'down' : 'up'} to ${a.until}, on paper: ${a.why_paper}` : `${a.name} bought ₹${a.entry} at ${a.at}, out by ${a.until}`) : r ? `the 2-hour call reads ${r.score >= 0 ? '+' : '−'}${Math.abs(r.score).toFixed(2)}, fires at ±0.50 from 11:46 to 13:59` : (Q.why || 'the 2-hour call reads from 09:45');
      t.append(el('small', '', 'Quantum'), el('b', '', a ? (a.paper ? 'LEAN' : 'BUY') : 'WAIT'), el('div', 'ob-note', t.title));
      t.style.cursor = 'pointer'; t.onclick = () => { if (window.CHXopen) { const b = document.querySelector('[data-t="pro"]'); if (b) b.click(); } };
      bar.append(t);
    }
    out.push(bar);
    const PC = B.pc;
    if (PC && PC.day === (B.d || {}).day && (PC.legs || []).length) {   /* the position coach: one instruction per option you hold (backend/leg_coach.py) */
      const row = el('div', 'af-p'), f2 = (v) => '₹' + (+v).toFixed(2);
      PC.legs.forEach((l0) => {
        const w = l0.action !== 'SELL' && typeof sellWord === 'function' ? sellWord(l0.key) : null, l = w ? { ...l0, action: 'SELL', why: w.why } : l0;
        const c = el('span', l.action === 'SELL' ? 'sell' : l.near ? 'near' : 'hold', `${l.action} ${l.name}${l.action === 'SELL' ? ' NOW' : ''}`);
        const lv = [l.level_up != null ? '↑ ' + f2(l.level_up) : '', l.level_down != null ? '↓ ' + f2(l.level_down) : ''].filter(Boolean).join(' ');
        if (lv && l.action !== 'SELL') c.append(el('i', '', lv));
        c.title = (l.why || '') + (l.px != null ? ` · now ${f2(l.px)}, bought ${f2(l.avg)}` : '');
        row.append(c);
      });
      out.push(row);
    }
    if (hot && (F.level.why || []).length) out.push(el('div', 'ob-note', 'Close watch: ' + F.level.why.join(' · ') + '. The books are read every 15 seconds.'));
    ((F.strategist || {}).exit_watch || []).forEach((x) => out.push(el('div', 'af-x', '⚠ ' + x.text)));
    if ((F.stocks || []).length) { const sc = el('div', 'af-s'); F.stocks.forEach((x) => { const c = el('span', x.side > 0 ? 'up' : x.side < 0 ? 'down' : '', `${x.sym} ${x.side > 0 ? '▲' : x.side < 0 ? '▼' : '·'}`); c.title = x.text || x.verdict || ''; sc.append(c); }); out.push(sc); }
    return out;
  }

  function draw() {
    const box = document.getElementById('tv-books'); if (!box) return;
    const D = B.d;
    if (!D || !D.now) { box.replaceChildren(el('div', 'tv-k gold', 'The ten heaviest stocks · buyers or sellers in control?'), el('div', 'ob-t', 'Starts with the engine\'s first minute on a market day: the order books of the ten heaviest NIFTY stocks are read and recorded every minute.')); return; }
    const n = ist(), live = D.day === n.day && n.wd >= 1 && n.wd <= 5 && n.hm >= '09:15' && n.hm <= '15:31', R = liveRows(D.now);
    const top = el('div', 'ob-top');
    const at = el('span', 'ob-at', R.live ? '' : live ? `read at ${D.at} IST, every minute` : `market closed · the last read, ${dmy(D.day)} at ${D.at} IST`);
    if (R.live && window.liveBadge) at.innerHTML = liveBadge(D.at) + ' <span>day move, VWAP, book and best 5 from live ticks; the verdict and last hour from the engine\'s minute read</span>';
    top.append(el('span', 'tv-k gold', 'Agent floor · the ten heaviest NIFTY stocks · buyers or sellers in control?'), at);
    const h = el('div', 'ob-h'), side = R.side || 0;
    h.append(el('span', 'ob-b ' + (side > 0 ? 'up' : side < 0 ? 'down' : '') + (live ? '' : ' old'), (R.verdict || '—') + (R.strong ? ' · STRONG' : '')),
      el('div', 'ob-why', `${R.why || ''}${R.book_says ? ` · the order books: ${R.book_says} (${sg(R.book)} whole book, ${sg(R.top5)} best five)` : ''}.`));
    const g = el('div', 'ob-g'), d1 = el('div', ''), tw = el('div', 'ob-tw'), tb = el('table', 'ob-tb');
    tb.innerHTML = '<thead><tr><th>Stock</th><th>Weight</th><th>Day</th><th>VWAP</th><th title="(buy − sell) / (buy + sell), whole book">Book</th><th title="best five bids vs offers">Best 5</th><th title="last hour: −1 every minute closed at its low, +1 at its high">Last hour</th></tr></thead>';
    const wt = Object.fromEntries(D.heavyweights || []), body = el('tbody', '');
    (R.stocks || []).forEach((s) => {
      const tr = el('tr', ''), c = (v) => (v == null ? '' : v > 0 ? 'u' : v < 0 ? 'd' : '');
      [[s.sym, ''], [wt[s.sym] != null ? (+wt[s.sym]).toFixed(1) + '%' : '—', ''], [sg(s.chg) + '%', c(s.chg)], [s.above_vwap ? 'above' : s.below_vwap ? 'below' : '—', s.above_vwap ? 'u' : s.below_vwap ? 'd' : ''],
        [sg(s.book), c(s.book)], [sg(s.top5), c(s.top5)], [sg(s.press), c(s.press)]].forEach(([v, k]) => tr.append(el('td', k, v)));
      body.append(tr);
    });
    tb.append(body); tw.append(tb);
    const tot = el('div', 'ob-t'); tot.style.marginTop = '5px';
    tot.innerHTML = `Weighted: <b>${pct(R.up_w)}</b> up, <b>${pct(R.down_w)}</b> down on the day · <b>${pct(R.vwap_w)}</b> above VWAP, <b>${pct(R.below_w)}</b> below · last hour's trades <b>${sg(R.press)}</b> · NIFTY ${R.nifty15 != null ? sg(R.nifty15) + '% in 15 min' : '—'}`;
    d1.append(el('small', '', `${R.n || 0} of the 10 read · weights from NSE, 30 Nov 2026`), tw, tot);
    const d2 = el('div', '');
    d2.append(el('small', '', 'Today: share of the weight up (green) and down (red) · 12:00–14:00 shaded'), spark(D.log));
    const why = el('div', 'ob-t ob-note');
    why.innerHTML = 'The rule: <b>buyers in control</b> when 60%+ of the ten\'s weight is up on the day and above VWAP, the last hour\'s trades lean to buyers, and NIFTY is not falling in the last 15 minutes (sellers: the mirror). <b>Strong</b>: 70%+ and a clear lean. The order-book numbers are recorded beside it every minute, not used yet: past order books are not kept anywhere we can reach, so whether they add anything is measured from these daily logs.';
    d2.append(why, watchBox(D.watch, D.summary));
    g.append(d1, d2);
    const foot = el('div', 'ob-foot', 'Tested on 114 NIFTY expiry days (Oct 2024–Dec 2026) from the ten stocks\' 1-minute trades and real expired option prices (README 4k). When this rule saw buyers or sellers in control at 12:30–13:00, NIFTY ran 100+ points that way about 4 times in 10, against about 2 in 10 on an average expiry afternoon. The cheap ₹10 option on that signal still roughly broke even at best: it reaches 10–15× only on fast 150+ point days, and the 15:00–15:30 settlement averaging caps late moves. The at-the-money option sold at 2× did better in the past, but that window was picked after looking, so it is a lead the paper watch must confirm. Paper only: nothing is ordered for you. Not investment advice.');
    box.replaceChildren(top, ...floor(D.floor), h, g, foot);
  }
  function liveRows(R) {                                                       /* the ten stocks' day move, VWAP side and books from the device's live feed (docs/live.js) */
    const N = window.B50 && window.B50.N50;
    if (!R || !window.liveOn || !window.liveOn() || !window.bookOf || !N) return R;
    const key = Object.fromEntries((N.stocks || []).map((s) => [s.sym, s.key]));
    let n = 0;
    const st = (R.stocks || []).map((s) => { const b = bookOf(key[s.sym]); if (!b) return s; n++;
      return { ...s, chg: b.chg != null ? b.chg : s.chg, above_vwap: b.vwap > 0, below_vwap: b.vwap < 0, book: b.book != null ? b.book : s.book, top5: b.top5 != null ? b.top5 : s.top5 }; });
    if (!n) return R;
    const wt = Object.fromEntries((B.d && B.d.heavyweights) || []), W = (f) => st.reduce((a, s) => a + (f(s) ? +wt[s.sym] || 0 : 0), 0), all = W(() => true) || 1;
    const up = W((s) => s.chg > 0) / all, dn = W((s) => s.chg < 0) / all, av = W((s) => s.above_vwap) / all, bv = W((s) => s.below_vwap) / all;
    return { ...R, stocks: st, live: n, up_w: up, down_w: dn, vwap_w: av, below_w: bv,
      why: `live: ${pct(up)} of the ten's weight up and ${pct(dn)} down on the day, ${pct(av)} above VWAP · the verdict is the engine's minute read` };
  }
  window.BOOKS_DRAW = () => draw();
  async function tick() {
    const tv = document.getElementById('t-co'); if (!tv || tv.hidden) return;
    let d = null; try { d = typeof get === 'function' ? await get('order_books') : null; } catch (e) { d = null; }
    if (d) B.d = d;
    try { const q = typeof get === 'function' ? await get('quantum') : null; if (q) B.q = q; } catch (e) { }
    try { const pc = typeof get === 'function' ? await get('positions_coach') : null; if (pc) B.pc = pc; } catch (e) { }
    paint();
  }
  function paint() {                                                              /* also every 2 seconds: a SELL on the plan card reaches the chips at once */
    const k = B.d ? [B.d.day, B.d.at, (B.q || {}).at, (B.pc || {}).at, typeof sellWord === 'function' ? ((B.pc || {}).legs || []).map((l) => (sellWord(l.key) ? 1 : 0)).join('') : ''].join('|') : 'none';
    if (k !== B.key) { B.key = k; draw(); }
  }
  let slow = 0; setInterval(() => { const hot = B.d && B.d.floor && B.d.floor.level && B.d.floor.level.level === 'CLOSE WATCH'; if (hot || ++slow % 2 === 0) tick(); }, 15000); setTimeout(tick, 1600); setInterval(() => { const tv = document.getElementById('t-co'); if (B.d && tv && !tv.hidden) paint(); }, 2000);
})();

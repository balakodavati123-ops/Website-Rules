/* The 2-hour call on Desk TV (backend/trend_call.py, quantum_calls.json): where NIFTY is likely to go over the next two hours, the one option
   to buy for it, and its tested record. Read by the engine once a minute; it can fire from 11:46 to 13:59, once a day. */
(() => {
  const css = `
.q2{padding:13px 16px 12px;border-bottom:1px solid #1a2a48;background:rgba(6,14,28,.6)}
.q2.up{background:radial-gradient(900px 240px at 50% -60%,rgba(45,227,165,.14),transparent),rgba(6,14,28,.6)}
.q2.down{background:radial-gradient(900px 240px at 50% -60%,rgba(255,95,117,.15),transparent),rgba(6,14,28,.6)}
.q2-top{display:flex;gap:10px;align-items:center;flex-wrap:wrap;justify-content:space-between}.q2-at{font-size:11.5px;color:var(--mut)}
.q2-h{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:6px 0 4px}
.q2-b{font:800 18px var(--mono,monospace);letter-spacing:.6px;padding:6px 14px;border-radius:10px;border:1px solid #2c3b58;color:#cbd6ea;background:rgba(13,26,51,.8)}
.q2-b.up{color:#04140d;background:#2de3a5;border-color:#2de3a5}.q2-b.down{color:#fff;background:#d93a55;border-color:#ff5f75}
.q2-b.lup{color:#8ff0bf;border-color:#1f6b4a}.q2-b.ldown{color:#ffb3bf;border-color:#7a2d3a}
.q2-w{font-size:13px;color:#d6e0f2;line-height:1.5;flex:1;min-width:240px;font-weight:400}.q2-w b{color:#fff}.q2-w .u{color:#8ff0bf}.q2-w .d{color:#ffb3bf}
.q2-g{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:9px;margin-top:8px}
.q2-g>div{background:rgba(13,26,51,.75);border:1px solid #1d2f52;border-radius:10px;padding:8px 10px;min-width:0}
.q2-g small{display:block;font-size:10.5px;letter-spacing:.8px;text-transform:uppercase;color:var(--mut);margin-bottom:4px}
.q2-t{font-size:12px;color:#b8c7e0;line-height:1.5}.q2-t b{color:#e8eef9}.q2-t .u{color:#8ff0bf}.q2-t .d{color:#ffb3bf}
.q2 svg{display:block;width:100%;height:auto}.q2 details{margin-top:7px}.q2 summary{cursor:pointer;font-size:11.5px;color:var(--mut)}
.q2 details p{font-size:12px;color:#b8c7e0;line-height:1.5;margin:5px 0 0}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const el = (t, c, h) => { const e = document.createElement(t); if (c) e.className = c; if (h != null) e.innerHTML = h; return e; };
  const sg = (v, d = 2) => (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(d), rs = (v) => (v >= 0 ? '+' : '−') + '₹' + Math.abs(Math.round(v)).toLocaleString('en-IN');
  const col = (v, t) => `<b class="${v >= 0 ? 'u' : 'd'}">${t}</b>`, px = (v) => '₹' + (+v).toFixed(2);
  const ist = () => { const d = new Date(Date.now() + 19800000); return { day: d.toISOString().slice(0, 10), hm: d.toISOString().slice(11, 16) }; };
  let D = null, MR = null;
  const nx2 = () => ((D || {}).model || {}).again || (MR || {}).again || {};                       /* MR: the tested record from the repository, until the engine's first read of the day */

  /* what the call says now: one word for the badge, one line under it */
  function verdict(Q, n) {
    if (!Q || Q.day !== n.day || (!Q.reading && n.hm > '15:30')) return { w: 'READS FROM 09:45', c: '', t: 'The next market day: read every minute, and it can fire from 11:46 to 13:59.' };
    const w = Q.switch, wc = (w || {}).call;
    if (w && n.hm <= '15:30' && n.hm <= w.until && !(Q.fired && Q.fired.at > w.at && Q.fired.buy)) {           /* your rule turned round today: what to sell and what to buy */
      const dn = w.side < 0, nw = dn ? 'PUTS' : 'CALLS', old = dn ? 'calls' : 'puts', turned = `Your rule said ${old} at ${w.first.at} and turned to ${nw.toLowerCase()} at ${w.at}. `;
      if (wc && w.buy && wc.status === 'OPEN') return { w: `⇄ SWITCH TO ${nw}`, c: dn ? 'down' : 'up', a: wc, t: `${turned}<b>Sell your ${old}</b>, buy 1 lot <b>NIFTY ${wc.name}</b> at ${px(wc.entry)} · target <b>${px(wc.target)}</b> · stop <b>${px(wc.stop)}</b>${wc.locked ? ' (half the gain locked)' : ''} · out by ${w.until}.` };
      if (wc && w.buy) return { w: `⇄ SWITCH DONE ${rs(wc.rs)}`, c: wc.rs >= 0 ? 'lup' : 'ldown', t: `${turned}${wc.name} ${px(wc.entry)} at ${wc.at} → ${px(wc.exit)} at ${wc.exit_at}. ${old[0].toUpperCase() + old.slice(1)} stay a SELL to ${w.until}.` };
      return { w: `⇄ SELL ${old.toUpperCase()} · NO BUY`, c: dn ? 'ldown' : 'lup', t: `${turned}<b>Sell your ${old}</b>. No new BUY: ${w.why_paper}.` };
    }
    const a = Q.active, f = Q.fired, r = Q.reading, W = Q.window || ['11:46', '13:59'], last = (Q.calls || []).filter((c) => c.status === 'CLOSED').slice(-1)[0];
    const nx = (Q.model || {}).again || (MR || {}).again, nw = (nx || {}).after_a_win || {};
    const rec = nx && nx.n ? `Second trades after a BUY: ${nx.n} in the tests, ${Math.round(nx.win_pct)}% won, <b>${rs(nx.avg_rs)}</b> a lot${nw.n ? ` (${rs(nw.avg_rs)} when the first one won)` : ''}.` : '';
    if (a) {
      const dn = a.side === 'PUT', way = dn ? 'DOWN' : 'UP';
      if (a.again) return { w: `${dn ? '▼ PUT' : '▲ CALL'} · TRADE ${a.again}, PAPER`, c: dn ? 'ldown' : 'lup', t: `<b>NIFTY ${a.name}</b> at ${px(a.entry)} · target <b>${px(a.target)}</b> · stop <b>${px(a.stop)}</b>${a.locked ? ' (half the gain locked)' : ''} · out by <b>${a.until}</b>${a.now != null ? ` · now ${px(a.now)}` : ''}. ${Q.fired && Q.fired.buy ? rec : 'Today\'s first call was not a BUY.'}` };
      if (a.paper) return { w: `${dn ? '▼' : '▲'} LIKELY ${way} · NO BUY`, c: dn ? 'ldown' : 'lup', t: `Until ${a.until}. No BUY: ${a.why_paper}. Holding ${dn ? 'calls' : 'puts'}? This is against them. ${a.name} is followed on paper.` };
      return { w: `${dn ? '▼ BUY PUT' : '▲ BUY CALL'}`, c: dn ? 'down' : 'up', t: `<b>NIFTY ${a.name}</b> at ${px(a.entry)} · target <b>${px(a.target)}</b> · stop <b>${px(a.stop)}</b>${a.locked ? ' (half the gain locked)' : ''} · out by <b>${a.until}</b>. Your rule agrees.` };
    }
    if (f && last) {
      const s = r ? r.score : 0, nd = Q.need || 0.5, on = r && r.side, was = `${last.paper ? 'Paper: ' : ''}${last.name} ${px(last.entry)} at ${last.at} → ${px(last.exit)} at ${last.exit_at} (${({ STOP: 'stop', TARGET: 'target', LOCK: 'gain locked', TIME: 'two hours up' })[last.why_out] || last.why_out}): ${col(last.rs, rs(last.rs))} a lot.`;
      if (n.hm > '15:30') return { w: `TODAY ${rs(Q.today_rs)}`, c: Q.today_rs >= 0 ? 'lup' : 'ldown', t: was };
      const w = !r ? 'LOOKING' : on ? (s < 0 ? '▼ STILL DOWN' : '▲ STILL UP') : Math.abs(s) >= 0.2 ? (s < 0 ? '▼ LEANS DOWN' : '▲ LEANS UP') : 'NO SIDE NOW', c = !on ? '' : s < 0 ? 'ldown' : 'lup';
      const m = +n.hm.slice(0, 2) * 60 + +n.hm.slice(3, 5), k = m + ((6 - (m % 10)) + 10) % 10, nl = `${String(Math.floor(k / 60)).padStart(2, '0')}:${String(k % 60).padStart(2, '0')}`;
      return { w, c, t: (n.hm <= W[1] ? `Next trade: at the ${k === m ? 'current' : nl} look, if it still reads ±${nd.toFixed(2)} or more. ${rec}` : `No new buys after ${W[1]}: they lost in the tests. An option against this side is still a SELL.`) + `<br>${was}` };
    }
    const few = Q.days_left != null && Q.min_days && Q.days_left < Q.min_days ? ` This week's option has ${Q.days_left} day${Q.days_left === 1 ? '' : 's'} left and a BUY needs ${Q.min_days} or more, so today it can only be on paper.` : '';
    if (!r) return { w: 'WAITING FOR DATA', c: '', t: 'NIFTY\'s minutes or the option chain are not in yet.' };
    if (n.hm < W[0] && Q.early && Q.early.at <= n.hm) return { w: `${Q.early.side < 0 ? '▼ SELL CALLS' : '▲ SELL PUTS'} · NO BUY YET`, c: Q.early.side < 0 ? 'ldown' : 'lup', t: `It read ${sg(Q.early.score)} at ${Q.early.at}: ${Q.early.side < 0 ? 'calls' : 'puts'} held against it lost in the tests. A BUY can come from ${W[0]}.${few}` };
    if (n.hm < W[0]) return { w: `WAIT TO ${W[0]}`, c: '', t: `It reads ${sg(r.score)} now. Buys before ${W[0]} lost in the tests, so it does not fire earlier.${few}` };
    if (n.hm > W[1]) return { w: 'NO TRADE TODAY', c: '', t: `It never reached ±${(Q.need || 0.5).toFixed(2)} between ${W[0]} and ${W[1]}.` };
    return { w: 'NO TRADE YET', c: '', t: `It reads ${sg(r.score)}; it fires at ±${(Q.need || 0.5).toFixed(2)} with both scores on the same side. Next look on the next 10 minutes.${few}` };
  }

  /* -1 ... +1 with the two firing zones; the needle is the call, the two dots its halves */
  function meter(r, need) {
    const X = (v) => 10 + (Math.max(-1, Math.min(1, v)) + 1) * 140, z = need || 0.5;
    const dot = (v, y, t) => `<circle cx="${X(v)}" cy="${y}" r="4.5" fill="${v >= 0 ? '#2de3a5' : '#ff5f75'}"><title>${t} ${sg(v)}</title></circle><text x="${X(v) > 215 ? X(v) - 9 : X(v) + 9}" y="${y + 3.5}" text-anchor="${X(v) > 215 ? 'end' : 'start'}" fill="#b8c7e0" font-size="10">${t} ${sg(v)}</text>`;
    return `<svg viewBox="0 0 300 74" role="img" aria-label="The call reads ${r ? sg(r.score) : 'nothing yet'}">
<rect x="${X(-1)}" y="8" width="${X(-z) - X(-1)}" height="12" rx="3" fill="rgba(255,95,117,.45)"/><rect x="${X(-z)}" y="8" width="${X(z) - X(-z)}" height="12" fill="#1d2f52"/><rect x="${X(z)}" y="8" width="${X(1) - X(z)}" height="12" rx="3" fill="rgba(45,227,165,.45)"/>
<text x="${X(-1)}" y="32" fill="#8fa3c4" font-size="9.5">puts</text><text x="${X(0)}" y="32" fill="#8fa3c4" font-size="9.5" text-anchor="middle">0</text><text x="${X(1)}" y="32" fill="#8fa3c4" font-size="9.5" text-anchor="end">calls</text>
${r ? `<rect x="${X(r.score) - 1.5}" y="4" width="3" height="20" rx="1.5" fill="#fff"/>${dot(r.price, 47, 'price')}${dot(r.options, 65, 'option money')}` : ''}</svg>`;
  }
  /* today's readings, every 10 minutes */
  function spark(R, need) {
    R = (R || []).filter((r) => r[0] <= '14:20'); if (R.length < 2) return '';
    const t = (h) => +h.slice(0, 2) * 60 + +h.slice(3, 5), a = 585, b = 860, X = (h) => 8 + (Math.min(b, Math.max(a, t(h))) - a) / (b - a) * 284, Y = (v) => 34 - Math.max(-1, Math.min(1, v)) * 26, z = need || 0.5;
    return `<svg viewBox="0 0 300 80" role="img" aria-label="Today's readings"><rect x="${X('11:46')}" y="8" width="${X('13:59') - X('11:46')}" height="52" fill="rgba(120,160,230,.09)"/>
<line x1="8" x2="292" y1="${Y(z)}" y2="${Y(z)}" stroke="#1f6b4a" stroke-dasharray="3 3"/><line x1="8" x2="292" y1="${Y(-z)}" y2="${Y(-z)}" stroke="#7a2d3a" stroke-dasharray="3 3"/><line x1="8" x2="292" y1="34" y2="34" stroke="#2a3d60"/>
<polyline fill="none" stroke="#9cc2ff" stroke-width="2" stroke-linejoin="round" points="${R.map((r) => `${X(r[0]).toFixed(1)},${Y(r[1]).toFixed(1)}`).join(' ')}"/>
${R.map((r) => `<circle cx="${X(r[0]).toFixed(1)}" cy="${Y(r[1]).toFixed(1)}" r="5" fill="transparent"><title>${r[0]} · ${sg(r[1])} · NIFTY ${Math.round(r[4]).toLocaleString('en-IN')}</title></circle>`).join('')}
<text x="8" y="74" fill="#8fa3c4" font-size="9.5">09:45</text><text x="${(X('11:46') + X('13:59')) / 2}" y="74" fill="#8fa3c4" font-size="9.5" text-anchor="middle">can fire 11:46–13:59</text></svg>`;
  }

  function draw() {
    const box = document.getElementById('tv-trend'); if (!box) return;
    const n = ist(), Q = D, today = Q && Q.day === n.day, r = today ? Q.reading : null, V = verdict(Q, n), M = (Q && Q.model && Q.model.buy ? Q.model : MR) || {}, L = (Q && Q.live) || {}, a = V.a || (today && Q.active);
    box.className = 'q2' + (V.c === 'up' ? ' up' : V.c === 'down' ? ' down' : '');
    const top = el('div', 'q2-top');
    top.append(el('span', 'tv-k gold', 'Quantum desk · the 2-hour call'), el('span', 'q2-at', r ? `read at ${r.hm} IST, every minute` : 'market closed'));
    const h = el('div', 'q2-h');
    h.append(el('span', 'q2-b ' + V.c, V.w), el('div', 'q2-w', V.t + (a && a.now != null ? ` Now ${px(a.now)}: ${col(a.now - a.entry, rs((a.now - a.entry) * a.lot))} a lot.` : '')));
    const g = el('div', 'q2-g');
    const p = r && r.parts, d1 = el('div', '', `<small>The reading${r ? ' · ' + sg(r.score) : ''}</small>` + meter(r, Q && Q.need) + (r && (r.missing || []).length ? `<div class="q2-t">Not in yet: ${r.missing.join(', ')}.</div>` : ''));
    const d2 = el('div', '', `<small>What it sees</small>` + (p ? `<div class="q2-t">NIFTY ${col(p.day_pct, sg(p.day_pct) + '%')} on the day, ${col(p.open_pct, sg(p.open_pct) + '%')} from the open, ${p.range15 > 0 ? 'above' : p.range15 < 0 ? 'below' : 'inside'} its first 15 minutes.<br>Option writers and volume ${col(p.flow, sg(p.flow))}, last 30 minutes ${col(p.writing30, sg(p.writing30))}.<br>Put protection ${p.skew_level + p.skew_change > 0.15 ? 'dearer' : p.skew_level + p.skew_change < -0.15 ? 'cheaper' : 'priced'} ${Math.abs(p.skew_level + p.skew_change) > 0.15 ? 'than usual' : 'as usual'}.</div>` : '<div class="q2-t">Fills in from 09:45 on a market day.</div>') + spark(today ? Q.reads : null, Q && Q.need));
    const b = M.buy || {}, u = b.unseen || {}, lv = L.buy || {}, lp = L.paper || {};
    const d3 = el('div', '', '<small>Its record</small>' + (b.n ? `<div class="q2-t"><b>Tested, real option prices, after costs:</b><br>${b.n} BUY calls, <b>${Math.round(b.win_pct)}%</b> won, average <b>${rs(b.avg_rs)}</b> a lot, about one a week.<br>Since Jul 2025: ${u.n}, <b>${Math.round(u.win_pct)}%</b> won, <b>${rs(u.avg_rs)}</b>.` : '<div class="q2-t">Loading the tested record.') +
      `${b.n && nx2().n ? `<br>Second trades of a day: ${nx2().n}, <b>${Math.round(nx2().win_pct)}%</b> won, <b>${rs(nx2().avg_rs)}</b> a lot.` : ''}${M.switch && M.switch.new_side ? `<br>Switch when your rule turns round: ${M.switch.new_side.n} days, <b>${Math.round(M.switch.new_side.win_pct)}%</b> won, <b>${rs(M.switch.new_side.avg_rs)}</b> a lot; keeping the old side <b>${rs(M.switch.old_side.avg_rs)}</b>. A small record.` : ''}<br><b>Live since 23 Dec:</b> ${lv.n ? `${lv.n} BUY, ${lv.won} won, ${col(lv.total_rs, rs(lv.total_rs))}` : 'no BUY yet'}${lp.n ? ` · on paper ${lp.n}, ${lp.won} won, ${col(lp.total_rs, rs(lp.total_rs))}` : ''}.</div>`);
    g.append(d1, d2, d3);
    const al = M.all || {}, ag = M.against || {}, dt = el('details', '', '<summary>How it works, and what the test does not prove</summary>');
    dt.append(el('p', '', 'From late morning NIFTY tends to keep going the day\'s way for another 2–3 hours: true in all 12 years from 2015 to 2026. The call adds up where NIFTY stands on the day (price) and what the option money does (writers, volume, the price of protection). The first one of the day at ±0.50 is the tested call; later ones run on paper.'),
      el('p', '', 'A BUY needs your rule firing the same way at that moment and 3 or more days to expiry. It sells at −30%, at +50%, after two hours, or, once 15% up, when half of its best gain is gone: that last rule is what stops a winner turning into a loser.'),
      al.n ? el('p', '', `All ${al.n} calls since 2021, with no filter: ${Math.round(al.win_pct)}% won, ${rs(al.avg_rs)} a lot, NIFTY went the call's way ${Math.round(al.hit_pct)} times in 100. The two filters were chosen after seeing every year, so expect less than the BUY record shows. The wrong-side option at the same moments: ${rs(ag.avg_rs)} a lot.`) : el('p', '', ''));
    const open = box.querySelector('details'); if (open && open.open) dt.open = true;
    box.replaceChildren(top, h, g, dt);
  }
  window.TREND = { verdict, data: () => D };
  async function tick() {
    const tv = document.getElementById('t-co'); if (!tv || tv.hidden) return;
    try { const q = typeof get === 'function' ? await get('quantum_calls') : null; if (q) D = q; } catch (e) { }
    if (!MR && !(D && D.model && D.model.buy)) { try { const r = await fetch((typeof RAWB !== 'undefined' ? RAWB.replace('/docs/data/', '/docs/models/') : 'models/') + 'trend_call.json'); if (r.ok) MR = await r.json(); } catch (e) { } }
    draw();
  }
  setInterval(tick, 10000); setTimeout(tick, 1000);
  if (typeof document !== 'undefined') document.addEventListener('click', (e) => { const b = e.target.closest && e.target.closest('[data-t="co"]'); if (b) setTimeout(tick, 120); });
})();

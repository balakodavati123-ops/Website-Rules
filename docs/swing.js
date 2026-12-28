/* The swing desk on Desk TV (backend/swing_desk.py, swing_desk.json): NIFTY's swing now, the level where it turns, the paper trade on every turn
   with its result, and the day exit (backend/day_exit.py) of the options you bought today. Styles: trend.js. */
(() => {
  const rs = (v) => (v >= 0 ? '+' : '−') + '₹' + Math.abs(Math.round(v)).toLocaleString('en-IN'), px = (v) => (v == null ? '—' : '₹' + (+v).toFixed(2));
  const n0 = (v) => (v == null ? '—' : Math.round(v).toLocaleString('en-IN')), col = (v) => `<b class="${v >= 0 ? 'u' : 'd'}">${rs(v)}</b>`;
  const WHY = { STOP: 'stop', LOCK: 'half the gain kept', TURN: 'NIFTY turned', TIME: '15:15' };
  const ist = () => { const d = new Date(Date.now() + 19800000); return { day: d.toISOString().slice(0, 10), hm: d.toISOString().slice(11, 16) }; };
  let D = null, MR = null;

  function draw() {
    const box = document.getElementById('tv-swing'); if (!box) return;
    const t = ist(), Q = D && D.day === t.day ? D : null, n = Q && Q.now, M = (Q && Q.model && Q.model.swing ? Q.model : MR) || {}, s = M.swing, open = t.hm <= '15:30';
    const up = n && n.side === 1, dn = n && n.side === -1;
    let w = 'STARTS AT 09:20', c = '', l = 'The next market day: NIFTY\'s swing and the level where it turns, every minute.';
    if (n && n.side) {
      w = `${up ? '▲ SWING UP' : '▼ SWING DOWN'}`; c = up ? 'lup' : 'ldown';
      l = `NIFTY <b>${n0(n.spot)}</b>, ${up ? 'up' : 'down'} from ${n0(n.from)} at ${n.from_hm}. ${open ? `It turns <b class="${up ? 'd' : 'u'}">${up ? 'DOWN' : 'UP'}</b> ${up ? 'below' : 'above'} <b>${n0(n.flip)}</b>.` : ''}`;
    } else if (n) { w = 'NO SWING YET'; l = `NIFTY <b>${n0(n.spot)}</b>. Swing UP above <b>${n0(n.up_at)}</b>, DOWN below <b>${n0(n.down_at)}</b>.`; }
    const mine = ((Q && Q.yours) || []).map((p) => `<div class="q2-h"><span class="q2-b ${p.sell ? 'down' : ''}">${p.sell ? 'SELL' : 'HOLD'} ${p.name}</span><span class="q2-w">${p.sell ? `Since ${p.sell.hm}: ${p.sell.text}.`
      : `Sell at <b>${px(p.level)}</b>${p.level_why === 'LOCK' ? ' (half the gain)' : ''}${p.turn_at ? ` or when NIFTY reaches <b>${n0(p.turn_at)}</b>` : ''}; out by 15:15.`} Now ${px(p.px)}: ${col(p.gain_rs)}.</span></div>`).join('');
    const a = Q && Q.active, T = (Q && Q.trades) || [];
    const row = (x, o) => `${x.at} ${x.side} <b>${x.name}</b> ${px(x.entry)} → ${o ? `now ${px(x.now)}, sells at ${px(x.level)}` : `${px(x.exit)} at ${x.exit_at} (${WHY[x.why] || x.why}) ${col(x.rs)}`}`;
    const L = (Q && Q.live) || {}, Jp = (Q && Q.jump) || {}, J = [...(Jp.list || [])].reverse(), JT = Jp.tested || {};
    const jw = (r) => (r > 0 ? 'your rule agreed' : r < 0 ? 'against your rule' : 'your rule had not turned'), jr = (x) => (x ? `${n0(x.n)} jumps, <b>${Math.round(x.win_pct)}%</b> won, ${col(x.avg_rs)} a lot` : '');
    const jump = J.map((j, i) => (i < 3 ? `<div class="q2-h"><span class="q2-b ${j.side > 0 ? 'lup' : 'ldown'}">JUMP ${j.side > 0 ? 'UP ▲' : 'DOWN ▼'} ${j.at}</span><span class="q2-w">NIFTY <b>${n0(j.from)}</b> to <b>${n0(j.to)}</b> in 10 minutes; ${jw(j.rule)}.${j.entry ? ` On paper: ${j.name} ${px(j.entry)} → ${j.rs != null ? `${px(j.exit)} at ${j.exit_at} ${col(j.rs)}` : px(j.now)}.` : ''}</span></div>` : '')).join('');
    const was = box.querySelector('details'), op = was && was.open;
    box.innerHTML = `<div class="q2-top"><b style="font-size:11.5px;letter-spacing:1.1px;color:#ffd166">SWING DESK · EVERY TURN, ON PAPER</b><span class="q2-at">${n ? `read at ${n.hm} IST · a turn is ${n0(n.turn)} points today` : 'market closed'}</span></div>` +
      (mine ? `<div class="q2-t" style="margin-top:6px">Your options bought today</div>${mine}` : '') +
      jump + `<div class="q2-h"><span class="q2-b ${c}">${w}</span><span class="q2-w">${l}</span></div><div class="q2-g">` +
      `<div><small>Paper trades today${T.length ? ' · ' + rs(Q.today_rs) : ''}</small><div class="q2-t">${[...T.map((x) => row(x, 0)), ...(a ? [row(a, 1)] : [])].join('<br>') || 'None yet: one is opened at each turn from 09:30.'}</div></div>` +
      `<div><small>Its record</small><div class="q2-t">${s ? `<b>Tested, real option prices, after costs:</b><br>${n0(s.n)} turns, <b>${Math.round(s.win_pct)}%</b> won, average ${col(s.avg_rs)} a lot. Since Jul 2025: ${col(s.since_jul_2025.avg_rs)}.` : 'Loading the tested record.'}<br>` +
      `<b>Live since 23 Dec:</b> ${L.n ? `${L.n} trades, ${L.won} won, ${col(L.total_rs)}` : 'no trade yet'}.</div></div></div>` +
      `<details><summary>Why this is not a BUY on your phone, and how the exit works</summary><p>When a turn is confirmed, most of the move is over. In the tests NIFTY went on in the new direction about as often as not, so buying every turn lost money after costs. Use the turn level to get out, not to get in.</p>` +
      `${JT.rule_agrees ? `<p>The jump alert is a heads-up, not a BUY. Tested on real option prices: with your rule agreeing ${jr(JT.rule_agrees)}, but only ${rs(JT.rule_agrees.without_best_10_rs)} without the ten best; without it ${jr(JT.rule_silent)}. Nothing the desk reads knew the side of a jump beforehand.</p>` : ''}<p>The exit for every option you buy: 30% below your price; once it has been up 15%, half of the best gain; or when NIFTY has come back 0.4 of a normal day's move from its best level for you; out by 15:15. ` +
      (M.neutral ? `On ${n0(M.neutral.n)} test buys it cut the worst 5% from ${rs(M.hold.worst5_rs)} to ${rs(M.neutral.worst5_rs)} a lot, and gains of 15% that ended in a loss from ${Math.round(M.hold.gave_back_pct)}% to ${Math.round(M.neutral.gave_back_pct)}%. It does not make a bad entry profitable (average ${rs(M.neutral.avg_rs)}, holding ${rs(M.hold.avg_rs)}).` : '') + '</p></details>';
    if (op) box.querySelector('details').open = true;
  }
  async function load() {
    try { const q = typeof get === 'function' ? await get('swing_desk') : null; if (q) D = q; } catch (e) { }
    if (!MR && !(D && D.model && D.model.swing)) { try { const r = await fetch((typeof RAWB !== 'undefined' ? RAWB.replace('/docs/data/', '/docs/models/') : 'models/') + 'day_exit.json'); if (r.ok) MR = await r.json(); } catch (e) { } }
    draw();
  }
  window.SWING = { draw, data: () => D };
  load(); setInterval(load, 20000);
})();

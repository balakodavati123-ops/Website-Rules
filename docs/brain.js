/*! brain.js · Balaji's Trading Desk · the AI desk's screens.
 * Desk TV heartbeat (100 possible NIFTY paths ahead, live), Overview (your INDmoney account and your next move), NIFTY Today's golden
 * words, World (charts of what moves India), Masters (fact-checked option traders and the lessons our agents follow), the autonomous
 * lab (strategies replayed on NIFTY with entry, exit, stop and expected move), and Audit charts. Runs on the page's globals
 * (S, E, $, get, fnum, pc, sg, inr, cl, kv2, ask, today, OC, FV, LIVE, liveAt, RAWB, BT, btYear, btInit, FCH, setTab).
 */
(function () {
'use strict';
const css = `
.ov2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:12px}@media(max-width:860px){.ov2{grid-template-columns:minmax(0,1fr)}}
.im-msg{font-size:12.5px;color:var(--mut);line-height:1.55;margin-top:8px}.im-msg ol{margin:6px 0 0 18px;padding:0}.im-msg a{color:#8fb4ff}
.brain{background:radial-gradient(600px 220px at 85% -20%,rgba(45,227,165,.12),transparent),var(--panel)}
.mv{border:1px solid #22365c;border-radius:12px;padding:12px;margin:8px 0;background:rgba(10,20,40,.6)}.mv .vb{display:inline-block;font:800 15px var(--mono);letter-spacing:1px;padding:6px 12px;border-radius:8px;margin-right:10px}
.vb.buyc{background:#0f3d2e;color:#5ff0b9;box-shadow:0 0 18px rgba(45,227,165,.25)}.vb.buyp{background:#4a1220;color:#ff8fa3;box-shadow:0 0 18px rgba(255,95,117,.25)}.vb.wait{background:#1b2f57;color:#9cc2ff}.vb.both{background:#3d2f0f;color:#ffd27a}
.mv .ins{font:600 15px var(--mono)}.mv .rw{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:10px}@media(max-width:600px){.mv .rw{grid-template-columns:repeat(2,minmax(0,1fr))}}
.mv .rw div{background:var(--panel2);border-radius:8px;padding:6px 8px}.mv .rw small{display:block;font-size:10px;letter-spacing:.8px;text-transform:uppercase;color:var(--mut)}.mv .rw b{font:600 14px var(--mono)}
.mv .why{font-size:12px;color:var(--mut);margin-top:8px;line-height:1.45}
.hb{position:relative;margin:10px 0 4px;border:1px solid #1d2f52;border-radius:12px;overflow:hidden;background:linear-gradient(180deg,#061022,#040a15)}
.hb canvas{display:block;width:100%;height:290px}@media(max-width:600px){.hb canvas{height:250px}.hb-top{font-size:11px}}
.hb-top{position:absolute;left:10px;top:8px;right:10px;font-size:12px;color:#cfe0ff;pointer-events:none;line-height:1.45;text-shadow:0 1px 3px #000}.hb-top b{font-family:var(--mono)}
.hb-leg{display:flex;gap:8px;flex-wrap:wrap;padding:6px 10px;border-top:1px solid #12223f;font-size:11px;color:var(--mut)}.hb-leg i{display:inline-block;width:10px;height:3px;border-radius:2px;margin-right:4px;vertical-align:middle}
.gw{background:radial-gradient(700px 200px at 10% -30%,rgba(255,207,90,.14),transparent),var(--panel)}.gw-call{display:flex;gap:14px;align-items:center;flex-wrap:wrap;margin:4px 0 10px}
.gw-call .big{font:800 30px var(--mono);letter-spacing:1px;padding:6px 16px;border-radius:10px}.gw-call .big.up{background:#0f3d2e;color:#5ff0b9}.gw-call .big.down{background:#4a1220;color:#ff8fa3}.gw-call .big.side{background:#1b2f57;color:#9cc2ff}
.gw-list{margin:0;padding-left:22px;line-height:1.6}.gw-list li{margin:6px 0;font-size:14px}.gw-list li::marker{color:#ffcf5a;font-weight:700}.gw-list b{color:#ffe7a3;font-family:var(--mono)}
.w-top{display:grid;grid-template-columns:240px minmax(0,1fr);gap:14px;align-items:center}@media(max-width:700px){.w-top{grid-template-columns:minmax(0,1fr)}}
.w-gb{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px}@media(max-width:600px){.w-gb{grid-template-columns:minmax(0,1fr)}}
.w-gb h4{margin:0 0 6px;font-size:12px;letter-spacing:1px;text-transform:uppercase}.w-gb .g h4{color:#5ff0b9}.w-gb .b h4{color:#ff8fa3}.w-gb ul{margin:0;padding-left:16px;font-size:12.5px;line-height:1.5}
.w-caut{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}.w-caut span{font-size:12px;padding:5px 10px;border-radius:999px;border:1px solid #6b561c;background:#1f1a0b;color:#ffd27a}
.w-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:10px}.wc{border:1px solid #1d2f52;border-radius:10px;padding:9px 10px;background:rgba(13,26,51,.6);border-left:3px solid var(--c,#4f8cff)}
.wc .n{font-size:11.5px;color:var(--mut);display:flex;justify-content:space-between;gap:6px}.wc .v{font:700 16px var(--mono);margin-top:2px}.wc svg{width:100%;height:42px;display:block;margin:4px 0}.wc .e{font-size:11.5px}
.ms-market{display:flex;gap:16px;align-items:center;flex-wrap:wrap;padding:12px;border-radius:10px;background:linear-gradient(90deg,#3a0f18,#1a0b12);border:1px solid #5c1020;margin-bottom:12px}.ms-market .big{font:800 40px var(--mono);color:#ff8fa3}
.ms-tests{display:grid;gap:6px;margin-bottom:14px}.mt{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,2fr) 160px;gap:10px;align-items:center;font-size:12.5px}@media(max-width:600px){.mt{grid-template-columns:minmax(0,1fr) 120px}.mt .bar{display:none}}
.mt .bar{height:10px;background:#12223f;border-radius:6px;position:relative;overflow:hidden}.mt .bar i{position:absolute;top:0;bottom:0;border-radius:6px}.mt b{font-family:var(--mono);text-align:right}
.ms-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px}.mc{border:1px solid #1d2f52;border-radius:12px;padding:12px;background:rgba(13,26,51,.6)}
.mc h4{margin:0;font-size:14px}.mc .bd{display:inline-block;font-size:10.5px;font-weight:800;letter-spacing:.6px;padding:2px 8px;border-radius:5px;margin:6px 0}.bd.good{background:#123e33;color:#7df0c8}.bd.warn{background:#4a3a10;color:#ffd27a}.bd.bad{background:#5c1020;color:#ffb3bf}
.mc p{margin:4px 0;font-size:12px;line-height:1.5;color:#cbd6ea}.mc p b{color:var(--mut);font-weight:600}.mc .src{font-size:11px}.mc .src a{color:#8fb4ff;margin-right:8px}
.ms-lessons{display:grid;gap:8px}.ml{display:grid;grid-template-columns:22px minmax(0,1fr);gap:8px;font-size:12.5px;line-height:1.5;padding:8px 10px;border-radius:8px;background:var(--panel2)}.ml .rl{color:#ffe7a3;margin-top:2px}
.lab-head{display:flex;gap:12px;flex-wrap:wrap;align-items:baseline;font-size:12.5px;color:var(--mut);margin-bottom:6px}.lab-head b{color:var(--fg);font-size:14px}
.lab-cvw{border:1px solid #1d2f52;border-radius:12px;overflow:hidden;background:#050c19}.lab-cvw canvas{display:block;width:100%;height:320px}@media(max-width:600px){.lab-cvw canvas{height:220px}}
.lab-strip{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}.lab-strip button{font:inherit;font-size:11.5px;color:var(--mut);background:#0b1730;border:1px solid #24385a;border-radius:999px;padding:4px 10px;cursor:pointer}.lab-strip button.on{color:#fff;border-color:var(--blue);background:#12295a}
.au2{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:12px}.au2 h4{margin:0 0 6px;font-size:12px;letter-spacing:.8px;text-transform:uppercase;color:var(--mut)}.au2 svg{width:100%;display:block}
@media(max-width:600px){.card{padding:10px}.tv-big{font-size:32px!important}.gw-call .big{font-size:22px}.nav button{padding:6px 10px;font-size:12px}}
`;
const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
const RAWM = RAWB.replace('/docs/data/', '/docs/models/'), RAWQ = RAWB.replace('/docs/data/', '/quant/results/');
const jfetch = async (u) => { try { const r = await fetch(u + '?t=' + Date.now(), { cache: 'no-store' }); return r.ok ? await r.json() : null; } catch (e) { return null; } };
const IST = () => new Date(Date.now() + (new Date().getTimezoneOffset() + 330) * 60000);
const hm = () => { const d = IST(); return d.getHours() * 60 + d.getMinutes(); };
const open_ = () => { const d = IST(); return d.getDay() > 0 && d.getDay() < 6 && hm() >= 555 && hm() < 930; };
const BADK = new Set(['brent', 'wti', 'usdinr', 'dxy', 'us10y', 'vix_us', 'mcx_crude']);

/* ---------------- shared reads ---------------- */
function spot() {
  const lv = (typeof LIVE !== 'undefined' && LIVE['Nifty 50']), fresh = typeof liveAt !== 'undefined' && liveAt && Date.now() - liveAt < 15000;
  if (lv && fresh) return lv[0];
  const ix = (S.prices && S.prices.indices || {})['Nifty 50'];
  if (ix && ix.last) return ix.last;
  const c = candles(); return c.length ? c[c.length - 1][4] : null;
}
function candles() { const ch = ((S.lc && S.lc.charts) || []).find((x) => x.id === 'fno'); return (ch && ch.candles) || []; }
function epmRow(k) { return OC && OC.rows ? OC.rows.find((r) => +r.k === +k) : null; }
function lotSize() { return (OC && OC.lot) || 65; }
function bp() { const b = S.im; return b && b.ok && b.buying_power ? +b.buying_power : null; }
function hz() { return open_() && OC && OC.epm && OC.epm.moves && OC.epm.moves.today ? 'today' : 'session'; }
function callOf() { const M = S.macro || {}; return M.day === today() ? M.call : null; }

/* ---------------- loaders ---------------- */
async function imLoad() { const [b, rt] = await Promise.all([get('broker'), get('real_trades')]); if (b) S.im = b; if (rt) S.rt = rt; drawOv(); if (!$('t-audit').hidden) drawAudit2(); }
async function lcLoad2() { if ($('t-co').hidden && $('t-fno').hidden && $('t-over').hidden) return; const c = await get('candles'); if (c) S.lc = c; }
async function ocLoad() { const c = await get('fno_chain'); if (c) { OC = c; } }
setInterval(imLoad, 20000); imLoad(); setInterval(lcLoad2, 30000); setTimeout(lcLoad2, 1500);
setInterval(() => { if (!$('t-over').hidden || !$('t-co').hidden || !$('t-fno').hidden) ocLoad(); }, 20000); setTimeout(ocLoad, 1200);

/* ---------------- Overview: INDmoney + your next move ---------------- */
function drawOv() {
  if (!$('im-k') || $('t-over').hidden) return;
  const B = S.im;
  if (B && B.broker === 'INDmoney' && B.ok) {
    const F = B.funds || {};
    $('im-note').textContent = 'live · ' + String(B.at || '').slice(11, 16) + ' IST';
    $('im-k').replaceChildren(kv2('F&O buying power', inr(B.buying_power), 'for buying calls and puts'), kv2("Today's P/L", sg(Math.round(B.pnl_today || 0)), `booked ${sg(Math.round(F.realized_pnl || 0))} · open ${sg(Math.round(F.unrealized_pnl || 0))}`, cl(B.pnl_today || 0)),
      kv2('Open positions', String((B.open || []).length), `${(B.orders || []).length} orders today`), kv2('Charges today', inr(F.fno_charges || 0), 'F&O'));
    $('im-msg').textContent = B.token_status || '';
  } else {
    $('im-note').textContent = 'not connected';
    $('im-k').replaceChildren();
    const m = $('im-msg'); m.replaceChildren();
    m.appendChild(E('div', '', (B && B.reason) ? 'INDmoney: ' + B.reason : 'Connect INDmoney once; the desk then reads your buying power, positions and orders every minute.'));
    const ol = E('ol');
    [['On ', 'indstocks.com → API trading → Access tokens', 'https://www.indstocks.com/app/api-trading/access-tokens', ': set up TOTP (scan with your authenticator app) and note the Client ID and the secret it shows once.'],
     ['In GitHub ', 'repository secrets', 'https://github.com/balakodavati123-ops/Website-Rules/settings/secrets/actions', ': add INDMONEY_CLIENT_ID, INDMONEY_MPIN and INDMONEY_TOTP_SECRET. That is all: the engine makes a fresh token itself every morning, until you change them.']]
      .forEach(([a, l, u, b]) => { const li = E('li'); li.append(document.createTextNode(a)); const x = E('a', '', l); x.href = u; x.target = '_blank'; x.rel = 'noopener'; li.append(x, document.createTextNode(b)); ol.appendChild(li); });
    m.appendChild(ol);
  }
  const pos = (B && B.ok && B.open) || [];
  $('im-pos-note').textContent = B && B.ok ? `${pos.length} open · prices from Upstox` : 'shown once INDmoney is connected';
  $('im-pos').tBodies[0].replaceChildren(...(pos.length ? pos.map((p) => {
    const r = epmRow(p.strike), e = r && p.expiry === (OC && OC.expiry) ? ((r[String(p.kind || '').toLowerCase()] || {}).epm || {})[hz()] : null, long = p.qty > 0;
    const tr = E('tr'); tr.append(E('td', '', p.name), E('td', 'r num', fnum(p.qty)), E('td', 'r num', fnum(p.avg, 2)), E('td', 'r num', p.ltp == null ? '—' : fnum(p.ltp, 2)),
      E('td', 'r num ' + cl(p.pnl || 0), p.pnl == null ? '—' : sg(Math.round(p.pnl))), E('td', 'r num up', e ? fnum(long ? e.target : e.stop, 2) : '—'), E('td', 'r num down', e ? fnum(long ? e.stop : e.target, 2) : '—'));
    return tr;
  }) : [(() => { const r = E('tr'), c = E('td', 'empty', B && B.ok ? 'No open position in INDmoney' : 'Connect INDmoney to see your positions'); c.colSpan = 7; r.appendChild(c); return r; })()]));
  const od = (B && B.ok && B.orders) || [];
  $('im-ord-note').textContent = od.length ? `${od.length} today` : '—';
  $('im-ord').tBodies[0].replaceChildren(...(od.length ? od.slice(0, 20).map((o) => { const tr = E('tr'); tr.append(E('td', 'num', o.time || ''), E('td', '', o.name || ''), E('td', o.side === 'BUY' ? 'up' : 'down', o.side || ''), E('td', 'r num', fnum(o.qty)), E('td', 'r num', fnum(o.filled)), E('td', 'r num', o.price || '—'), E('td', '', o.status || '')); return tr; })
    : [(() => { const r = E('tr'), c = E('td', 'empty', 'No orders today'); c.colSpan = 7; r.appendChild(c); return r; })()]));
  drawMoves();
}
function lotsFor(cost) { const b = bp(); if (!b || !cost) return null; return Math.max(0, Math.min(2, Math.floor(0.9 * b / cost))); }
function moveCard(verb, cls, ins, rows, why) {
  const d = E('div', 'mv'), h = E('div', ''); h.append(E('span', 'vb ' + cls, verb), E('span', 'ins', ins)); d.appendChild(h);
  if (rows && rows.length) { const g = E('div', 'rw'); rows.forEach(([a, b, c]) => { const x = E('div', ''); x.append(E('small', '', a), E('b', c || '', b)); g.appendChild(x); }); d.appendChild(g); }
  if (why) d.appendChild(E('div', 'why', why)); return d;
}
function drawMoves() {
  const box = $('ai-moves'); if (!box) return;
  const out = [], lot = lotSize(), d = today();
  const desk = (S.trades || []).filter((t) => t.desk === 'FNO' && t.status === 'OPEN' && t.day === d && (t.legs || []).length);
  desk.forEach((t) => {
    const legs = t.legs.filter((l) => l.side === 'B'); if (!legs.length) return;
    const kinds = [...new Set(legs.map((l) => l.kind))], verb = kinds.length > 1 ? 'BUY CALL + PUT' : kinds[0] === 'CE' ? 'BUY CALL' : 'BUY PUT', cls = kinds.length > 1 ? 'both' : kinds[0] === 'CE' ? 'buyc' : 'buyp';
    const cost = legs.reduce((a, l) => a + (+l.last || +l.entry) * lot, 0), n = lotsFor(cost);
    const tg = legs.map((l) => { const r = epmRow(l.strike), e = r && ((r[l.kind.toLowerCase()] || {}).epm || {})[hz()]; return e ? `${fnum(l.strike)} ${l.kind}: target ${fnum(e.target, 1)} / stop ${fnum(e.stop, 1)}` : null; }).filter(Boolean);
    const sts = (S.stats || []).find((x) => x.strategy === t.strategy);
    out.push(moveCard(verb, cls, legs.map((l) => `NIFTY ${fnum(l.strike)} ${l.kind}`).join(' + ') + (t.expiry ? ` · ${t.expiry}` : ''),
      [['Price now', legs.map((l) => fnum(+l.last || +l.entry, 1)).join(' + ')], ['Lots for you', n == null ? '1 lot = ' + inr(cost) : n ? `${n} (${inr(n * cost)})` : 'not affordable', n === 0 ? 'down' : ''], ['EPM exits', tg.join(' · ') || '—'], ['Desk P/L', sg(Math.round(+t.pnl_rs || 0)), cl(+t.pnl_rs || 0)]],
      `${t.label}: ${t.reason || ''}` + (sts ? ` · paper record ${sts.closed} trades, ${sts.win_rate}% won, ${sg(Math.round(sts.pnl_rs || 0))}` : '')));
  });
  const c = callOf();
  if (!out.length) {
    if (c && (c.direction === 'UP' || c.direction === 'DOWN') && OC && OC.rows) {
      const k = OC.atm, r = epmRow(k), side = c.direction === 'UP' ? 'ce' : 'pe', o = r && r[side] || {}, e = (o.epm || {})[hz()], px = (o.epm && o.epm.px) || o.ltp, n = lotsFor(px * lot);
      out.push(moveCard(c.direction === 'UP' ? 'LEAN CALL' : 'LEAN PUT', c.direction === 'UP' ? 'buyc' : 'buyp', `NIFTY ${fnum(k)} ${side.toUpperCase()} · ${OC.expiry}`,
        [['Price now', px ? fnum(px, 1) : '—'], ['Lots for you', n == null ? (px ? '1 lot = ' + inr(px * lot) : '—') : n ? `${n} (${inr(n * px * lot)})` : 'not affordable', n === 0 ? 'down' : ''], ['EPM target', e ? fnum(e.target, 1) : '—', 'up'], ['EPM stop', e ? fnum(e.stop, 1) : '—', 'down']],
        `${c.headline}. ${c.basis}. ${c.measured || ''} The desk's own trade comes at 10:00; this is the lean, not a trade yet.`));
    } else {
      out.push(moveCard('WAIT', 'wait', 'No edge right now', null, c ? `${c.headline}. ${c.basis}. ${c.measured || ''}` : 'Outside market hours: the next read starts before 09:15.'));
    }
  }
  const ev = ((S.macro || {}).events || []).find((e) => e.status === 'today' || e.status === 'just out');
  if (ev) out.push(moveCard('EVENT', 'both', ev.title, null, ev.status === 'today' ? `${ev.countdown}: ${ev.playbook || ''}` : 'Just out: the call returns 15 minutes after the release.'));
  box.replaceChildren(...out);
  $('ai-note').textContent = bp() ? `sized from your ${inr(bp())} F&O buying power · at most 2 lots · place it on INDmoney` : 'connect INDmoney to size from your buying power';
}

/* ---------------- Desk TV heartbeat: 100 possible NIFTY paths ahead ---------------- */
const HB = { N: 100, inc: [], seed: 7, key: '', flash: 0, flashTxt: '', lastNews: '', raf: 0, t0: 0 };
function rnd() { HB.seed = (HB.seed * 16807) % 2147483647; return HB.seed / 2147483647; }
function gauss() { let u = 0, v = 0; while (u === 0) u = rnd(); while (v === 0) v = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
function invN(p) { p = Math.min(0.99, Math.max(0.01, p)); const a = [-39.69683028665376, 220.9460984245205, -275.9285104469687, 138.357751867269, -30.66479806614716, 2.506628277459239], b = [-54.47609879822406, 161.5858368580409, -155.6989798598866, 66.80131188771972, -13.28068155288572], q = p - 0.5, r = q * q; return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1); }
function hbModel() {
  const s0 = spot(); if (!s0) return null;
  const ivp = (OC && OC.epm && OC.epm.atm_iv) || ((S.prices && S.prices.indices || {})['India VIX'] || {}).last || 14, live = open_();
  const mins = live ? Math.max(15, 930 - hm()) : 375, K = Math.max(12, Math.min(75, Math.round(mins / 5))), sdStep = s0 * ivp / 100 * Math.sqrt(mins / K / 375 / 252), sdT = sdStep * Math.sqrt(K);
  const c = callOf(), hit = c && c.hit && (c.direction === 'UP' || c.direction === 'DOWN') ? c.hit / 100 : 0.5, z = invN(hit) * (c && c.direction === 'DOWN' ? -1 : 1);
  const M = S.macro || {}, tone = M.news_tone || {}, trend = ((M.nifty || {}).chg_pct || 0);
  return { s0, ivp, mins, K, sdStep, sdT, drift: z * sdT / K, call: c, tone, trend, live };
}
function hbEnsure(m) {
  const key = m.K + '|' + Math.round(m.sdStep * 10);
  if (HB.key === key && HB.inc.length === HB.N) return;
  HB.key = key; HB.inc = [];
  for (let i = 0; i < HB.N; i++) { const a = new Float32Array(m.K); for (let k = 0; k < m.K; k++) a[k] = gauss(); HB.inc.push(a); }
}
function hbFrame(ts) {
  HB.raf = 0;
  if ($('t-co').hidden || document.hidden) return;
  const cv = $('hb-cv'); if (!cv) return;
  const m = hbModel(); const W = cv.clientWidth, H = cv.clientHeight, dpr = window.devicePixelRatio || 1;
  if (cv.width !== Math.round(W * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  if (!m) { g.fillStyle = '#8ea3c4'; g.font = '13px Inter,sans-serif'; g.fillText('Waiting for NIFTY prices…', 14, H / 2); HB.raf = requestAnimationFrame(hbFrame); return; }
  hbEnsure(m);
  for (let i = 0; i < HB.N; i++) { const a = HB.inc[i]; for (let j = 0; j < 2; j++) { const k = (rnd() * m.K) | 0; a[k] = a[k] * 0.94 + gauss() * 0.34; } }    // the heartbeat: every path keeps breathing
  const cs = candles(), dOf = (c) => new Date((c[0] + 19800) * 1000).toISOString().slice(0, 10), last = cs.length ? dOf(cs[cs.length - 1]) : '';
  const hist = cs.filter((c) => dOf(c) === last).map((c) => c[4]);
  const H0 = hist.length ? hist : [m.s0];
  const ends = [], paths = [];
  for (let i = 0; i < HB.N; i++) { let x = m.s0; const p = [x]; for (let k = 0; k < m.K; k++) { x += m.drift + HB.inc[i][k] * m.sdStep; p.push(x); } paths.push(p); ends.push(x); }
  let lo = Math.min(...H0, m.s0 - 2.2 * m.sdT), hi = Math.max(...H0, m.s0 + 2.2 * m.sdT); const pad = (hi - lo) * 0.06; lo -= pad; hi += pad;
  const top = W < 600 ? 56 : 36, xNow = W * 0.46, y = (v) => H - 26 - (v - lo) / (hi - lo) * (H - 26 - top), xf = (k) => xNow + (W - 58 - xNow) * k / m.K, xh = (i) => 10 + (xNow - 10) * i / Math.max(1, H0.length - 1);
  g.strokeStyle = 'rgba(79,140,255,.08)'; g.lineWidth = 1; for (let i = 1; i < 6; i++) { g.beginPath(); g.moveTo(0, i * H / 6); g.lineTo(W, i * H / 6); g.stroke(); }
  [[2, 'rgba(255,207,90,.10)'], [1, 'rgba(255,207,90,.18)']].forEach(([n, c]) => { g.fillStyle = c; g.beginPath(); g.moveTo(xNow, y(m.s0)); for (let k = 1; k <= m.K; k++) g.lineTo(xf(k), y(m.s0 + m.drift * k + n * m.sdStep * Math.sqrt(k))); for (let k = m.K; k >= 1; k--) g.lineTo(xf(k), y(m.s0 + m.drift * k - n * m.sdStep * Math.sqrt(k))); g.closePath(); g.fill(); });
  const bad = (m.tone.bad || 0) - (m.tone.good || 0), tsign = Math.sign(m.trend), fl = HB.flash > ts ? (HB.flash - ts) / 2500 : 0;
  for (let i = 0; i < HB.N; i++) {
    const p = paths[i], up = p[p.length - 1] >= m.s0, tr = tsign && Math.sign(p[Math.max(1, (m.K / 3) | 0)] - m.s0) === tsign;
    let a = 0.13 + (tr ? 0.12 : 0) + (up ? (bad < 0 ? 0.05 : 0) : (bad > 0 ? 0.05 : 0));
    g.strokeStyle = fl ? `rgba(255,190,80,${0.12 + fl * 0.4})` : up ? `rgba(45,227,165,${a})` : `rgba(255,95,117,${a})`; g.lineWidth = tr ? 1.3 : 0.8;
    g.beginPath(); g.moveTo(xf(0), y(p[0])); for (let k = 1; k < p.length; k++) g.lineTo(xf(k), y(p[k])); g.stroke();
  }
  const med = [...ends].sort((a, b) => a - b)[HB.N >> 1];
  g.setLineDash([5, 5]); g.strokeStyle = '#ffcf5a'; g.lineWidth = 1.4; g.beginPath(); g.moveTo(xNow, y(m.s0)); g.lineTo(xf(m.K), y(med)); g.stroke(); g.setLineDash([]);
  g.strokeStyle = '#4f8cff'; g.lineWidth = 2; g.beginPath(); H0.forEach((v, i) => { i ? g.lineTo(xh(i), y(v)) : g.moveTo(xh(i), y(v)); }); g.lineTo(xNow, y(m.s0)); g.stroke();
  const ph = ((ts - HB.t0) % 1100) / 1100, beat = ph < 0.12 ? Math.sin(ph / 0.12 * Math.PI) : ph > 0.22 && ph < 0.34 ? 0.6 * Math.sin((ph - 0.22) / 0.12 * Math.PI) : 0;
  g.fillStyle = 'rgba(45,227,165,' + (0.25 + 0.5 * beat) + ')'; g.beginPath(); g.arc(xNow, y(m.s0), 5 + 9 * beat, 0, 2 * Math.PI); g.fill(); g.fillStyle = '#e8eef9'; g.beginPath(); g.arc(xNow, y(m.s0), 3.5, 0, 2 * Math.PI); g.fill();
  g.fillStyle = '#8ea3c4'; g.font = '11px JetBrains Mono,monospace'; [hi - pad, (hi + lo) / 2, lo + pad].forEach((v) => g.fillText(fnum(v), W - 54, y(v) + 4));
  g.fillText(m.live ? 'now' : 'last', xNow - 12, H - 8); g.fillText(m.live ? '15:30' : 'next session', W - (m.live ? 44 : 86), H - 8);
  const above = ends.filter((v) => v >= m.s0).length, c = m.call;
  if (!HB.tx || ts - HB.tx > 400) {
    HB.tx = ts;
    $('hb-top').innerHTML = `NIFTY <b>${fnum(m.s0, 1)}</b> · <b>${above}</b> of 100 possible paths end above it ${m.live ? 'by 15:30' : 'next session'} · expected range <b>±${fnum(m.sdT)}</b>` +
      (c && c.direction ? ` · live call <b>${{ UP: '▲ up', DOWN: '▼ down', SIDEWAYS: '◆ no clear direction' }[c.direction] || ''}</b>${c.hit ? ` (right ${Math.round(c.hit)} in 100 in tests)` : ''}` : '') + (fl ? `<br><b style="color:#ffd27a">NEWS · ${HB.flashTxt}</b>` : '');
  }
  HB.raf = requestAnimationFrame(hbFrame);
}
function hbNews() {
  const M = S.macro || {}, a = (M.alerts || [])[0], n = (S.news || [])[S.news ? S.news.length - 1 : 0], key = (a ? a.key : '') + '|' + (n ? n.headline : '');
  if (HB.lastNews && key !== HB.lastNews) { HB.flash = performance.now() + 2500; HB.flashTxt = a && a.key === key.split('|')[0] ? a.title : (n ? String(n.headline).slice(0, 90) : ''); }
  HB.lastNews = key;
}
function hbStart() {
  if (!$('hb-cv')) return;
  if (!$('hb-leg').childElementCount) {
    $('hb-leg').replaceChildren(...[['#4f8cff', 'today so far'], ['rgba(45,227,165,.8)', 'paths ending higher'], ['rgba(255,95,117,.8)', 'paths ending lower'], ['#ffcf5a', 'middle path'], ['rgba(255,207,90,.4)', '1 and 2 standard deviations'], ['rgba(255,190,80,.9)', 'flash: news'], ['#cfe0ff', 'bold: paths that keep today\'s trend']].map(([c, t]) => { const s = E('span', ''); const i = E('i', ''); i.style.background = c; s.append(i, document.createTextNode(t)); return s; }));
  }
  if (!HB.t0) HB.t0 = performance.now();
  if (!HB.raf) HB.raf = requestAnimationFrame(hbFrame);
}
setInterval(hbNews, 2000);
document.addEventListener('visibilitychange', () => { if (!document.hidden && !$('t-co').hidden) hbStart(); });

/* ---------------- NIFTY Today: golden words + the chart's levels ---------------- */
function walls() {
  if (!OC || !OC.rows || !OC.rows.length) return null;
  const s0 = OC.spot, ce = OC.rows.filter((r) => r.k >= s0), pe = OC.rows.filter((r) => r.k <= s0);
  const mx = (a, k) => a.reduce((b, r) => ((r[k] || {}).oi || 0) > ((b && b[k] || {}).oi || 0) ? r : b, null);
  const tc = OC.rows.reduce((a, r) => a + ((r.ce || {}).oi || 0), 0), tp = OC.rows.reduce((a, r) => a + ((r.pe || {}).oi || 0), 0);
  const R = mx(ce, 'ce'), Sp = mx(pe, 'pe');
  return { res: R && R.k, sup: Sp && Sp.k, pcr: tc ? tp / tc : null };
}
function gwDraw() {
  if (!$('gw-list') || $('t-fno').hidden) return;
  const c = callOf(), M = S.macro || {}, ep = (OC && OC.epm) || {}, W = walls(), s0 = spot(), lines = [], dir = c ? c.direction : null;
  const big = { UP: ['CALLS ▲', 'up'], DOWN: ['PUTS ▼', 'down'] }[dir] || ['WAIT ◆', 'side'];
  const call = $('gw-call'); call.replaceChildren(E('span', 'big ' + big[1], big[0]), E('span', '', c ? `${c.headline}. ${c.measured || ''}` : 'The live call starts before 09:15 on market days.'));
  const h = hz(), mv = (ep.moves || {})[h], rg = (ep.ranges || {})[h];
  if (mv && rg) lines.push(`Expected range ${h === 'today' ? 'for the rest of today' : 'next session'}: <b>${fnum(rg[0])} – ${fnum(rg[1])}</b> (±${fnum(mv)} points, ATM IV ${ep.atm_iv}%). NIFTY ends inside it about two times in three.`);
  if (W && W.res && W.sup) lines.push(`Resistance <b>${fnum(W.res)}</b> (the most call open interest) · support <b>${fnum(W.sup)}</b> (the most put open interest).`);
  if (W && W.pcr) lines.push(`Put-call ratio <b>${W.pcr.toFixed(2)}</b>: ${W.pcr >= 1.2 ? 'far more puts written than calls, writers are defending the downside (supportive)' : W.pcr <= 0.8 ? 'far more calls written, writers are capping the upside (heavy)' : 'balanced: no strong push from option writers'}.`);
  if (OC && OC.rows && (dir === 'UP' || dir === 'DOWN')) { const r = epmRow(OC.atm), sd = dir === 'UP' ? 'ce' : 'pe', o = r && r[sd] || {}, e = (o.epm || {})[h]; if (e) lines.push(`If you buy: <b>NIFTY ${fnum(OC.atm)} ${sd.toUpperCase()}</b> near <b>${fnum(o.epm.px, 1)}</b> → EPM target <b>${fnum(e.target, 1)}</b>, stop <b>${fnum(e.stop, 1)}</b> (${inr(e.gain_rs)} vs ${inr(e.loss_rs)} a lot).`); }
  const I = M.implied || {}; if (I.nifty_pts != null && M.day === today()) lines.push(`World markets point to <b>${I.nifty_pts > 0 ? '+' : ''}${fnum(I.nifty_pts)}</b> NIFTY points since the last close; ${Math.abs(I.nifty_pts) < 20 ? 'a small push either way' : I.nifty_pts > 0 ? 'a tailwind for calls' : 'a headwind for calls'}.`);
  const vx = (S.prices && S.prices.indices || {})['India VIX']; if (vx && vx.last) lines.push(`India VIX <b>${fnum(vx.last, 2)}</b> (${pc(vx.chg_pct || 0)}): ${(vx.chg_pct || 0) > 3 ? 'traders expect bigger moves; take profits quickly' : (vx.chg_pct || 0) < -3 ? 'options are getting cheaper; time decay hurts buyers more' : 'calm: buyers need a real move to win'}.`);
  const ev = (M.events || []).filter((e) => e.status === 'today' || e.status === 'just out')[0]; if (ev) lines.push(`Big day: <b>${ev.title}</b> (${ev.when_text}). ${ev.playbook || ''}`);
  lines.push('Never buy options that expire today; exit at the EPM target or stop, not on hope (lessons from the masters study).');
  $('gw-list').innerHTML = lines.map((x) => `<li>${x}</li>`).join('');
  $('gw-note').textContent = 'rebuilt ' + new Date().toTimeString().slice(0, 5);
}
const _drawFC = typeof drawFC === 'function' ? drawFC : null;
window.drawFC = drawFC = function () {
  if (!window.LiveCharts || !S.lc) return; const c = (S.lc.charts || []).find((x) => x.id === 'fno'); if (!c) return;
  const V = FV && FV.day === today() ? FV : null, P = (V && V.prediction) || {}, X = (V && V.chart) || {}, W = walls(), ep = (OC && OC.epm) || {}, rg = (ep.ranges || {})[hz()];
  const extra = []; if (W && W.res) extra.push({ px: W.res, label: `Resistance ${fnum(W.res)} (call wall)`, kind: 'stop' }); if (W && W.sup) extra.push({ px: W.sup, label: `Support ${fnum(W.sup)} (put wall)`, kind: 'target' });
  if (rg) { extra.push({ px: rg[1], label: 'Expected high (EPM)', kind: 'ref' }); extra.push({ px: rg[0], label: 'Expected low (EPM)', kind: 'ref' }); }
  const ch = Object.assign({}, c, { id: 'fnoP', label: 'NIFTY 50' + (V ? (P.source ? ' · live call: ' : " · desk's call: ") + (P.direction === 'SIDEWAYS' ? 'no clear direction' : String(P.direction || '').toLowerCase()) : ''), levels: [...(c.levels || []), ...(X.levels || []), ...extra],
    trade: Object.assign({}, c.trade || {}, { forecast: [...((c.trade && c.trade.forecast) || []), ...(X.forecast || [])] }) }), data = { updated_at: S.lc.updated_at, charts: [ch] };
  if (!FCH) FCH = window.LiveCharts.mount($('fc-box'), { initial: 'fnoP', data }); else FCH.update(data);
  $('fcc-note').textContent = '1-minute candles · walls, expected range and the call drawn in · updated ' + String(S.lc.updated_at || '').slice(11, 16) + ' IST';
};
setInterval(() => { if (!$('t-fno').hidden) { gwDraw(); drawFC(); } }, 15000);

/* ---------------- World ---------------- */
const GROUP = { usdinr: 'Currency', dxy: 'Currency', brent: 'Energy', wti: 'Energy', mcx_crude: 'Energy', natgas: 'Energy', es: 'United States', nq: 'United States', us10y: 'United States', vix_us: 'United States', n225: 'Asia', hsi: 'Asia', sse: 'Asia', stoxx: 'Europe', gold: 'Metals', silver: 'Metals', copper: 'Metals' };
const GCOL = { Currency: '#29d3ee', Energy: '#f59e0b', 'United States': '#4f8cff', Asia: '#a78bfa', Europe: '#84cc16', Metals: '#ffcf5a' };
function spark(f) {
  const v = f.spark || []; if (v.length < 2) return '';
  const lo = Math.min(...v, f.ref || v[0]), hi = Math.max(...v, f.ref || v[0]), sp = (hi - lo) || 1, X = (i) => (i / (v.length - 1) * 200).toFixed(1), Y = (x) => (40 - (x - lo) / sp * 36).toFixed(1);
  const good = (BADK.has(f.key) ? -1 : 1) * ((f.chg_pct || 0)) >= 0, col = good ? '#2de3a5' : '#ff5f75';
  return `<svg viewBox="0 0 200 42" preserveAspectRatio="none"><line x1="0" x2="200" y1="${Y(f.ref || v[0])}" y2="${Y(f.ref || v[0])}" stroke="#2a3d60" stroke-dasharray="3 3"/><path d="M${v.map((x, i) => X(i) + ' ' + Y(x)).join('L')}" fill="none" stroke="${col}" stroke-width="1.8"/></svg>`;
}
function donut(items, center, sub) {
  const tot = items.reduce((a, x) => a + x.v, 0) || 1; let a0 = -Math.PI / 2; const R = 80, r = 52, cx = 100, cy = 100;
  const seg = items.map((x) => { const a1 = a0 + x.v / tot * 2 * Math.PI, la = a1 - a0 > Math.PI ? 1 : 0, p = (a, rr) => [cx + rr * Math.cos(a), cy + rr * Math.sin(a)];
    const [x0, y0] = p(a0, R), [x1, y1] = p(a1, R), [x2, y2] = p(a1, r), [x3, y3] = p(a0, r); const d = `M${x0} ${y0}A${R} ${R} 0 ${la} 1 ${x1} ${y1}L${x2} ${y2}A${r} ${r} 0 ${la} 0 ${x3} ${y3}Z`; a0 = a1; return `<path d="${d}" fill="${x.c}"><title>${x.t}</title></path>`; }).join('');
  return `<svg viewBox="0 0 200 200">${seg}<text x="100" y="100" text-anchor="middle" fill="#e8eef9" font-size="22" font-weight="700" font-family="JetBrains Mono,monospace">${center}</text>${String(sub).split('|').map((l, i) => `<text x="100" y="${118 + i * 12}" text-anchor="middle" fill="#8ea3c4" font-size="9.5">${l}</text>`).join('')}</svg>`;
}
function drawWorld() {
  if (!$('w-grid') || $('t-world').hidden) return;
  const M = S.macro || {}, F = (M.factors || []).filter((f) => f.last != null);
  $('w-note').textContent = (M.ref ? M.ref.label : '') + ' · updated ' + String(M.at || '').slice(0, 5) + ' IST';
  const eff = F.filter((f) => f.effect_pts != null && Math.abs(f.effect_pts) >= 1);
  const items = eff.map((f) => ({ v: Math.abs(f.effect_pts), c: f.effect_pts > 0 ? 'rgba(45,227,165,' + (0.45 + Math.min(0.5, Math.abs(f.effect_pts) / 80)) + ')' : 'rgba(255,95,117,' + (0.45 + Math.min(0.5, Math.abs(f.effect_pts) / 80)) + ')', t: `${f.name}: ${f.effect_pts > 0 ? '+' : ''}${fnum(f.effect_pts)} NIFTY points` }));
  const I = M.implied || {};
  $('w-donut').innerHTML = items.length ? donut(items, (I.nifty_pts > 0 ? '+' : '') + fnum(I.nifty_pts || 0), 'NIFTY points|from the world') : '<div class="empty">Waiting for world prices</div>';
  const good = [], bad = [];
  eff.forEach((f) => (f.effect_pts > 0 ? good : bad).push(`${f.name} ${pc(f.chg_pct)} → ${f.effect_pts > 0 ? '+' : ''}${fnum(f.effect_pts)} pts`));
  (M.themes || []).forEach((t) => { if (t.pos > t.neg) good.push(`${t.label}: ${t.pos} good headline${t.pos > 1 ? 's' : ''}`); else if (t.neg > t.pos) bad.push(`${t.label}: ${t.neg} bad headline${t.neg > 1 ? 's' : ''}`); });
  const ind = M.india || {}; (ind.sectors || []).filter((s) => Math.abs(s.chg_pct) >= 0.8).forEach((s) => (s.chg_pct > 0 ? good : bad).push(`${s.name} ${pc(s.chg_pct)}`));
  $('w-gb').innerHTML = `<div class="g"><h4>Good for Indian shares</h4><ul>${good.slice(0, 7).map((x) => `<li>${x}</li>`).join('') || '<li>Nothing strong right now</li>'}</ul></div><div class="b"><h4>Bad for Indian shares</h4><ul>${bad.slice(0, 7).map((x) => `<li>${x}</li>`).join('') || '<li>Nothing strong right now</li>'}</ul></div>`;
  const caut = []; (M.big_moves || []).forEach((b) => caut.push('⚠ ' + String(b.text).split(/\.\s/)[0])); F.filter((f) => f.stale).forEach((f) => caut.push('⏸ ' + f.name + ': not updating'));
  (M.events || []).filter((e) => e.status !== 'out' && e.status !== 'upcoming' || (e.countdown && /h|min/.test(e.countdown) && !/day/.test(e.countdown))).forEach((e) => caut.push('📅 ' + e.title + ' · ' + (e.countdown || e.status)));
  if (M.rupee_record) caut.push('⚠ Rupee at a record low: ' + M.rupee_record.value);
  $('w-caut').replaceChildren(...caut.slice(0, 8).map((x) => E('span', '', x)));
  const order = ['Currency', 'Energy', 'United States', 'Asia', 'Europe', 'Metals'];
  $('w-grid').innerHTML = F.slice().sort((a, b) => order.indexOf(GROUP[a.key] || 'Metals') - order.indexOf(GROUP[b.key] || 'Metals')).map((f) => {
    const g = GROUP[f.key] || 'Other', good_ = (BADK.has(f.key) ? -1 : 1) * (f.chg_pct || 0) >= 0;
    return `<div class="wc" style="--c:${GCOL[g] || '#4f8cff'}"><div class="n"><span>${f.name}</span><span>${g}</span></div><div class="v">${fnum(f.last, f.last < 1000 ? 2 : 0)} <span class="${good_ ? 'up' : 'down'}" style="font-size:12px">${f.chg_pct == null ? '' : pc(f.chg_pct)}</span></div>${spark(f)}<div class="e ${f.effect_pts > 0 ? 'up' : f.effect_pts < 0 ? 'down' : 'mut'}">${f.effect_pts == null ? (f.stale ? 'not updating' : 'watched') : (f.effect_pts > 0 ? '+' : '') + fnum(f.effect_pts) + ' NIFTY points'}</div></div>`;
  }).join('');
}
setInterval(drawWorld, 30000);

/* ---------------- Masters ---------------- */
let MS = null, MR = null;
async function msLoad() { if (!MS) [MS, MR] = await Promise.all([jfetch(RAWM + 'masters.json'), jfetch(RAWQ + 'masters.json')]); drawMasters(); }
function drawMasters() {
  if (!MS || $('t-masters').hidden) return;
  $('ms-note').textContent = 'public record and our own tests on real option prices · updated ' + (MS.updated || '');
  $('ms-market').innerHTML = `<div class="big">91%</div><div><b style="font-size:15px">${MS.market.headline}</b><div style="font-size:12.5px;color:#cbd6ea;margin-top:4px">${MS.market.facts.join(' ')}</div></div>`;
  const R = (MR && MR.results) || {}, T = MS.tests || {}, mx = Math.max(1, ...Object.values(R).map((x) => Math.abs(x.net_rs || 0)));
  $('ms-tests').innerHTML = '<div style="font-size:12px;color:var(--mut)">Each style tested on ' + ((MR && MR.period) || 'real NIFTY option prices') + ', 1 lot, after all costs:</div>' + Object.entries(T).map(([k, t]) => { const r = R[k] || {}, w = Math.abs(r.net_rs || 0) / mx * 50, pos = (r.net_rs || 0) >= 0;
    return `<div class="mt"><span>${t.name}</span><div class="bar"><i style="left:${pos ? 50 : 50 - w}%;width:${w}%;background:${pos ? '#2de3a5' : '#ff5f75'}"></i></div><b class="${pos ? 'up' : 'down'}">${r.net_rs != null ? sg(r.net_rs) : '—'}<br><span style="font-size:10.5px;color:var(--mut)">PF ${r.profit_factor ?? '—'} · ${r.win_rate ?? '—'}% won</span></b></div>`; }).join('');
  $('ms-grid').innerHTML = MS.traders.map((t) => { const r = R[t.tested] || {}, tn = (T[t.tested] || {}).name || '';
    return `<div class="mc"><h4>${t.name}</h4><div style="font-size:11.5px;color:var(--mut)">${t.type}</div><span class="bd ${t.badge}">${t.verdict}</span><p><b>Claimed:</b> ${t.claimed}</p><p><b>Record:</b> ${t.record}</p><p><b>Style:</b> ${t.style}</p><p><b>Profit came from:</b> ${t.drivers_profit}</p><p><b>Losses came from:</b> ${t.drivers_loss}</p>` +
      (r.trades ? `<p><b>Style tested:</b> ${tn}: PF ${r.profit_factor}, ${r.win_rate}% won, ${sg(r.net_rs)} over ${r.trades} trades.</p>` : '') + `<div class="src">${(t.sources || []).map((u) => { let h = 'source'; try { h = new URL(u).hostname.replace(/^www\./, ''); } catch (e) {} return `<a href="${u}" target="_blank" rel="noopener">${h}</a>`; }).join('')}</div></div>`; }).join('');
  $('ms-lessons').innerHTML = MS.lessons.map((l) => `<div class="ml"><span>${l.kind === 'good' ? '✅' : '⛔'}</span><div><b>${l.from}:</b> ${l.lesson}<div class="rl">Our rule: ${l.rule}</div></div></div>`).join('');
}

/* ---------------- Autonomous lab: strategies replayed on NIFTY ---------------- */
const LAB = { D: null, i: 0, timer: 0, specs: [], loading: false };
async function labStart() {
  if (LAB.loading || $('t-bt').hidden) return;
  if (!LAB.D) {
    LAB.loading = true; $('lab2-note').textContent = 'loading NIFTY history…';
    try { await btInit(); for (let k = 0; k < 60 && !BTmeta && BTinit; k++) await new Promise((r) => setTimeout(r, 500)); if (!BTmeta || !BTmeta.browser_files) throw new Error('the 1-minute data is not published yet');
      const ys = Object.keys(BTmeta.browser_files).sort().slice(-2), parts = (await Promise.all(ys.map(btYear))).filter(Boolean); if (!parts.length) throw new Error('no years available');
      LAB.D = BT.concat(parts); } catch (e) { $('lab2-note').textContent = 'could not load the NIFTY history: ' + e.message; LAB.loading = false; return; }
    LAB.loading = false;
  }
  const R = S.rs || {}; LAB.specs = ((R.swing || {}).top || []).map((x) => ({ spec: x.spec, label: x.label, m: x.m }));
  if (!LAB.specs.length) { $('lab2-note').textContent = 'waiting for the lab\'s results'; return; }
  const sw = R.swing || {};
  $('lab-head').innerHTML = `<b>The lab never stops</b><span>last run ${String(R.generatedAt || '').slice(0, 16).replace('T', ' ')} UTC</span><span>${(R.agents || []).reduce((a, x) => a + (x.strategies || 0), 0)} intraday + ${sw.tried || 0} multi-day strategies tested</span><span>${sw.passTest || 0} passed all three periods (random entries: ${(sw.random || {}).passTest || 0} of ${(sw.random || {}).tried || 0})</span>`;
  $('lab-strip').replaceChildren(...LAB.specs.map((x, i) => { const b = E('button', i === LAB.i ? 'on' : '', '#' + (i + 1) + ' ' + x.label.split(' · ')[0]); b.title = x.label; b.onclick = () => { LAB.i = i; labDraw(); labRotate(); }; return b; }));
  labDraw(); labRotate();
}
function labRotate() { clearInterval(LAB.timer); LAB.timer = setInterval(() => { if ($('t-bt').hidden) { clearInterval(LAB.timer); return; } LAB.i = (LAB.i + 1) % LAB.specs.length; labDraw(); }, 9000); }
function labDraw() {
  const x = LAB.specs[LAB.i]; if (!x || !LAB.D) return;
  [...$('lab-strip').children].forEach((b, i) => b.classList.toggle('on', i === LAB.i));
  let R; try { R = BT.runSwing(LAB.D, x.spec, {}); } catch (e) { $('lab2-note').textContent = 'replay failed: ' + e.message; return; }
  const B = LAB.D._bars[x.spec.tf || 60], A = (B._x || {}).A || [], N = B.n || B.c.length, from = Math.max(0, N - 6 * 45), cv = $('lab-cv'), W = cv.clientWidth, H = cv.clientHeight, dpr = window.devicePixelRatio || 1;
  cv.width = W * dpr; cv.height = H * dpr; const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  const T = R.trades.filter((t) => t.i1 >= from), cl_ = B.c.slice(from); let lo = Math.min(...cl_), hi = Math.max(...cl_);
  T.forEach((t) => { if (t.stop0) { lo = Math.min(lo, t.stop0); hi = Math.max(hi, t.stop0); } }); const pad = (hi - lo) * 0.08; lo -= pad; hi += pad;
  const X = (i) => 8 + (W - 66) * (i - from) / Math.max(1, N - 1 - from), Y = (v) => H - 20 - (v - lo) / (hi - lo) * (H - 36);
  g.strokeStyle = 'rgba(79,140,255,.08)'; for (let k = 1; k < 5; k++) { g.beginPath(); g.moveTo(0, k * H / 5); g.lineTo(W, k * H / 5); g.stroke(); }
  g.strokeStyle = '#4f8cff'; g.lineWidth = 1.4; g.beginPath(); for (let i = from; i < N; i++) { i === from ? g.moveTo(X(i), Y(B.c[i])) : g.lineTo(X(i), Y(B.c[i])); } g.stroke();
  T.forEach((t) => {
    const i0 = Math.max(from, t.i0), i1 = Math.min(N - 1, t.i1), win = t.net > 0, col = win ? '#2de3a5' : '#ff5f75', s = t.side;
    if (t.i0 >= from && A[t.i0 - 1]) { const a = A[t.i0 - 1], n = Math.max(2, t.i1 - t.i0); g.fillStyle = 'rgba(255,207,90,.08)'; g.beginPath(); g.moveTo(X(i0), Y(t.entry)); for (let k = 1; k <= n; k++) g.lineTo(X(Math.min(N - 1, t.i0 + k)), Y(t.entry + s * 0.25 * a * k + a * Math.sqrt(k))); for (let k = n; k >= 1; k--) g.lineTo(X(Math.min(N - 1, t.i0 + k)), Y(t.entry + s * 0.25 * a * k - a * Math.sqrt(k))); g.closePath(); g.fill(); }
    if (t.stop0) { g.setLineDash([4, 4]); g.strokeStyle = 'rgba(255,95,117,.7)'; g.beginPath(); g.moveTo(X(i0), Y(t.stop0)); g.lineTo(X(i1), Y(t.stop0)); g.stroke(); g.setLineDash([]); }
    g.strokeStyle = col; g.lineWidth = 2; g.beginPath(); g.moveTo(X(i0), Y(t.entry)); g.lineTo(X(i1), Y(t.exit)); g.stroke();
    g.fillStyle = s > 0 ? '#2de3a5' : '#ff5f75'; g.beginPath(); const ex = X(i0), ey = Y(t.entry); if (s > 0) { g.moveTo(ex, ey - 8); g.lineTo(ex - 6, ey + 3); g.lineTo(ex + 6, ey + 3); } else { g.moveTo(ex, ey + 8); g.lineTo(ex - 6, ey - 3); g.lineTo(ex + 6, ey - 3); } g.fill();
    g.fillStyle = col; g.beginPath(); g.arc(X(i1), Y(t.exit), 4, 0, 2 * Math.PI); g.fill();
  });
  g.fillStyle = '#8ea3c4'; g.font = '11px JetBrains Mono,monospace'; [hi - pad, (hi + lo) / 2, lo + pad].forEach((v) => g.fillText(fnum(v), W - 54, Y(v) + 4));
  const S_ = R.stats || {}, w = T.filter((t) => t.net > 0).length;
  $('lab2-note').innerHTML = `<b style="color:var(--fg)">${x.label}</b> · last 45 sessions: ${T.length} trades, ${w} won · whole history: ${S_.trades} trades, PF ${S_.profitFactor == null ? '—' : S_.profitFactor === Infinity ? '∞' : S_.profitFactor.toFixed(2)}, ${S_.winRate == null ? '—' : S_.winRate.toFixed(0)}% won · ▲▼ entry · ● exit · dashed: stop · gold cone: expected move from entry`;
}

/* ---------------- Audit: where the money came from ---------------- */
function bars(rows, title, fmt) {
  if (!rows.length) return `<div><h4>${title}</h4><div class="empty">No closed trades yet</div></div>`;
  const mx = Math.max(1, ...rows.map((r) => Math.abs(r.v))), h = 22 * rows.length + 10, C = 210, M = 78;
  return `<div><h4>${title}</h4><svg viewBox="0 0 360 ${h}">${rows.map((r, i) => { const w = Math.abs(r.v) / mx * M, y = 6 + i * 22, pos = r.v >= 0; return `<text x="0" y="${y + 13}" fill="#cbd6ea" font-size="11">${String(r.k).slice(0, 19)}</text><rect x="${pos ? C : C - w}" y="${y + 3}" width="${Math.max(1, w)}" height="13" rx="3" fill="${pos ? '#2de3a5' : '#ff5f75'}"/><text x="358" y="${y + 13}" fill="${pos ? '#5ff0b9' : '#ff8fa3'}" font-size="10.5" text-anchor="end" font-family="JetBrains Mono,monospace">${fmt(r.v)}</text>`; }).join('')}<line x1="${C}" x2="${C}" y1="0" y2="${h}" stroke="#2a3d60"/></svg></div>`;
}
function inst(t) { if (t.desk !== 'FNO') return 'Stocks'; const k = [...new Set((t.legs || []).map((l) => l.kind))]; return k.length > 1 ? 'Call + put' : k[0] === 'CE' ? 'Calls' : k[0] === 'PE' ? 'Puts' : 'F&O other'; }
function drawAudit2() {
  if (!$('au2') || $('t-audit').hidden) return;
  const T = (S.trades || []).filter((t) => (t.desk === 'FNO' || t.desk === 'EQUITY') && (t.status === 'WIN' || t.status === 'LOSS'));
  const by = (f) => { const m = {}; T.forEach((t) => { const k = f(t); m[k] = (m[k] || 0) + (+t.pnl_rs || 0); }); return Object.entries(m).map(([k, v]) => ({ k, v })); };
  const ins = by(inst).sort((a, b) => b.v - a.v), str = by((t) => String(t.strategy || '').replace(/_/g, ' ')).sort((a, b) => b.v - a.v).slice(0, 10), days = by((t) => t.day).sort((a, b) => a.k.localeCompare(b.k)).slice(-14);
  const cnt = {}; T.forEach((t) => { const k = inst(t); cnt[k] = (cnt[k] || 0) + 1; }); const pal = { Calls: '#2de3a5', Puts: '#ff5f75', 'Call + put': '#ffcf5a', Stocks: '#4f8cff', 'F&O other': '#a78bfa' };
  const tot = T.reduce((a, t) => a + (+t.pnl_rs || 0), 0);
  $('au2-note').textContent = `${T.length} closed paper trades · net ${sg(Math.round(tot))}`;
  $('au2').innerHTML = `<div><h4>Trades by instrument</h4>${donut(Object.entries(cnt).map(([k, v]) => ({ v, c: pal[k] || '#8ea3c4', t: `${k}: ${v} trades` })), String(T.length), 'closed|trades')}<div style="font-size:11.5px;color:var(--mut);text-align:center">${Object.entries(cnt).map(([k, v]) => `<span style="color:${pal[k]}">●</span> ${k} ${v}`).join(' · ')}</div></div>` +
    bars(ins, 'P/L by instrument', (v) => sg(Math.round(v))) + bars(days.map((d) => ({ k: d.k.slice(5), v: d.v })), 'P/L by day (last 14)', (v) => sg(Math.round(v))) + bars(str, 'P/L by strategy', (v) => sg(Math.round(v)));
  const rt = S.rt || [];
  $('rt-note').textContent = rt.length ? `${rt.length} filled orders kept since INDmoney was connected` : 'appears once INDmoney is connected';
  $('rt-t').tBodies[0].replaceChildren(...(rt.length ? rt.slice(0, 60).map((o) => { const tr = E('tr'); tr.append(E('td', 'num', o.day || ''), E('td', 'num', o.time || ''), E('td', '', o.name || ''), E('td', o.side === 'BUY' ? 'up' : 'down', o.side || ''), E('td', 'r num', fnum(o.filled || o.qty)), E('td', 'r num', o.price || '—'), E('td', '', o.status || '')); return tr; })
    : [(() => { const r = E('tr'), c = E('td', 'empty', 'No INDmoney trades recorded yet'); c.colSpan = 7; r.appendChild(c); return r; })()]));
}

/* ---------------- tabs ---------------- */
const NEW = ['oc', 'world', 'masters', 'live'], _setTab = setTab;
window.setTab = setTab = function (t) {
  _setTab(t);
  NEW.forEach((k) => { const el = $('t-' + k); if (el) el.hidden = k !== t; });
  document.querySelectorAll('#nav button').forEach((b) => b.classList.toggle('on', b.dataset.t === t));
  if (t === 'over') { drawOv(); }
  if (t === 'co') { hbStart(); lcLoad2(); }
  if (t === 'fno') { gwDraw(); }
  if (t === 'oc') { fnoLoad(true); }
  if (t === 'world') { drawWorld(); }
  if (t === 'masters') { msLoad(); }
  if (t === 'bt') { setTimeout(labStart, 300); }
  if (t === 'audit') { drawAudit2(); }
  if (t === 'live') { drawLive(); }
  if (location.hash !== '#' + t) history.replaceState(null, '', '#' + t);
};
document.querySelectorAll('#nav button').forEach((b) => (b.onclick = () => setTab(b.dataset.t)));
const TABS = ['co', 'over', 'fno', 'oc', 'world', 'bt', 'masters', 'audit', 'live'], route = () => { const h = (location.hash || '').slice(1); setTab(TABS.includes(h) ? h : 'co'); };
route(); window.addEventListener('hashchange', route);
const _mv = typeof mvLoad === 'function' ? mvLoad : null;
setInterval(() => { if (!$('t-world').hidden) drawWorld(); if (!$('t-fno').hidden) gwDraw(); if (!$('t-over').hidden) drawMoves(); }, 10000);
})();

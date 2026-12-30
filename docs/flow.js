/* Desk TV · Your rule: the 50 stocks and the option flow decide calls or puts.
   The same arithmetic as backend/flow_agent.py (tests/test_flow_agent_js.py checks they agree), run in the browser on the two files the
   engine publishes every minute (nifty50.json, fno_chain.json), so the panel is live even before the engine runs the rule itself.
   When trade_call.json carries the engine's own read (`flow`), the panel shows that one, with its live record on real option prices.
   A suggestion screen only: nothing here places an order. */
const FLW = (() => {
  const W_MIN = 60, TOP_MIN = 6, FLOW_MIN = 0.2, M15_MAX_AGAINST = 0.1, BAND = 300, STRONG_W = 70, STRONG_FLOW = 0.5;
  const r1 = (x) => Math.round(x * 10) / 10, r3 = (x) => Math.round(x * 1000) / 1000;
  function breadth(n50) {
    const st = ((n50 || {}).stocks || []).filter((s) => s.w != null && s.chg != null);
    if (st.length < 40) return null;
    const tot = st.reduce((a, s) => a + +s.w, 0) || 1, up = st.filter((s) => +s.chg > 0), dn = st.filter((s) => +s.chg < 0);
    const top = [...st].sort((a, b) => +b.w - +a.w).slice(0, 10);
    return { w_up: r1(100 * up.reduce((a, s) => a + +s.w, 0) / tot), w_down: r1(100 * dn.reduce((a, s) => a + +s.w, 0) / tot), up: up.length, down: dn.length, seen: st.length,
      top10_up: top.filter((s) => +s.chg > 0).length, top10_down: top.filter((s) => +s.chg < 0).length,
      top10: top.map((s) => ({ sym: s.sym, w: s.w, chg: s.chg, pts: s.pts })), pts: r1(st.reduce((a, s) => a + (+s.pts || 0), 0)) };
  }
  function kind(doi, ltp, cp) { if (!doi || !ltp || !cp || ltp === cp) return null; return doi > 0 ? (ltp > cp ? 'long build-up' : 'short build-up') : (ltp > cp ? 'short covering' : 'long unwinding'); }
  function flow(chain, band = BAND) {
    const rows = (chain || {}).rows || [], spot = +((chain || {}).spot || 0);
    if (!rows.length || !spot) return null;
    const add = { CE: 0, PE: 0 }, vol = { CE: 0, PE: 0 }, by = {};
    rows.forEach((r) => {
      if (Math.abs(+(r.k || 0) - spot) > band) return;
      ['CE', 'PE'].forEach((side) => {
        const o = r[side.toLowerCase()] || {}, d = +(o.doi || 0);
        add[side] += d; vol[side] += +(o.vol || 0);
        const k = kind(d, +(o.ltp || 0), +(o.cp || 0)); if (k) by[side + ' ' + k] = (by[side + ' ' + k] || 0) + Math.abs(d);
      });
    });
    const den = Math.abs(add.PE) + Math.abs(add.CE), vden = vol.CE + vol.PE;
    if (!den || !vden) return null;
    const writers = (add.PE - add.CE) / den, volume = (vol.CE - vol.PE) / vden;
    return { score: r3((writers + volume) / 2), writers: r3(writers), volume: r3(volume), put_oi_added: Math.round(add.PE), call_oi_added: Math.round(add.CE),
      put_call_volume: vol.CE ? Math.round(100 * vol.PE / vol.CE) / 100 : null, buildup: by, band };
  }
  function read(n50, chain) {
    const b = breadth(n50), f = flow(chain), m = ((n50 || {}).volume || {}).move15_pct, m15 = m != null ? +m : null;
    const out = { fire: false, direction: 'NONE', strength: 'none', breadth: b, flow: f, m15, missing: [] };
    if (!b || !f) { out.why = 'Waiting for the 50 stocks and the option chain.'; out.missing = ['data']; return out; }
    const lean = b.w_up >= b.w_down ? 'UP' : 'DOWN', s = lean === 'UP' ? 1 : -1, w = lean === 'UP' ? b.w_up : b.w_down, t10 = lean === 'UP' ? b.top10_up : b.top10_down;
    const miss = [];
    if (w < W_MIN) miss.push(`only ${Math.round(w)}% of NIFTY's weight is ${lean === 'UP' ? 'rising' : 'falling'} (needs ${W_MIN}%)`);
    if (t10 < TOP_MIN) miss.push(`only ${t10} of the 10 heaviest are ${lean === 'UP' ? 'rising' : 'falling'} (needs ${TOP_MIN})`);
    if (s * f.score < FLOW_MIN) miss.push(`the option flow is ${(f.score >= 0 ? '+' : '') + f.score.toFixed(2)} (needs ${s > 0 ? '+' : '-'}${FLOW_MIN.toFixed(2)} or ${s > 0 ? 'more' : 'less'})`);
    if (m15 != null && s * m15 < -M15_MAX_AGAINST) miss.push(`the future is ${s > 0 ? 'falling' : 'rising'} right now (${(m15 >= 0 ? '+' : '') + m15.toFixed(2)}% in 15 minutes)`);
    out.lean = lean; out.missing = miss;
    if (miss.length) { out.why = 'No trade: ' + miss.join('; ') + '.'; return out; }
    out.fire = true; out.direction = lean; out.strength = w >= STRONG_W && s * f.score >= STRONG_FLOW ? 'strong' : 'fired';
    out.why = (lean === 'UP' ? 'BUY CALLS' : 'BUY PUTS') + `: ${Math.round(w)}% of NIFTY's weight ${lean === 'UP' ? 'rising' : 'falling'}, ${t10} of the 10 heaviest, option flow ${(f.score >= 0 ? '+' : '') + f.score.toFixed(2)}.`;
    return out;
  }
  const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' '), dmy = (d) => (String(d || '').length >= 10 ? +String(d).slice(8, 10) + ' ' + MON[+String(d).slice(5, 7) - 1] : String(d || ''));
  /* the rule at a moment (now = {day: 'YYYY-MM-DD', hm: 'HH:MM', wd: 0-6} in IST), as flow_agent.session_read: never fires on a closed market */
  function session(n50, chain, now) {
    const fresh = (n50 || {}).day === now.day && (chain || {}).day === now.day, hours = now.wd >= 1 && now.wd <= 5 && now.hm >= '09:15' && now.hm <= '15:30';
    if (hours && fresh) return Object.assign(read(n50, chain), { state: 'live' });
    const lr = (n50 || {}).stocks && (chain || {}).rows ? read(n50, chain) : null;
    let last = null;
    if (lr && lr.breadth && lr.flow) {
      const side = lr.fire ? lr.direction : lr.lean;
      last = { day: n50.day, at: String(n50.at || '').slice(0, 5), fire: lr.fire, direction: lr.direction, lean: lr.lean, said: lr.fire ? (side === 'UP' ? 'calls' : 'puts') : 'no trade', why: lr.why, breadth: lr.breadth, flow: lr.flow, m15: lr.m15 };
    }
    const state = hours ? 'waiting' : 'closed';
    let why = state === 'waiting' ? 'No live data for today yet (a market holiday, or the feeds are late): your rule does not fire without it.'
      : 'Market closed: your rule reads the 50 stocks and the option money again from 09:15 on the next market day.';
    if (last) why += ` Its last read (${dmy(last.day)} ${last.at}) said ${last.said}: nothing is bought on it.`;
    return { fire: false, direction: 'NONE', strength: 'none', state, missing: [state === 'closed' ? 'market closed' : "today's live data"], breadth: null, flow: null, m15: null, last, why };
  }
  /* may a desk buy this side now (flow_agent.allows): the rule fired that way, 09:45-14:45, not on expiry day */
  function allows(rule, side, now, expiry) {
    const want = side > 0 ? 'calls' : side < 0 ? 'puts' : 'both sides';
    if (!side) return [false, 'your rule buys one side only'];
    if (expiry && expiry === now.day) return [false, "expiry day: your rule's desks buy nothing that expires today"];
    if (!(now.hm >= '09:45' && now.hm <= '14:45')) return [false, "outside your rule's buying hours (09:45-14:45)"];
    if (!rule || !rule.fire) return [false, `your rule is not saying ${want}` + ((rule || {}).missing && rule.missing.length ? ': ' + rule.missing.join('; ') : '')];
    if ((rule.direction === 'UP' ? 1 : -1) !== side) return [false, `your rule says ${rule.direction === 'UP' ? 'calls' : 'puts'}, not ${want}`];
    return [true, `your rule says ${want}`];
  }
  const istNow = () => { const d = new Date(Date.now() + 5.5 * 3600e3); return { day: d.toISOString().slice(0, 10), hm: d.toISOString().slice(11, 16), wd: d.getUTCDay() }; };
  return { breadth, flow, read, session, allows, istNow, dmy, W_MIN, TOP_MIN, FLOW_MIN };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = FLW;
if (typeof window !== 'undefined') window.FLW = FLW;      /* every card reads the desk's one call from here (const is not a window property) */

if (typeof document !== 'undefined') (() => {
  const css = `
.fl{padding:13px 16px 12px;border-bottom:1px solid #1a2a48;background:radial-gradient(900px 240px at 50% -60%,rgba(45,227,165,.10),transparent),rgba(6,14,28,.6)}
.fl.old .fl-b{box-shadow:none;opacity:.6}
.fl.down{background:radial-gradient(900px 240px at 50% -60%,rgba(255,95,117,.12),transparent),rgba(6,14,28,.6)}
.fl-top{display:flex;gap:10px;align-items:center;flex-wrap:wrap;justify-content:space-between}.fl-at{font-size:11.5px;color:var(--mut)}
.fl-h{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:6px 0 4px}.fl-b{font:800 18px var(--mono,monospace);letter-spacing:1px;padding:6px 14px;border-radius:10px;border:1px solid #2c3b58;color:#cbd6ea;background:rgba(13,26,51,.8)}
.fl-b.up{color:#04140d;background:#2de3a5;border-color:#2de3a5;box-shadow:0 0 18px rgba(45,227,165,.45)}.fl-b.down{color:#fff;background:#ff5f75;border-color:#ff5f75;box-shadow:0 0 18px rgba(255,95,117,.45)}
.fl-why{font-size:13px;color:#d6e0f2;line-height:1.5;flex:1;min-width:240px}
.fl-g{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:9px;margin-top:8px}
.fl-g>div{background:rgba(13,26,51,.75);border:1px solid #1d2f52;border-radius:10px;padding:8px 10px}.fl-g small{display:block;font-size:10.5px;letter-spacing:.8px;text-transform:uppercase;color:var(--mut);margin-bottom:4px}
.fl-bar{display:flex;height:10px;border-radius:6px;overflow:hidden;background:#1d2f52;margin:4px 0}.fl-bar i{display:block;height:100%}.fl-bar .u{background:#2de3a5}.fl-bar .d{background:#ff5f75}
.fl-t{font-size:12px;color:#b8c7e0;line-height:1.45}.fl-t b{color:#e8eef9}.fl-chips{display:flex;flex-wrap:wrap;gap:4px;margin-top:4px}
.fl-chips span{font:11px var(--mono,monospace);padding:2px 6px;border-radius:6px;border:1px solid #2c3b58}.fl-chips .u{color:#8ff0bf;border-color:#1f6b4a}.fl-chips .d{color:#ffb3bf;border-color:#7a2d3a}
.fl-ok{color:#8ff0bf}.fl-no{color:#ffb3bf}.fl-chk{font-size:12px;line-height:1.6;color:#cbd6ea;margin:0;padding-left:0;list-style:none}
.fl-rec{font-size:12px;color:#b8c7e0;margin-top:8px;line-height:1.5}.fl-foot{font-size:11px;color:var(--dim);margin-top:6px}
.fl-b.lean-up{color:#8ff0bf;border-color:#1f6b4a}.fl-b.lean-down{color:#ffb3bf;border-color:#7a2d3a}
.fl-acct{font-size:12.5px;color:#d6e0f2;margin:2px 0 4px;padding:6px 10px;border-left:3px solid #ffd27a;background:rgba(255,210,122,.06);border-radius:6px}
.fl-ag{margin-top:9px;background:rgba(13,26,51,.75);border:1px solid #1d2f52;border-radius:10px;padding:8px 10px}.fl-ag small{display:block;font-size:10.5px;letter-spacing:.8px;text-transform:uppercase;color:var(--mut);margin-bottom:4px}
.fl-ar{display:grid;grid-template-columns:minmax(0,1.3fr) 70px 92px minmax(0,1.6fr);gap:6px;font-size:12px;color:#cbd6ea;padding:3px 0;border-top:1px solid rgba(29,47,82,.6);align-items:baseline}
.fl-ar>span{text-align:left;min-width:0}.fl-ar .ln.up{color:#8ff0bf}.fl-ar .ln.down{color:#ffb3bf}.fl-ar .y{color:#8ff0bf}.fl-ar .n{color:#ffb3bf}.fl-ar .r{color:var(--mut);font-size:11px}
@media(max-width:640px){.fl-ar{grid-template-columns:1fr auto auto}.fl-ar .r{grid-column:1/-1}}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const F = { n50: null, chain: null, chainAt: 0, key: '' };
  const jget = async (f) => { try { return typeof get === 'function' ? await get(f) : null; } catch (e) { return null; } };
  const f0 = (v) => Math.round(v).toLocaleString('en-IN'), sg = (v, d = 2) => (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(d), M = (x) => (x >= 0 ? '+' : '−') + (Math.abs(x) / 1e6).toFixed(1) + 'M';
  const chainNow = () => (typeof OC !== 'undefined' && OC ? OC : F.chain);
  /* THE desk's call, for every card on the dashboard: your rule, from the engine when its read is fresh, else read here from the same two files */
  function verdict() {
    const tc = (typeof S !== 'undefined' && S.tc) || {}, eng = tc.flow, now = FLW.istNow(), ch = chainNow();
    const fresh = !!(eng && eng.state && tc.at && Date.now() - Date.parse(tc.at) < 5 * 60000);
    const R = fresh ? eng : (F.n50 || ch ? FLW.session(F.n50, ch, now) : null);
    if (!R) return null;
    const sd = R.direction === 'UP' ? 1 : R.direction === 'DOWN' ? -1 : 0, side = R.fire ? (sd > 0 ? 'calls' : 'puts') : null;
    let ok, why;
    if (fresh && eng.buy_ok != null) { ok = !!eng.buy_ok; why = eng.buy_why || ''; } else { [ok, why] = FLW.allows(R, sd, now, (ch || {}).expiry); ok = ok && R.state === 'live'; }
    const T2 = tc.trend, hm2 = now.hm;                               /* since 23 Dec a BUY also needs the 2-hour call the same way (backend/trend_call.py) */
    const wait2 = !!(fresh && T2 && R.fire && ok && !(T2.buy && T2.side === sd && hm2 <= (T2.late || '99:99')));
    if (wait2) { ok = false; why = T2.side === sd && T2.buy ? `${T2.flip ? 'the switch' : 'the 2-hour call'} bought at ${T2.at}: too late to chase` : T2.fired ? 'today\'s 2-hour call is not a BUY with it' : `the 2-hour call has not fired with it${T2.score != null ? ` (reads ${T2.score >= 0 ? '+' : '−'}${Math.abs(T2.score).toFixed(2)}, needs ${sd > 0 ? '+' : '−'}0.50)` : ''}`; }
    let word, cls, short;
    const L = R.last;
    if (R.state === 'closed') { word = 'MARKET CLOSED'; cls = ''; short = 'market closed' + (L ? ` · last read ${FLW.dmy(L.day)} ${L.at} said ${L.said}` : '') + ' · reads again from 09:15'; }
    else if (R.state === 'waiting') { word = 'NO DATA YET'; cls = ''; short = 'no live data for today yet: no trade'; }
    else if (R.fire && ok) { word = 'BUY ' + side.toUpperCase(); cls = sd > 0 ? 'up' : 'down'; short = `BUY ${side.toUpperCase()}`; }
    else if (R.fire) {
      const tag = wait2 ? 'WAIT' : /hours/.test(why) ? (now.hm < '09:45' ? 'FROM 09:45' : 'NO NEW BUYS') : /expiry/.test(why) ? 'EXPIRY DAY' : 'NOT NOW';
      word = `${side.toUpperCase()} · ${tag}`; cls = 'lean-' + (sd > 0 ? 'up' : 'down'); short = `says ${side}, but ${why}`;
    } else { word = 'NO TRADE'; cls = ''; short = 'no trade: ' + ((R.missing || [])[0] || 'waiting'); }
    return { R, fresh, ok, why, word, cls, short, side, live: R.state === 'live' };
  }
  FLW.verdict = verdict;
  function agentsBox() {
    const A = ((typeof S !== 'undefined' && S.tc) || {}).agents, box = E('div', 'fl-ag');
    if (!A) { box.append(E('small', '', 'Are the agents with your rule?'), E('div', 'fl-t', "The engine lists each agent's view against your rule from its next update.")); return box; }
    const op = A.opinions || [], fired = A.side !== 'NONE';
    box.append(E('small', '', fired ? `Are the agents with your rule? ${A.agree} agree · ${A.against} against · opinions only: none of them buys` : `What the other agents think · your rule ${A.lean !== 'NONE' ? 'leans ' + (A.lean === 'UP' ? 'calls' : 'puts') + ' but ' : ''}is not firing, so nothing is bought`));
    op.forEach((o) => {
      const r = E('div', 'fl-ar');
      r.append(E('span', '', o.name), E('span', 'ln ' + (o.lean === 'UP' ? 'up' : o.lean === 'DOWN' ? 'down' : ''), o.lean === 'UP' ? '▲ up' : o.lean === 'DOWN' ? '▼ down' : '◆ no view'),
        E('span', o.agrees === true ? 'y' : o.agrees === false ? 'n' : 'r', o.agrees === true ? '✓ with you' : o.agrees === false ? '✗ against' : '—'), E('span', 'r', [o.record, o.says].filter(Boolean).join(' · ')));
      box.append(r);
    });
    if (!op.length) box.append(E('div', 'fl-t', 'No other agent has a view for this session yet.'));
    const dk = E('div', 'fl-t'); dk.style.marginTop = '6px';
    dk.innerHTML = '<b>Desks that buy options:</b> ' + (A.desks || []).map((d) => `${d.name}: ${d.status}`).join(' · ');
    box.append(dk);
    return box;
  }
  function draw() {
    const box = $('tv-flow'); if (!box) return;
    const V = verdict(); if (!V) { box.replaceChildren(E('div', 'tv-k gold', 'Your rule · the 50 stocks and the option flow decide calls or puts'), E('div', 'fl-t', 'Waiting for the 50 stocks and the option chain.')); return; }
    const R = V.R, ch = chainNow(), Ld = R.last;
    box.className = 'fl' + (V.cls === 'down' ? ' down' : '') + (V.live ? '' : ' old');
    const els = [];
    const top = E('div', 'fl-top');
    top.append(E('span', 'tv-k gold', 'Your rule · the desk\'s only call: the 50 stocks and the option flow decide calls or puts'),
      E('span', 'fl-at', !V.live ? (Ld ? `${R.state === 'closed' ? 'market closed' : 'no data yet'} · the last read, ${FLW.dmy(Ld.day)} at ${Ld.at} IST` : 'market closed') : `${V.fresh ? 'the engine\'s read' : 'read live in this browser'} · stocks ${(F.n50 || {}).at || '—'} · chain ${(ch || {}).at || '—'} IST`));
    els.push(top);
    const h = E('div', 'fl-h');
    h.append(E('span', 'fl-b ' + V.cls, V.word));
    const atm = ch && ch.rows ? ch.rows.find((r) => +r.k === +ch.atm) : null, sk = V.side === 'calls' ? 'ce' : V.side === 'puts' ? 'pe' : null, o = atm && sk ? atm[sk] : null;
    const one = o ? ` The one option: NIFTY ${f0(ch.atm)} ${sk.toUpperCase()} near ${(+(o.ask || o.ltp)).toFixed(2)} (1 lot ≈ ${inr(Math.round((o.ask || o.ltp) * (ch.lot || 65)))}), expiry ${FLW.dmy(ch.expiry)}.` : '';
    h.append(E('div', 'fl-why', V.live && R.fire && V.ok ? `${R.why.replace(/^BUY (CALLS|PUTS): /, '')}${one}` : V.live && R.fire ? `Your rule says ${V.side}, but ${V.why}: nothing is bought yet. ${R.why.replace(/^BUY (CALLS|PUTS): /, '')}` : R.why));
    els.push(h);
    const P = ((typeof S !== 'undefined' && S.tc) || {}).plan;
    if (P && P.headline) {
      const steps = (P.steps || []).map((x) => `${x.do} ${x.name}`).join(' · ');
      els.push(E('div', 'fl-acct', `For your account now: ${P.headline}${steps ? ' · ' + steps : ''}. The one trade below has the details and the checks.`));
    }
    const b = V.live ? R.breadth : (Ld || {}).breadth, f = V.live ? R.flow : (Ld || {}).flow, m15 = V.live ? R.m15 : (Ld || {}).m15, lbl = V.live ? '' : ' · last read';
    if (b && f) {
      const g = E('div', 'fl-g');
      const d1 = E('div', ''), bar = E('div', 'fl-bar'), u = E('i', 'u'), dd = E('i', 'd'); u.style.width = b.w_up + '%'; dd.style.width = b.w_down + '%'; bar.append(u, dd);
      const t1 = E('div', 'fl-t'); t1.innerHTML = `<b>${Math.round(b.w_up)}%</b> of NIFTY's weight rising, <b>${Math.round(b.w_down)}%</b> falling · ${b.up} up, ${b.down} down · the 50 add up to <b>${sg(b.pts, 0)}</b> pts`;
      const chips = E('div', 'fl-chips'); (b.top10 || []).forEach((x) => chips.append(E('span', +x.chg > 0 ? 'u' : 'd', `${x.sym} ${sg(+x.chg)}%`)));
      d1.append(E('small', '', `The 50 stocks · ${b.top10_up} of the 10 heaviest rising${lbl}`), bar, t1, chips); g.append(d1);
      const d2 = E('div', ''), t2 = E('div', 'fl-t');
      const wb = E('div', 'fl-bar'), wu = E('i', 'u'), wd = E('i', 'd'); wu.style.width = Math.round(50 + 50 * f.writers) + '%'; wd.style.width = Math.round(50 - 50 * f.writers) + '%'; wb.append(wu, wd);
      const vb = E('div', 'fl-bar'), vu = E('i', 'u'), vd = E('i', 'd'); vu.style.width = Math.round(50 + 50 * f.volume) + '%'; vd.style.width = Math.round(50 - 50 * f.volume) + '%'; vb.append(vu, vd);
      t2.innerHTML = `Score <b>${sg(f.score)}</b> (−1 all bearish, +1 all bullish), within ${f.band} points of spot.<br>Writers: <b>${M(f.put_oi_added)}</b> put OI vs <b>${M(f.call_oi_added)}</b> call OI added today (${sg(f.writers)})`;
      const t3 = E('div', 'fl-t'); t3.innerHTML = `Volume: put/call <b>${f.put_call_volume}</b> (${sg(f.volume)}) · the NIFTY future ${m15 != null ? `<b>${sg(m15)}%</b> in the last 15 minutes` : '—'}`;
      d2.append(E('small', '', 'The option money' + lbl), t2, wb, t3, vb); g.append(d2);
      const d3 = E('div', ''), ul = E('ul', 'fl-chk'), lean = (V.live ? R.lean : (Ld || {}).lean) || (b.w_up >= b.w_down ? 'UP' : 'DOWN'), sd = lean === 'UP' ? 1 : -1;
      const w = lean === 'UP' ? b.w_up : b.w_down, t10 = lean === 'UP' ? b.top10_up : b.top10_down;
      [[w >= FLW.W_MIN, `${FLW.W_MIN}%+ of the weight ${lean === 'UP' ? 'rising' : 'falling'}: ${Math.round(w)}%`], [t10 >= FLW.TOP_MIN, `${FLW.TOP_MIN}+ of the 10 heaviest: ${t10}`],
        [sd * f.score >= FLW.FLOW_MIN, `option flow ${sd > 0 ? '+' : '−'}${FLW.FLOW_MIN.toFixed(2)} or stronger: ${sg(f.score)}`], [m15 == null || sd * m15 >= -0.1, `future not running against it: ${m15 != null ? sg(m15) + '%' : '—'}`],
        [V.live, V.live ? 'market open: the rule is live' : 'market open: no, so it does not fire']]
        .forEach(([ok, t]) => ul.append(E('li', ok ? 'fl-ok' : 'fl-no', (ok ? '✓ ' : '✗ ') + t)));
      d3.append(E('small', '', `Your rule's checks · leaning ${lean === 'UP' ? 'calls' : 'puts'}${lbl}`), ul); g.append(d3);
      els.push(g);
    }
    els.push(agentsBox());
    const rec = (((typeof S !== 'undefined' && S.tc) || {}).flow || {}).record, rc = E('div', 'fl-rec');
    if (rec && rec.trades) rc.textContent = `Live record of your rule on real option prices (1 lot of the at-the-money option, bought at the ask when it fires in its buying hours, sold at the bid when it turns or at 15:25, charges in): ${rec.trades} signals, ${rec.won} made money (${rec.won_pct}%), NIFTY went the rule's way ${rec.right_pct}% of the time, net ${inr(rec.net_rs)}.` + (rec.open ? ` Open now: NIFTY ${f0(rec.open.strike)} ${rec.open.kind} from ${rec.open.entry} at ${rec.open.at}.` : '');
    else if (rec && rec.open) rc.textContent = `Live record starts today: following NIFTY ${f0(rec.open.strike)} ${rec.open.kind} bought at ${rec.open.entry} at ${rec.open.at} (paper, 1 lot, real prices).`;
    else rc.textContent = 'Live record: every signal in its buying hours is paper-followed on real option prices (1 lot at the money, in at the ask, out at the bid when the rule turns or at 15:25, charges in); the first one is scored the first market day it fires. Measured on 2022–2026 NIFTY minutes (a close stand-in, since a day where most of the weight rises is a day NIFTY is up): when NIFTY was up or down 0.5%+ on the day and still moving that way over the last hour, it kept going to the close on 49–62% of days depending on the hour (13:15 was the steadiest: 61% in 2022–24, 59% in 2025–26, about 19–21 points further on average). A small edge: 20 points is worth about 11 on an at-the-money option, and time decay, the spread and charges over those two hours take roughly 7 of it (quant/run_trend_proxy.py).';
    const rp = F.replay && F.replay.as_live, rr = E('div', 'fl-rec');
    if (rp && rp.n) rr.textContent = `Replayed ${F.replay.period[0].slice(0, 4)}–${F.replay.period[1].slice(0, 4)} on real stock and option prices (Hugging Face), traded the same way: ${rp.n} signals, ${rp.win_pct}% made money, NIFTY went the rule's way ${rp.right_pct}% of the time, average ${inr(rp.avg_rs)} a lot. It reads direction a little better than a coin; buying options on it lost to time decay, the spread and charges.` +
      (F.struct && F.struct.structures ? ` Through other instruments it lost too: a future ${inr(F.struct.structures.future.all.avg_rs)} a lot, spreads ${inr(Math.max(...Object.entries(F.struct.structures).filter(([k]) => / \d/.test(k)).map(([, v]) => v.all.avg_rs)))} or worse. Its edge (about ${Math.round(F.struct.avg_pts)} points a trade) is smaller than a round trip costs (about 9 points on a future, more on options).` : '');
    els.push(rc, ...(rp && rp.n ? [rr] : []), E('div', 'fl-foot', 'Your rule as you set it (11 Dec 2026), and since 13 Dec the only call on this dashboard: every desk that buys NIFTY options follows it (the one trade, the EMA9/VWAP desk, the setup engine; the paper straddle desk trades every day, both sides), between 09:45 and 14:45, never on expiry day. Every other agent is shown as an opinion, for or against it. Thresholds set by hand, not fitted to the past. It reads the move that is already happening; the open-interest and PCR readings on their own did not predict the close in our tests (README 4b). A suggestion only: nothing is ordered for you. Not investment advice.'));
    box.replaceChildren(...els);
  }
  async function tick() {
    const on = ['t-co', 't-fno', 't-over'].some((t) => $(t) && !$(t).hidden); if (!on) return;
    const n = await jget('nifty50'); if (n) F.n50 = n;
    if (F.replay === undefined) { F.replay = null; const base = typeof RAWB !== 'undefined' ? RAWB.replace('/docs/data/', '/docs/models/') : 'models/';
      for (const u of [base + 'rule_record.json', 'models/rule_record.json']) { try { const r = await fetch(u, { cache: 'no-store' }); if (r.ok) { F.replay = await r.json(); break; } } catch (e) { } } }
    if (F.struct === undefined) { F.struct = null; const base = typeof RAWB !== 'undefined' ? RAWB.replace('/docs/data/', '/docs/models/') : 'models/';
      for (const u of [base + 'rule_structures.json', 'models/rule_structures.json']) { try { const r = await fetch(u, { cache: 'no-store' }); if (r.ok) { F.struct = await r.json(); break; } } catch (e) { } } }
    if ((typeof OC === 'undefined' || !OC) && Date.now() - F.chainAt > 60000) { const c = await jget('fno_chain'); if (c) { F.chain = c; F.chainAt = Date.now(); } }
    const ch = chainNow(), k = [(F.n50 || {}).at, ch && ch.at, S.tc && S.tc.at, FLW.istNow().hm].join('|');
    if (k !== F.key) { F.key = k; if (!$('t-co').hidden) draw(); }
  }
  setInterval(tick, 15000); setTimeout(tick, 1400);
})();

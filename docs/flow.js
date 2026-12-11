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
  return { breadth, flow, read, W_MIN, TOP_MIN, FLOW_MIN };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = FLW;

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
.fl-rec{font-size:12px;color:#b8c7e0;margin-top:8px;line-height:1.5}.fl-foot{font-size:11px;color:var(--dim);margin-top:6px}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const F = { n50: null, key: '', last: null };
  const jget = async (f) => { try { return typeof get === 'function' ? await get(f) : null; } catch (e) { return null; } };
  const f0 = (v) => Math.round(v).toLocaleString('en-IN'), sg = (v, d = 2) => (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(d), M = (x) => (x >= 0 ? '+' : '−') + (Math.abs(x) / 1e6).toFixed(1) + 'M';
  function draw() {
    const box = $('tv-flow'); if (!box) return;
    const ch = typeof OC !== 'undefined' ? OC : null, eng = (S.tc || {}).flow;
    const engFresh = eng && eng.breadth && S.tc.at && Date.now() - Date.parse(S.tc.at) < 5 * 60000;
    const R = engFresh ? eng : FLW.read(F.n50, ch);
    const d = new Date(Date.now() + 5.5 * 3600e3), hmN = d.getUTCHours() * 60 + d.getUTCMinutes(), day = d.toISOString().slice(0, 10);
    const old = !(engFresh || ((F.n50 || {}).day === day && (ch || {}).day === day && hmN >= 555 && hmN <= 930));
    const dir = R.fire ? R.direction : 'NONE';
    box.className = 'fl' + (dir === 'DOWN' ? ' down' : '') + (old ? ' old' : '');
    const els = [];
    const top = E('div', 'fl-top');
    top.append(E('span', 'tv-k gold', 'Your rule · the 50 stocks and the option flow decide calls or puts'),
      E('span', 'fl-at', old ? `market closed · the last read, ${(F.n50 || {}).day || '—'} at ${(F.n50 || {}).at || '—'} IST` : `${engFresh ? 'the engine\'s read' : 'read live in this browser'} · stocks ${(F.n50 || {}).at || '—'} · chain ${(ch || {}).at || '—'} IST`));
    els.push(top);
    const h = E('div', 'fl-h');
    h.append(E('span', 'fl-b ' + (dir === 'UP' ? 'up' : dir === 'DOWN' ? 'down' : ''), dir === 'UP' ? 'BUY CALLS' : dir === 'DOWN' ? 'BUY PUTS' : 'NO TRADE'));
    const atm = ch && ch.rows ? ch.rows.find((r) => +r.k === +ch.atm) : null, side = dir === 'UP' ? 'ce' : dir === 'DOWN' ? 'pe' : null;
    const o = atm && side ? atm[side] : null;
    h.append(E('div', 'fl-why', R.fire && !old ? `${R.why.replace(/^BUY (CALLS|PUTS): /, '')}${o ? ` The one option: NIFTY ${f0(ch.atm)} ${side.toUpperCase()} near ${(+(o.ask || o.ltp)).toFixed(2)} (1 lot ≈ ${inr(Math.round((o.ask || o.ltp) * (ch.lot || 65)))}), expiry ${+String(ch.expiry || '').slice(8, 10)} ${'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[+String(ch.expiry || '').slice(5, 7) - 1] || ''}.` : ''} Your account's checks are on the one trade below.` : (old && R.fire ? 'At the last read: ' + R.why + ' It reads again when the market opens.' : R.why)));
    els.push(h);
    const b = R.breadth, f = R.flow;
    if (b && f) {
      const g = E('div', 'fl-g');
      /* breadth */
      const d1 = E('div', ''), bar = E('div', 'fl-bar'), u = E('i', 'u'), dd = E('i', 'd'); u.style.width = b.w_up + '%'; dd.style.width = b.w_down + '%'; bar.append(u, dd);
      const t1 = E('div', 'fl-t'); t1.innerHTML = `<b>${Math.round(b.w_up)}%</b> of NIFTY's weight rising, <b>${Math.round(b.w_down)}%</b> falling · ${b.up} up, ${b.down} down · the 50 add up to <b>${sg(b.pts, 0)}</b> pts`;
      const chips = E('div', 'fl-chips'); (b.top10 || []).forEach((s) => chips.append(E('span', +s.chg > 0 ? 'u' : 'd', `${s.sym} ${sg(+s.chg)}%`)));
      d1.append(E('small', '', `The 50 stocks · ${b.top10_up} of the 10 heaviest rising`), bar, t1, chips); g.append(d1);
      /* flow */
      const d2 = E('div', ''), t2 = E('div', 'fl-t');
      const wb = E('div', 'fl-bar'), wu = E('i', 'u'), wd = E('i', 'd'); wu.style.width = Math.round(50 + 50 * f.writers) + '%'; wd.style.width = Math.round(50 - 50 * f.writers) + '%'; wb.append(wu, wd);
      const vb = E('div', 'fl-bar'), vu = E('i', 'u'), vd = E('i', 'd'); vu.style.width = Math.round(50 + 50 * f.volume) + '%'; vd.style.width = Math.round(50 - 50 * f.volume) + '%'; vb.append(vu, vd);
      t2.innerHTML = `Score <b>${sg(f.score)}</b> (−1 all bearish, +1 all bullish), within ${f.band} points of spot.<br>Writers: <b>${M(f.put_oi_added)}</b> put OI vs <b>${M(f.call_oi_added)}</b> call OI added today (${sg(f.writers)})`;
      const t3 = E('div', 'fl-t'); t3.innerHTML = `Volume: put/call <b>${f.put_call_volume}</b> (${sg(f.volume)}) · the NIFTY future ${R.m15 != null ? `<b>${sg(R.m15)}%</b> in the last 15 minutes` : '—'}`;
      d2.append(E('small', '', 'The option money'), t2, wb, t3, vb); g.append(d2);
      /* the checks */
      const d3 = E('div', ''), ul = E('ul', 'fl-chk'), lean = R.lean || (b.w_up >= b.w_down ? 'UP' : 'DOWN'), s = lean === 'UP' ? 1 : -1;
      const w = lean === 'UP' ? b.w_up : b.w_down, t10 = lean === 'UP' ? b.top10_up : b.top10_down;
      [[w >= FLW.W_MIN, `${FLW.W_MIN}%+ of the weight ${lean === 'UP' ? 'rising' : 'falling'}: ${Math.round(w)}%`], [t10 >= FLW.TOP_MIN, `${FLW.TOP_MIN}+ of the 10 heaviest: ${t10}`],
        [s * f.score >= FLW.FLOW_MIN, `option flow ${s > 0 ? '+' : '−'}${FLW.FLOW_MIN.toFixed(2)} or stronger: ${sg(f.score)}`], [R.m15 == null || s * R.m15 >= -0.1, `future not running against it: ${R.m15 != null ? sg(R.m15) + '%' : '—'}`]]
        .forEach(([ok, t]) => { const li = E('li', ok ? 'fl-ok' : 'fl-no', (ok ? '✓ ' : '✗ ') + t); ul.append(li); });
      d3.append(E('small', '', `Your rule's four checks · leaning ${lean === 'UP' ? 'calls' : 'puts'}`), ul); g.append(d3);
      els.push(g);
    }
    const rec = (eng || {}).record;
    const rc = E('div', 'fl-rec');
    if (rec && rec.trades) {
      rc.textContent = `Live record of your rule on real option prices (1 lot of the at-the-money option, bought at the ask when it fires, sold at the bid when it turns or at 15:25, charges in): ${rec.trades} signals, ${rec.won} made money (${rec.won_pct}%), NIFTY went the rule's way ${rec.right_pct}% of the time, net ${inr(rec.net_rs)}.` + (rec.open ? ` Open now: NIFTY ${f0(rec.open.strike)} ${rec.open.kind} from ${rec.open.entry} at ${rec.open.at}.` : '');
    } else if (rec && rec.open) {
      rc.textContent = `Live record starts today: following NIFTY ${f0(rec.open.strike)} ${rec.open.kind} bought at ${rec.open.entry} at ${rec.open.at} (paper, 1 lot, real prices).`;
    } else {
      rc.textContent = 'Live record: every signal is paper-followed on real option prices (1 lot at the money, in at the ask, out at the bid when the rule turns or at 15:25, charges in). It starts with the engine\'s next run, which picks up this rule. Measured on 2022–2026 NIFTY minutes (a close stand-in, since a day where most of the weight rises is a day NIFTY is up): when NIFTY was up or down 0.5%+ on the day and still moving that way over the last hour, it kept going to the close on 49–62% of days depending on the hour (13:15 was the steadiest: 61% in 2022–24, 59% in 2025–26, about 19–21 points further on average). A small edge: 20 points is worth about 11 on an at-the-money option, and time decay, the spread and charges over those two hours take roughly 7 of it (quant/run_trend_proxy.py).';
    }
    els.push(rc, E('div', 'fl-foot', 'Your rule as you set it (11 Dec 2026). The one trade buys on it only between 09:45 and 14:45, never on expiry day, and only what your money covers. Thresholds set by hand, not fitted to the past. It reads the move that is already happening; the open-interest and PCR readings on their own did not predict the close in our tests (README 4b). A suggestion only: nothing is ordered for you. Not investment advice.'));
    box.replaceChildren(...els);
  }
  async function tick() {
    if ($('t-co').hidden) return;
    const n = await jget('nifty50'); if (n) F.n50 = n;
    const k = [(F.n50 || {}).at, typeof OC !== 'undefined' && OC && OC.at, S.tc && S.tc.at].join('|');
    if (k !== F.key) { F.key = k; draw(); }
  }
  setInterval(tick, 15000); setTimeout(tick, 1400);
})();

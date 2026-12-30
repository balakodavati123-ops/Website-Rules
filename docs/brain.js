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
.hb canvas{display:block;width:100%;height:300px}@media(max-width:600px){.hb canvas{height:300px}.hb-top{font-size:11px}}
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
.ms-lessons{display:grid;gap:8px}.ms-note2{font-size:12px;color:var(--mut);margin:-4px 0 10px}.ms-rgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,340px),1fr));gap:10px;margin-bottom:12px}.mr{border:1px solid #1d2f52;border-radius:12px;padding:12px;background:rgba(13,26,51,.6)}.mr-h{display:flex;gap:8px;align-items:flex-start;flex-wrap:wrap}.mr-h b{font-size:13px;line-height:1.4}.mr-h .bd{margin:0;flex:none}.mr-k{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin:10px 0 6px}.mr-k div{background:var(--panel2);border-radius:8px;padding:5px 7px}.mr-k small{display:block;font-size:9.5px;color:var(--mut);text-transform:uppercase;letter-spacing:.5px}.mr-k b{font:600 13px var(--mono)}.mr p{margin:4px 0;font-size:12px;line-height:1.5;color:#cbd6ea}.mr-alt{color:var(--mut)!important;font-size:11.5px!important}@media(max-width:600px){.mr-k{grid-template-columns:repeat(2,minmax(0,1fr))}}.ml{display:grid;grid-template-columns:22px minmax(0,1fr);gap:8px;font-size:12.5px;line-height:1.5;padding:8px 10px;border-radius:8px;background:var(--panel2)}.ml .rl{color:#ffe7a3;margin-top:2px}
.lab-head{display:flex;gap:12px;flex-wrap:wrap;align-items:baseline;font-size:12.5px;color:var(--mut);margin-bottom:6px}.lab-head b{color:var(--fg);font-size:14px}
.lab-cvw{border:1px solid #1d2f52;border-radius:12px;overflow:hidden;background:#050c19}.lab-cvw canvas{display:block;width:100%;height:400px}@media(max-width:600px){.lab-cvw canvas{height:340px}}
.lab-strip{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}.lab-strip button{font:inherit;font-size:11.5px;color:var(--mut);background:#0b1730;border:1px solid #24385a;border-radius:999px;padding:4px 10px;cursor:pointer}.lab-strip button.on{color:#fff;border-color:var(--blue);background:#12295a}
.bm-h{margin:14px 0 6px;font-size:12px;letter-spacing:.4px;color:var(--mut);font-weight:600}.bm-svg{width:100%;height:120px;display:block;background:#050c19;border:1px solid #1d2f52;border-radius:8px}.bm-ax{display:flex;justify-content:space-between;gap:8px;font-size:11px;color:var(--mut);margin-top:4px}.bm-l{margin:0;padding-left:18px;font-size:13px;line-height:1.55}.bm-l li{margin:4px 0}
.bm-dec{display:grid;grid-template-columns:repeat(11,minmax(0,1fr));gap:4px;align-items:end;text-align:center;font-size:10.5px}.bm-dec div{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;min-height:96px}.bm-dec i{display:block;width:70%;border-radius:3px 3px 0 0}.bm-dec b{font-family:var(--mono);font-size:10px;margin-top:2px}.bm-dec span{color:var(--mut)}.bm-dec em{font-style:normal;font-size:9.5px}
.fc{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center;margin:8px 0;padding:12px 14px;border-radius:12px;font-size:14px;line-height:1.4;color:#fff}.fc>b{font:800 17px var(--mono);letter-spacing:1px}.fc .fc-t{font:800 17px var(--mono)}.fc.dn{background:linear-gradient(90deg,#7a1024,#2a0b14);border:2px solid #ff5f75;animation:czp 1.2s ease-in-out infinite}.fc.up{background:linear-gradient(90deg,#0d5c3f,#0b2a1f);border:2px solid #2de3a5;animation:fcg 1.2s ease-in-out infinite}.fc.out{background:#1b2540;border:2px solid #c9a227}.fc.pre{background:linear-gradient(90deg,#3b1a6e,#160c2c);border:2px solid #a78bfa}.fc.lg{background:#14213a;border:1px solid #2b3a5c;padding:7px 14px;font-size:13px}.fc.lg>b{font-size:14px}.fc.lg.warn{border:2px solid #f5b83d}.fc.lg.stop{background:linear-gradient(90deg,#8a0f1f,#2a0b14);border:2px solid #ff5f75}.fc .lg-m{flex:1 1 120px;max-width:220px;height:6px;border-radius:3px;background:#2b3a5c;overflow:hidden}.fc .lg-m>i{display:block;height:100%;background:#f5b83d}.fc .fc-n{opacity:.85}.fc .fc-r{margin-left:auto;cursor:help;opacity:.7}.fc i{font-style:normal;font-weight:700;white-space:nowrap}@keyframes fcg{0%,100%{box-shadow:0 0 0 rgba(45,227,165,0)}50%{box-shadow:0 0 22px rgba(45,227,165,.45)}}
.cz{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center;margin:8px 0;padding:10px 14px;border-radius:12px;font-size:13px;line-height:1.4}.cz b{font:800 14px var(--mono);letter-spacing:1px}.cz.hi{background:linear-gradient(90deg,#5c1020,#2a0b14);border:1px solid #ff5f75;color:#ffd5dc;animation:czp 1.6s ease-in-out infinite}.cz.wa{background:linear-gradient(90deg,#4a3a10,#1f1a0b);border:1px solid #c9a227;color:#ffe7a3}.cz-h{font-style:italic;opacity:.9}.cz-d{margin-left:auto;font-weight:600}@keyframes czp{0%,100%{box-shadow:0 0 0 rgba(255,95,117,0)}50%{box-shadow:0 0 22px rgba(255,95,117,.45)}}@media(max-width:600px){.cz-d{margin-left:0}}
.n50-sum{display:grid;gap:8px;margin-bottom:10px}.n50-mood{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap}.n50-mood b{font:800 20px var(--mono)}.n50-mood.up b{color:#5ff0b9}.n50-mood.down b{color:#ff8fa3}.n50-mood.side b{color:#9cc2ff}.n50-mood span{color:var(--mut);font-size:13px}
.n50-br{display:flex;height:8px;border-radius:5px;overflow:hidden;background:#12223f}.n50-br i{display:block;height:100%}.n50-br .u{background:#2de3a5}.n50-br .f{background:#4a5878}.n50-br .d{background:#ff5f75}
.n50-k{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}.n50-k div{background:var(--panel2);border-radius:8px;padding:6px 9px}.n50-k small{display:block;font-size:10px;color:var(--mut);text-transform:uppercase;letter-spacing:.6px}.n50-k b{font:700 14px var(--mono)}.n50-k span{font-size:11px;color:var(--mut);margin-left:6px}@media(max-width:700px){.n50-k{grid-template-columns:repeat(2,minmax(0,1fr))}}
.n50-warn{font-size:12.5px;color:#ffd27a;background:#1f1a0b;border:1px solid #6b561c;border-radius:8px;padding:6px 10px}
.sw{background:var(--panel2);border-radius:8px;padding:8px 10px;margin-top:8px}.sw-h{display:flex;align-items:baseline;gap:10px}.sw-h small{font-size:10px;color:var(--mut);text-transform:uppercase;letter-spacing:.6px}.sw-h b{font:700 14px var(--mono)}.sw-h span{margin-left:auto;color:var(--mut);cursor:help}
.sw-gs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px 14px;margin:6px 0}.sw-g{display:grid;grid-template-columns:90px 1fr 46px;align-items:center;gap:6px;font-size:11px}.sw-g small{color:var(--mut)}.sw-g .bar{position:relative;height:6px;background:#1b2130;border-radius:3px}.sw-g .bar i{position:absolute;top:0;height:6px;border-radius:3px}.sw-g b{font:700 11.5px var(--mono);text-align:right}.sw-g span{grid-column:2/4;color:var(--mut);font-size:10.5px;margin-top:-3px}
.sw-cells{display:flex;flex-wrap:wrap;gap:2px}.sw-cells i{width:11px;height:11px;border-radius:2px;display:block}.sw-r{font-size:11.5px;color:var(--mut);margin:6px 0 0}@media(max-width:600px){.sw-gs{grid-template-columns:1fr}}
.n50-ob{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 10px;background:var(--panel2);border-radius:8px;padding:6px 10px;margin-top:8px}.n50-ob small{font-size:10px;color:var(--mut);text-transform:uppercase;letter-spacing:.6px}.n50-ob b{font:700 13px var(--mono)}.n50-ob span{font-size:11.5px;color:var(--mut)}
.n50-map{position:relative;width:100%;border-radius:10px;overflow:hidden;background:#050c19;border:1px solid #1d2f52}.hb2{position:absolute;margin:1px;border-radius:4px;display:flex;flex-direction:column;align-items:center;justify-content:center;overflow:hidden;cursor:pointer;color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.55);transition:background .6s,box-shadow .3s;line-height:1.15;text-align:center}
.hb2 b{font:700 12px var(--mono)}.hb2 span{font:600 11.5px var(--mono)}.hb2 em{font-style:normal;font-size:10.5px;opacity:.85}.hb2 .nw{position:absolute;top:3px;right:5px;font-size:8px;color:#ffd27a;font-style:normal}.hb2.sel{box-shadow:inset 0 0 0 2px #fff}.hb2.fu{animation:fu 1.2s}.hb2.fd{animation:fd 1.2s}
@keyframes fu{0%{box-shadow:inset 0 0 0 3px #7dffcf}100%{box-shadow:inset 0 0 0 0 transparent}}@keyframes fd{0%{box-shadow:inset 0 0 0 3px #ff9fb0}100%{box-shadow:inset 0 0 0 0 transparent}}
.hsec{position:absolute;pointer-events:none;border:1px solid #050c19}.hsec span{position:absolute;left:4px;top:1px;font-size:10.5px;font-weight:700;letter-spacing:.3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-shadow:0 1px 2px #000}
.n50-leg{display:flex;gap:8px;align-items:center;font-size:11px;color:var(--mut);margin:6px 0}.n50-leg i{display:inline-block;width:140px;height:8px;border-radius:4px;background:linear-gradient(90deg,#f43f5e,#2a3550,#10b981)}
.n50-det{margin-top:8px;padding:10px;border-radius:10px;background:var(--panel2)}.d-h{display:flex;gap:10px;flex-wrap:wrap;align-items:baseline;font-size:13px}.d-h b{font-size:15px}.d-r{display:flex;gap:8px;align-items:center;font:11px var(--mono);color:var(--mut);margin:8px 0}.d-r div{flex:1;height:6px;background:linear-gradient(90deg,#ff5f75,#2de3a5);border-radius:3px;position:relative}.d-r i{position:absolute;top:-4px;width:3px;height:14px;background:#fff;border-radius:2px}
.d-d{display:flex;gap:6px;flex-wrap:wrap}.d-d span{font-size:11.5px;padding:2px 8px;border-radius:999px;background:#0b1730;border:1px solid #24385a}.d-n{margin:8px 0 0;padding-left:16px;font-size:12.5px;line-height:1.5}
.n50-row{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px}@media(max-width:860px){.n50-row{grid-template-columns:minmax(0,1fr)}}
.sr{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr) 70px;gap:8px;align-items:center;font-size:12.5px;margin:5px 0}.sr small{color:var(--mut)}.sr .bar{height:10px;background:#12223f;border-radius:6px;position:relative;overflow:hidden}.sr .bar i{position:absolute;top:0;bottom:0;border-radius:6px}.sr b{font-family:var(--mono);text-align:right}
.drv{border:1px solid #1d2f52;border-radius:10px;padding:9px 10px;margin:6px 0;background:rgba(13,26,51,.6)}.drv-h{display:flex;gap:10px;flex-wrap:wrap;align-items:baseline;font-size:13px}.drv p{margin:4px 0;font-size:12px;color:#cbd6ea}.drv-s{display:flex;gap:5px;flex-wrap:wrap}.drv-s span{font:600 10.5px var(--mono);padding:1px 6px;border-radius:4px;background:#0b1730}
.n50-vs{width:100%;height:150px;display:block;background:#050c19;border:1px solid #1d2f52;border-radius:8px}.n50-vt{font-size:12.5px;margin:6px 0 0;color:#cbd6ea}
.ivr{margin:4px 0 10px;padding:9px 11px;border-radius:10px;background:var(--panel2);font-size:12.5px}.ivr-h{display:flex;gap:10px;flex-wrap:wrap;align-items:baseline}.ivr-h b{font:800 14px var(--mono);letter-spacing:.6px}.ivr-h span{color:var(--mut)}.ivr-g{position:relative;height:8px;border-radius:4px;margin:8px 0 2px;background:linear-gradient(90deg,#10b981,#c9a227,#f43f5e)}.ivr-g i{position:absolute;top:-4px;width:4px;height:16px;border-radius:2px;background:#fff;box-shadow:0 0 8px #fff;transform:translateX(-2px)}.ivr-g span{position:absolute;top:0;width:1px;height:8px;background:#050c19}.ivr-l{display:flex;justify-content:space-between;font-size:10.5px;color:var(--mut)}.ivr-t{margin-top:6px;color:#cbd6ea;line-height:1.5}
.wm-h{display:grid;grid-template-columns:minmax(0,1fr) 150px minmax(0,1fr);font-size:11px;color:var(--mut);text-align:center;margin-bottom:4px}.wm-r{display:grid;grid-template-columns:minmax(0,1fr) 150px minmax(0,1fr);align-items:center;gap:6px;margin:2px 0;font-size:11.5px}
.wm-l,.wm-c{position:relative;height:18px}.wm-l i,.wm-l b{position:absolute;right:0;top:0;bottom:0;border-radius:3px 0 0 3px}.wm-c i,.wm-c b{position:absolute;left:0;top:0;bottom:0;border-radius:0 3px 3px 0}.wm-l i{background:rgba(45,227,165,.35)}.wm-l b{background:#2de3a5}.wm-c i{background:rgba(255,95,117,.35)}.wm-c b{background:#ff5f75}
.wm-l span,.wm-c span{position:absolute;top:1px;font:11px var(--mono);white-space:nowrap;text-shadow:0 1px 2px #000}.wm-l span{left:4px}.wm-c span{right:4px}.wm-k{text-align:center;font:600 12px var(--mono)}.wm-k em{display:block;font:700 9px Inter,sans-serif;letter-spacing:.4px;font-style:normal;text-transform:uppercase}.wm-k .wmc{color:#ff8fa3}.wm-k .wmp{color:#5ff0b9}.wm-k .wmn{color:#ffd27a}.wm-r.strong .wm-k{color:#fff}
.wm-spot{border-top:2px dashed #9cc2ff;margin:4px 0;position:relative;height:0}.wm-spot span{position:absolute;left:50%;transform:translate(-50%,-50%);background:#0b1730;color:#9cc2ff;font:700 11px var(--mono);padding:1px 8px;border-radius:999px;border:1px solid #9cc2ff}
.wm-sum{margin-top:10px;font-size:12.5px;line-height:1.55}.wm-sum p{margin:4px 0}.wm-t{color:#cbd6ea;background:var(--panel2);border-radius:8px;padding:7px 9px}@media(max-width:600px){.wm-h,.wm-r{grid-template-columns:minmax(0,1fr) 92px minmax(0,1fr)}.wm-k em{font-size:8px}}
.sl-ctl{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px;font-size:12px}.sl-ctl button{font:inherit;font-size:12px;color:var(--mut);background:#0b1730;border:1px solid #24385a;border-radius:999px;padding:5px 11px;cursor:pointer}.sl-ctl button.on{color:#fff;border-color:var(--blue);background:#12295a}
.sl-h,.sl-r{display:grid;grid-template-columns:minmax(0,2.2fr) minmax(0,1.8fr) 60px 60px 80px 100px 90px;gap:8px;align-items:center;padding:7px 8px;font-size:12.5px}.sl-h{color:var(--mut);font-size:10.5px;text-transform:uppercase;letter-spacing:.6px;border-bottom:1px solid #1d2f52}
.sl-r{border-bottom:1px solid #12223f;cursor:pointer}.sl-r:hover,.sl-r.open{background:rgba(79,140,255,.07)}.sl-r small{display:block;color:var(--mut);font-size:11px}.sl-r>span:nth-child(2) small{display:inline}.sl-r .num{font-family:var(--mono);text-align:right}
.stg{display:flex;flex-wrap:wrap;gap:4px;margin-top:3px;font-style:normal}.stg i{font-style:normal;font-size:10px;padding:1px 6px;border-radius:4px;background:#0b1730}.stg .ok{color:#7df0c8}.stg .no{color:#ff8fa3}.stg .live{background:#0f3d2e;color:#7df0c8;font-weight:700}.stg .pap{color:var(--mut)}
.sl-d{padding:10px;background:var(--panel2);border-radius:0 0 10px 10px;margin-bottom:8px}.sl-g{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:6px}.sl-g div{background:#0b1730;border-radius:8px;padding:5px 8px}.sl-g small{display:block;font-size:10px;color:var(--mut);text-transform:uppercase;letter-spacing:.5px}.sl-g b{font-size:12.5px}.sl-y{display:flex;gap:12px;flex-wrap:wrap;font-size:12px;margin:8px 0}
details.more>summary{cursor:pointer;font-size:13px;color:#9cc2ff;padding:4px 2px}details.more[open]>summary{margin-bottom:10px}
@media(max-width:760px){.sl-h{display:none}.sl-r{grid-template-columns:minmax(0,1fr) 70px 70px;grid-template-areas:"a e f" "b b b" "c d g"}.sl-r>span:nth-child(1){grid-area:a}.sl-r>span:nth-child(2){grid-area:b}.sl-r>span:nth-child(3){grid-area:c;text-align:left}.sl-r>span:nth-child(4){grid-area:d}.sl-r>span:nth-child(5){grid-area:e}.sl-r>span:nth-child(6){grid-area:f}.sl-r>span:nth-child(7){grid-area:g}}
.pro-tf{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:6px;font-size:11.5px}.pro-tf button{font:inherit;font-size:12px;color:var(--mut);background:#0b1730;border:1px solid #24385a;border-radius:8px;padding:3px 10px;cursor:pointer}.pro-tf button.on{color:#fff;border-color:var(--blue);background:#12295a}.pro-box{height:480px;border:1px solid #1d2f52;border-radius:12px;overflow:hidden}@media(max-width:600px){.pro-box{height:380px}}.pro-sit{margin-top:8px}
.pmc{border:1px solid #1d2f52;border-radius:12px;overflow:hidden;background:#050c19}.pmc canvas{display:block;width:100%;height:420px}@media(max-width:600px){.pmc canvas{height:320px}}
.tk{border:1px solid #2b4a7a;border-radius:12px;padding:10px 12px;margin:6px 0;background:rgba(18,41,90,.25)}.tk-h{display:flex;gap:10px;flex-wrap:wrap;align-items:center}.tk-h .bd{margin:0}.tk-l{width:100%;margin:8px 0;font-size:12.5px}.tk-l th{font-size:10.5px;color:var(--mut);text-align:left;font-weight:600}.tk-g{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:6px}.tk-g div{background:#0b1730;border-radius:8px;padding:5px 8px}.tk-g small{display:block;font-size:10px;color:var(--mut);text-transform:uppercase;letter-spacing:.5px}.tk-g b{font-size:12.5px}.tk-m{margin:8px 0;font-size:12px;color:var(--mut)}.tk-m div{height:8px;background:#12223f;border-radius:4px;overflow:hidden;margin-bottom:3px}.tk-m i{display:block;height:100%;background:linear-gradient(90deg,#2de3a5,#ffcf5a)}
.dcp{border:1px solid #1d2f52;border-radius:10px;padding:7px 10px;margin:6px 0;background:rgba(13,26,51,.6)}.dcp summary{cursor:pointer;font-size:12.5px}.dcp pre{font:11px/1.45 var(--mono);white-space:pre-wrap;word-break:break-word;color:#cbd6ea;background:#050c19;border-radius:8px;padding:8px;max-height:320px;overflow:auto}
.mc-p{display:flex;gap:3px;height:34px;border-radius:8px;overflow:hidden;font-size:11.5px;margin:4px 0 8px}.mc-p div{display:flex;align-items:center;justify-content:center;gap:4px;min-width:62px;padding:0 6px;white-space:nowrap;overflow:hidden}.mc-p .dn{background:#4a1220;color:#ffb3bf}.mc-p .in{background:#1b2f57;color:#cfe0ff}.mc-p .up{background:#0f3d2e;color:#7df0c8}.mc-p b{font-family:var(--mono)}
.mc-h{width:100%;height:120px;display:block;background:#050c19;border:1px solid #1d2f52;border-radius:8px}.mc-k{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:12px;color:var(--mut);margin:8px 0}.mc-k b{color:var(--fg);font-family:var(--mono)}
.al-row{font-size:12px;color:var(--mut);margin-top:8px;line-height:1.5}.al-row a{color:#8fb4ff}.al-row code{font-family:var(--mono);color:#ffe7a3}
.au2{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:12px}.au2 h4{margin:0 0 6px;font-size:12px;letter-spacing:.8px;text-transform:uppercase;color:var(--mut)}.au2 svg{width:100%;display:block}
@media(max-width:600px){.card{padding:10px}.tv-big{font-size:32px!important}.gw-call .big{font-size:22px}.nav button{padding:6px 10px;font-size:12px}}
.pa-g{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));gap:10px}.pa-b{border:1px solid var(--line);border-radius:10px;padding:9px 11px;background:rgba(9,17,33,.5);min-width:0}.pa-b h4{margin:0 0 7px;font-size:11.5px;letter-spacing:.7px;text-transform:uppercase;color:var(--mut)}
.pa-r{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:5px 0}.pa-r select,.pa-r input{font:inherit;font-size:13px;color:var(--fg);background:#0b1730;border:1px solid #24385a;border-radius:8px;padding:5px 8px;min-width:0}.pa-r input[type=number]{width:110px}.pa-r input.nt{flex:1;min-width:120px}.pa-r label{font-size:12px;color:var(--mut);display:flex;gap:5px;align-items:center}
.pa-r .btn{padding:5px 12px;font-size:12.5px}.pa-ch{display:flex;gap:5px;flex-wrap:wrap;margin-top:6px}.pa-ch button{font:inherit;font-size:11.5px;color:#cfe0ff;background:#0b1730;border:1px solid #24385a;border-radius:999px;padding:2px 9px;cursor:pointer}.pa-ch button:hover{border-color:var(--blue)}
.pa-sw{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0 4px}.pa-sw button{font:inherit;font-size:12px;border-radius:999px;padding:3px 11px;cursor:pointer;border:1px solid #24385a;background:#0b1730;color:var(--mut)}.pa-sw button.on{border-color:#1c6b52;color:var(--green);background:#0b1f1a}
.pa-l{margin-top:8px}.pa-i{display:flex;gap:8px;align-items:center;flex-wrap:wrap;border-top:1px solid var(--line);padding:6px 2px;font-size:12.5px}.pa-i .id{font-family:var(--mono);color:var(--dim);font-size:11.5px}.pa-i .x{margin-left:auto;font-size:11.5px;padding:2px 10px}.pa-i .d{color:var(--mut);font-size:11.5px}
.pa-h{font-size:11.5px;letter-spacing:.7px;text-transform:uppercase;color:var(--mut);margin:12px 0 4px}.pa-log div{font-size:12px;padding:3px 0;border-top:1px dashed #1a2a46}.pa-log b{font-family:var(--mono);color:var(--dim);font-weight:500;margin-right:6px}
.tt{padding:14px 16px 12px;border-bottom:1px solid #1a2a48;background:radial-gradient(900px 260px at 0% -40%,rgba(255,207,90,.10),transparent),rgba(6,14,28,.55)}
.tt-top{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap;justify-content:space-between}.tt-top .tv-k{margin:0}.tt-at{font:11.5px var(--mono);color:var(--mut)}
.tt-warn{margin:8px 0;padding:7px 10px;border-radius:8px;background:#3a1218;color:#ffb3bf;font-size:12.5px}
.tt-h{display:flex;gap:12px 16px;align-items:center;flex-wrap:wrap;margin:10px 0 6px}.tt-hl{font:700 18px var(--mono);letter-spacing:.3px}
.tt-act{display:inline-block;font:800 22px var(--mono);letter-spacing:2px;padding:7px 18px;border-radius:10px;background:#1b2f57;color:#9cc2ff}.tt-act.sm{font-size:12.5px;padding:3px 10px;letter-spacing:1px;border-radius:6px;margin-right:8px}
.tt-act.BUY{background:#0f3d2e;color:#5ff0b9;box-shadow:0 0 26px rgba(45,227,165,.35)}.tt-act.SWITCH{background:#3d2f0f;color:#ffd27a;box-shadow:0 0 26px rgba(255,207,90,.3)}.tt-act.EXIT{background:#4a1220;color:#ff8fa3;box-shadow:0 0 26px rgba(255,95,117,.3)}.tt-act.HOLD{background:#13284d;color:#9cc2ff}
.tt-vw{flex:1 1 320px;min-width:0;font-size:12.5px;color:#cfe0ff;line-height:1.45}.tt-mt{position:relative;height:8px;border-radius:5px;margin:2px 0 6px;background:linear-gradient(90deg,#ff5f75,#4a5878 45%,#4a5878 55%,#2de3a5)}.tt-mt i{position:absolute;top:-4px;width:4px;height:16px;margin-left:-2px;border-radius:2px;background:#fff;box-shadow:0 0 10px #fff}
.tt-g{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:14px;margin-top:8px}@media(max-width:900px){.tt-g{grid-template-columns:minmax(0,1fr)}}
.tt-st{display:grid;grid-template-columns:58px minmax(0,1fr) auto;gap:10px;align-items:center;padding:8px 10px;margin:6px 0;border-radius:9px;background:rgba(13,26,51,.75);border-left:3px solid #4f8cff}
.tt-st .do{font:800 13px var(--mono);letter-spacing:1px}.tt-st.sell{border-color:#ff5f75}.tt-st.sell .do{color:#ff8fa3}.tt-st.buy{border-color:#2de3a5}.tt-st.buy .do{color:#5ff0b9}.tt-st.hold .do{color:#9cc2ff}
.tt-st .nm{font:600 13.5px var(--mono);min-width:0}.tt-st .nm small{display:block;font:12px Inter,sans-serif;color:var(--mut);margin-top:2px;line-height:1.4}.tt-st .v{font:12px var(--mono);color:#cfe0ff;text-align:right;white-space:nowrap}
@media(max-width:600px){.tt-st{grid-template-columns:50px minmax(0,1fr)}.tt-st .v{grid-column:2;text-align:left}}
.tt-if{margin:8px 0;padding:9px 11px;border-radius:10px;border:1px dashed #3a4d72;background:rgba(10,20,40,.5)}.tt-if .k{font-size:10.5px;letter-spacing:1px;text-transform:uppercase;color:var(--mut);margin-bottom:3px}.tt-if b{font:700 14px var(--mono);color:#e8eef9}.tt-if .q{font-size:12px;color:#b8c7e0;margin-top:3px;line-height:1.45}
.tt-gt{display:flex;flex-wrap:wrap;gap:6px;margin:9px 0 2px}.tt-gt .k{width:100%;font-size:10.5px;letter-spacing:1px;text-transform:uppercase;color:var(--mut)}.tt-gt span{font-size:12px;padding:4px 9px;border-radius:999px;border:1px solid #2c3b58;background:rgba(10,20,40,.55);color:#cbd6ea}.tt-gt span.ok{border-color:#1f6b4a;color:#8ff0bf}.tt-gt span.no{border-color:#7a2d3a;color:#ffb3bf;background:rgba(80,20,30,.35)}.tt-gt span b{font-weight:700;margin-right:4px}
.tt-jl{display:block;margin-top:5px;font-size:12px;color:#a9c4ff}.tt-cap{font-size:12px;color:#b8c7e0;margin:8px 0 4px}.tt-why{margin:6px 0 0 18px;padding:0;font-size:12.5px;line-height:1.5;color:#cbd6ea}.tt-why li{margin:3px 0}
.tt-pr{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:8px}.tt-pr>div{background:rgba(13,26,51,.75);border:1px solid #1d2f52;border-radius:10px;padding:8px 10px}
.tt-pr small{display:block;font-size:10.5px;letter-spacing:1px;text-transform:uppercase;color:#8fb4ff}.tt-pr b{display:inline-block;font:800 24px var(--mono);margin:2px 8px 0 0}.tt-pr em{font:normal 12px var(--mono);color:#b8c7e0}.tt-pr p{margin:4px 0 0;font-size:11.5px;color:var(--mut);line-height:1.45}
.tt-fact,.tt-rec{font-size:11.5px;color:var(--mut);line-height:1.5;margin-top:8px}.tt-rec{color:#b8c7e0}.tt-ai{margin-top:8px;padding:8px 10px;border-radius:10px;background:rgba(161,132,255,.08);border:1px solid #3a2f6b;font-size:12px;line-height:1.45}.tt-ai b{color:#cdbcff}.tt-ai .q{color:var(--mut);margin-top:3px}
.tt-ag{margin-top:10px}.tt-ag summary{cursor:pointer;font-size:12.5px;color:#9cc2ff}.tt-vr{display:grid;grid-template-columns:minmax(0,1.6fr) 80px minmax(0,1fr) minmax(0,1.2fr);gap:8px;align-items:baseline;padding:6px 0;border-bottom:1px solid #12223f;font-size:12.5px}
.tt-vr .d{font:700 12px var(--mono)}.tt-vr .h,.tt-vr .w{font:12px var(--mono);color:#b8c7e0}.tt-vr small{grid-column:1/-1;color:var(--mut);font-size:11.5px}@media(max-width:600px){.tt-vr{grid-template-columns:minmax(0,1fr) 70px}.tt-vr .h,.tt-vr .w{grid-column:1/-1}}
.tt-sub{font-size:12px;color:var(--mut);margin:6px 0}.tt-foot{font-size:11px;color:var(--dim);margin-top:8px}.gw-ctx{flex-basis:100%;font-size:12.5px;color:var(--mut);line-height:1.5}.gw-call .tt-link{font-size:14px}.tt-link{display:flex;flex-wrap:wrap;align-items:center;gap:4px;font-size:12.5px;line-height:1.5;color:#cfe0ff}.tt-link a{color:#8fb4ff}
.at-ctl{display:flex;gap:8px 12px;flex-wrap:wrap;align-items:center;margin-bottom:10px;font-size:12px;color:var(--mut)}.at-ctl label{display:flex;gap:6px;align-items:center}.at-ctl select,.at-ctl input{font:inherit;font-size:12.5px;color:var(--fg);background:#0b1730;border:1px solid #24385a;border-radius:7px;padding:4px 8px}.at-ctl .btn{padding:4px 10px;font-size:12px}
.at-bars{display:flex;gap:6px;align-items:flex-end;overflow-x:auto;padding:8px 2px 4px;margin:8px 0}.atb{display:flex;flex-direction:column;align-items:center;gap:3px;min-width:62px;font:inherit;background:none;border:1px solid transparent;border-radius:8px;padding:4px;cursor:pointer;color:var(--mut)}.atb.on{border-color:#4f8cff;background:rgba(79,140,255,.08)}
.atb i{display:block;width:26px;border-radius:4px 4px 0 0}.atb i.up{background:#2de3a5}.atb i.down{background:#ff5f75}.atb b{font:600 11px var(--mono)}.atb small{font-size:10.5px}
.at-h{font-size:11px;letter-spacing:.8px;text-transform:uppercase;color:var(--mut);margin:10px 0 4px}.at-op{display:flex;gap:6px 14px;flex-wrap:wrap;align-items:baseline;padding:6px 2px;border-top:1px solid var(--line);font-size:12.5px}.at-op b{font-family:var(--mono)}.at-op span:last-child{margin-left:auto;font-family:var(--mono)}
.at-day{border:1px solid #1d2f52;border-radius:10px;margin:8px 0;background:rgba(10,20,40,.45)}.at-day>summary{display:flex;gap:6px 14px;flex-wrap:wrap;align-items:baseline;cursor:pointer;padding:9px 12px;font-size:13px}.at-day>summary .dl{font:700 13.5px var(--mono)}.at-day>summary .dn{color:var(--mut);font-size:12px}.at-day>summary b{margin-left:auto;font:800 15px var(--mono)}.at-day>summary small{flex-basis:100%;text-align:right;color:var(--mut);font-size:11px}
.at-day[open]>summary{border-bottom:1px solid #1d2f52}.at-day .tw{padding:4px 8px 8px}.at-t{width:100%}.at-t tr.at-n td{font-size:11.5px;color:var(--mut);padding-top:0;border-top:none}.at-t tr.at-x td{background:rgba(255,95,117,.04)}.at-chk{font-size:12px;color:#b8c7e0;padding:0 12px 10px}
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
async function imLoad() { const [b, rt, ex, at] = await Promise.all([get('broker'), get('real_trades'), get('exit_plan'), get('audit_trail')]); S.pc = (await get('positions_coach').catch(() => null)) || S.pc; if (b) S.im = b; if (rt) S.rt = rt; if (ex) S.ex = ex; if (at) S.at = at; drawOv(); if (!$('t-audit').hidden) drawAudit2(); }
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
    const xp = ((S.ex && S.ex.positions) || []).find((x) => x.open !== false && x.expiry === p.expiry && +x.strike === +p.strike && x.kind === p.kind);
    const tg = xp ? (xp.target ? fnum(xp.target, 2) : 'none') : e ? fnum(long ? e.target : e.stop, 2) + ' EPM' : '—', sp = xp ? fnum(xp.stop, 2) : e ? fnum(long ? e.stop : e.target, 2) + ' EPM' : '—';
    const tr = E('tr'); tr.append(E('td', '', p.name), E('td', 'r num', fnum(p.qty)), E('td', 'r num', fnum(p.avg, 2)), E('td', 'r num', p.ltp == null ? '—' : fnum(p.ltp, 2)),
      E('td', 'r num ' + cl(p.pnl || 0), p.pnl == null ? '—' : sg(Math.round(p.pnl))), E('td', 'r num up', tg), E('td', 'r num down', sp));
    return tr;
  }) : [(() => { const r = E('tr'), c = E('td', 'empty', B && B.ok ? 'No open position in INDmoney' : 'Connect INDmoney to see your positions'); c.colSpan = 7; r.appendChild(c); return r; })()]));
  const od = (B && B.ok && B.orders) || [];
  $('im-ord-note').textContent = od.length ? `${od.length} today` : '—';
  $('im-ord').tBodies[0].replaceChildren(...(od.length ? od.slice(0, 20).map((o) => { const tr = E('tr'); tr.append(E('td', 'num', o.time || ''), E('td', '', o.name || ''), E('td', o.side === 'BUY' ? 'up' : 'down', o.side || ''), E('td', 'r num', fnum(o.qty)), E('td', 'r num', fnum(o.filled)), E('td', 'r num', o.price || '—'), E('td', '', o.status || '')); return tr; })
    : [(() => { const r = E('tr'), c = E('td', 'empty', 'No orders today'); c.colSpan = 7; r.appendChild(c); return r; })()]));
  drawMoves(); exDraw();
}
function moveCard(verb, cls, ins, rows, why) {
  const d = E('div', 'mv'), h = E('div', ''); h.append(E('span', 'vb ' + cls, verb), E('span', 'ins', ins)); d.appendChild(h);
  if (rows && rows.length) { const g = E('div', 'rw'); rows.forEach(([a, b, c]) => { const x = E('div', ''); x.append(E('small', '', a), E('b', c || '', b)); g.appendChild(x); }); d.appendChild(g); }
  if (why) d.appendChild(E('div', 'why', why)); return d;
}
function drawMoves() {
  /* Overview no longer suggests its own trade: one line from the one trade call, which lives on Desk TV */
  const box = $('ai-moves'); if (!box) return;
  const out = [tcLine()];
  const cz = (S.macro || {}).day === today() ? (S.macro || {}).caution : null;
  if (cz && cz.level) out.unshift(moveCard(cz.level === 'HIGH' ? '⚠ CAUTION' : '⚠ WATCH', 'buyp', (cz.moves || []).map((m) => m.text).join(' · ') || 'Shock headlines', null, cz.text + (cz.headlines && cz.headlines[0] ? ' Latest: ' + cz.headlines[0] : '')));
  const ev = ((S.macro || {}).events || []).find((e) => e.status === 'today' || e.status === 'just out');
  if (ev) out.push(moveCard('EVENT', 'both', ev.title, null, ev.status === 'today' ? `${ev.countdown}: ${ev.playbook || ''}` : 'Just out: the call returns 15 minutes after the release.'));
  box.replaceChildren(...out);
  $('ai-note').textContent = 'the one trade lives on Desk TV · sized from your INDmoney buying power';
}

/* ---------------- Desk TV heartbeat: the desk's glowing predicted path + 100 possible paths, live ---------------- */
const HB = { N: 100, inc: [], seed: 7, key: '', flash: 0, flashTxt: '', lastNews: '', raf: 0, t0: 0, ticks: [], lastLive: 0, marks: [], day: '' };
function rnd() { HB.seed = (HB.seed * 16807) % 2147483647; return HB.seed / 2147483647; }
function gauss() { let u = 0, v = 0; while (u === 0) u = rnd(); while (v === 0) v = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
function invN(p) { p = Math.min(0.99, Math.max(0.01, p)); const a = [-39.69683028665376, 220.9460984245205, -275.9285104469687, 138.357751867269, -30.66479806614716, 2.506628277459239], b = [-54.47609879822406, 161.5858368580409, -155.6989798598866, 66.80131188771972, -13.28068155288572], q = p - 0.5, r = q * q; return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1); }
const mOf = (epoch) => Math.floor(((epoch + 19800) % 86400) / 60);
function hbDay() {
  /* today's line: 1-minute candle closes, then every live tick after the last candle; [minute of day (fractional), price] */
  const cs = candles(), dOf = (c) => new Date((c[0] + 19800) * 1000).toISOString().slice(0, 10), last = cs.length ? dOf(cs[cs.length - 1]) : '';
  const pts = cs.filter((c) => dOf(c) === last).map((c) => [mOf(c[0]) + 1, c[4], c[2], c[3], c[1]]);
  if (HB.day !== last) { HB.day = last; HB.ticks = []; HB.marks = []; }
  const lv = (typeof LIVE !== 'undefined' && LIVE['Nifty 50']);
  if (lv && typeof liveAt !== 'undefined' && liveAt && liveAt !== HB.lastLive && Date.now() - liveAt < 15000 && open_()) { HB.lastLive = liveAt; const d = IST(); HB.ticks.push([d.getHours() * 60 + d.getMinutes() + d.getSeconds() / 60, lv[0]]); if (HB.ticks.length > 4000) HB.ticks.splice(0, 1000); }
  const tEnd = pts.length ? pts[pts.length - 1][0] : 0;
  HB.ticks.filter((x) => x[0] > tEnd).forEach((x) => pts.push([x[0], x[1], x[1], x[1], x[1]]));
  return { pts, date: last };
}
function hbModel() {
  const s0 = spot(); if (!s0) return null;
  const ivp = (OC && OC.epm && OC.epm.atm_iv) || ((S.prices && S.prices.indices || {})['India VIX'] || {}).last || 14, live = open_();
  const mins = live ? Math.max(15, 930 - hm()) : 375, K = Math.max(12, Math.min(75, Math.round(mins / 5))), stepMin = mins / K, sdStep = s0 * ivp / 100 * Math.sqrt(stepMin / 375 / 252), sdT = sdStep * Math.sqrt(K);
  const c = callOf(), hit = c && c.hit && (c.direction === 'UP' || c.direction === 'DOWN') ? c.hit / 100 : 0.5, z = invN(hit) * (c && c.direction === 'DOWN' ? -1 : 1);
  const M = S.macro || {}, tone = M.news_tone || {}, D = hbDay(), P = D.pts;
  /* the desk's lean, in NIFTY points, from four inputs: the live call, the last 30 minutes' trend (fading), the news tone, and (before the open) world markets */
  let slope = 0;
  if (live && P.length > 10) { const a = P.slice(-30), n = a.length, mx = a.reduce((s, x) => s + x[0], 0) / n, my = a.reduce((s, x) => s + x[1], 0) / n; let sxy = 0, sxx = 0; a.forEach((x) => { sxy += (x[0] - mx) * (x[1] - my); sxx += (x[0] - mx) ** 2; }); slope = sxx ? sxy / sxx : 0; }
  const tau = 20, rawT = slope * tau * (1 - Math.exp(-mins / tau)), momT = Math.max(-0.6 * sdT, Math.min(0.6 * sdT, rawT)), mScale = rawT ? momT / rawT : 0;
  const g_ = tone.good || 0, b_ = tone.bad || 0, newsT = (g_ - b_) / (g_ + b_ + 3) * 0.25 * sdT;
  const I = M.implied || {}, worldT = !live && M.day === today() && I.nifty_pts != null ? Math.max(-sdT, Math.min(sdT, I.nifty_pts)) : 0;
  const callT = z * sdT, W = walls();
  const pred = [s0];
  for (let k = 1; k <= K; k++) {
    const t = k * stepMin, f = k / K;
    let v = s0 + callT * f + slope * tau * (1 - Math.exp(-t / tau)) * mScale + newsT * f + worldT * Math.min(1, f * 4);
    if (W && W.res && v > W.res && s0 < W.res) v = W.res + (v - W.res) * 0.4;      // the call wall usually caps a rally
    if (W && W.sup && v < W.sup && s0 > W.sup) v = W.sup - (W.sup - v) * 0.4;      // the put wall usually holds a fall
    pred.push(v);
  }
  return { s0, ivp, mins, K, stepMin, sdStep, sdT, call: c, tone, live, P, pred, parts: { trend: momT, call: callT, news: newsT, world: worldT }, walls: W };
}
function hbEnsure(m) {
  const key = m.K + '|' + Math.round(m.sdStep * 10);
  if (HB.key === key && HB.inc.length === HB.N) return;
  HB.key = key; HB.inc = [];
  for (let i = 0; i < HB.N; i++) { const a = new Float32Array(m.K); for (let k = 0; k < m.K; k++) a[k] = gauss(); HB.inc.push(a); }
}
function glowLine(g, xy, col, w, blur) { g.save(); g.shadowColor = col; g.shadowBlur = blur; g.strokeStyle = col; g.lineWidth = w; g.lineJoin = 'round'; g.beginPath(); xy.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke(); g.restore(); }
function hbTC(m) {
  /* the path ahead from the one trade call (backend/trade_call.py): real past sessions most like today, not a straight line */
  const T = S.tc, P = T && T.path; if (!P || !P.glow || !P.t || !P.cloud) return null;
  const age = (Date.now() - Date.parse(T.at)) / 60000;
  if (m.live ? !(T.session === 'live' && T.day === today() && age < 20) : !(T.session === 'closed' && age < 4 * 1440)) return null;
  const r = m.live ? m.s0 / P.glow[0] : T.spot ? m.s0 / T.spot : 1, key = T.at + '|' + r.toFixed(5);
  if (HB.tcKey === key) return HB.tc;
  const sc = (a) => a.map((v) => v * r), glow = sc(P.glow), cloud = P.cloud.map(sc), n = glow.length, band = [];
  const q = (s, p) => { const i = (s.length - 1) * p, a = Math.floor(i), b = Math.min(s.length - 1, a + 1); return s[a] + (s[b] - s[a]) * (i - a); };
  for (let k = 0; k < n; k++) { const c = cloud.map((p) => p[k]).sort((a, b) => a - b); band.push([q(c, 0.1), q(c, 0.25), q(c, 0.75), q(c, 0.9)]); }
  HB.tcKey = key;
  const A = T.ai, aiOk = A && (A.path || []).length >= 2 && (m.live ? A.day === today() : hm() < 555 ? A.day >= T.day : A.day > T.day);
  const ai = aiOk ? A.path.map((w) => [+w.t.slice(0, 2) * 60 + +w.t.slice(3, 5), +w.px]).filter((w) => w[0] >= P.t[0] - 0.5 && w[1] > 0) : [];
  HB.tc = { t: P.t, glow, cloud, band, n, p10: P.p10 * r, p50: P.p50 * r, p90: P.p90 * r, like: P.like, up: P.up_share, k: P.k, open: T.open, view: T.view || {}, live: m.live, ai: ai.length >= 2 ? ai : null, aiP: A && A.prob_up };
  return HB.tc;
}
function hbLegend(tc) {
  const mode = tc ? 'tc' + (tc.ai ? 'ai' : '') : 'model'; if (HB.leg === mode) return; HB.leg = mode;
  const L = tc ? [['#2de3a5', 'today above the open'], ['#ff5f75', 'today below the open'], ['#ffd27a', 'glowing: the most likely path, a real past session most like today, tilted to the desk\'s predicted close (the pulse runs along it)'], ['rgba(255,207,90,.4)', 'shaded: where half, and 8 in 10, of the similar sessions went'], ['rgba(140,160,190,.6)', 'faint: the 40 sessions since 2022 most like today, scaled to today'], ...(tc.ai ? [['#b89cff', 'dotted violet: the AI strategist\'s own path (Claude, scored every day)']] : []), ['rgba(156,194,255,.5)', 'bars: NIFTY futures volume'], ['#ffcf5a', 'NEWS: a headline or alert landed']]
    : [['#2de3a5', 'today above the open'], ['#ff5f75', 'today below the open'], ['#ffd27a', 'glowing: the desk\'s predicted path (simple model: the one trade call is not loaded)'], ['rgba(255,207,90,.4)', 'shaded: where half, and 8 in 10, of the paths go'], ['rgba(140,160,190,.6)', 'faint: 100 possible paths'], ['rgba(156,194,255,.5)', 'bars: NIFTY futures volume'], ['#ffcf5a', 'NEWS: a headline or alert landed']];
  $('hb-leg').replaceChildren(...L.map(([c, t]) => { const s = E('span', ''); const i = E('i', ''); i.style.background = c; s.append(i, document.createTextNode(t)); return s; }));
}
function hbFrame(ts) {
  HB.raf = 0;
  if ($('t-co').hidden || document.hidden) return;
  const cv = $('hb-cv'); if (!cv) return;
  const m = hbModel(); const W = cv.clientWidth, H = cv.clientHeight, dpr = window.devicePixelRatio || 1;
  if (cv.width !== Math.round(W * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  if (!m) { g.fillStyle = '#8ea3c4'; g.font = '13px Inter,sans-serif'; g.fillText('Waiting for NIFTY prices…', 14, H / 2); HB.raf = requestAnimationFrame(hbFrame); return; }
  const tc = hbTC(m); hbLegend(tc);
  const P = m.P.length ? m.P : [[hm(), m.s0, m.s0, m.s0, m.s0]], op = P[0][4], dHi = Math.max(...P.map((x) => x[2])), dLo = Math.min(...P.map((x) => x[3]));
  const top = Math.max(W < 600 ? 92 : 48, (HB.topH || 0) + 22), xNow = W * (W < 600 ? 0.42 : 0.5), xEnd = W - 64;
  const t0 = 555, t1 = m.live ? Math.max(P[P.length - 1][0], 556) : 930, xh = (t) => 8 + (xNow - 8) * (t - t0) / Math.max(1, t1 - t0);
  /* the path ahead: xs (x of each point), pred (the glowing path), cloud (faint paths), band (10/25/75/90th percentile per point) */
  let xs, pred, cloud, band, xa = xNow;
  if (tc) {
    const ta = tc.t[0], tb = tc.t[tc.n - 1] + 1;
    xa = m.live ? xNow : xNow + Math.min(42, (xEnd - xNow) * 0.09);
    xs = tc.t.map((t) => xa + (xEnd - xa) * (t - ta) / Math.max(1, tb - ta)); pred = tc.glow; cloud = tc.cloud; band = tc.band;
  } else {
    hbEnsure(m);
    for (let i = 0; i < HB.N; i++) { const a = HB.inc[i]; for (let j = 0; j < 2; j++) { const k = (rnd() * m.K) | 0; a[k] = a[k] * 0.94 + gauss() * 0.34; } }    // the cloud keeps breathing
    cloud = []; for (let i = 0; i < HB.N; i++) { let nz = 0; const p = [m.s0]; for (let k = 0; k < m.K; k++) { nz += HB.inc[i][k] * m.sdStep; p.push(m.pred[k + 1] + nz); } cloud.push(p); }
    xs = m.pred.map((_, k) => xNow + (xEnd - xNow) * k / m.K); pred = m.pred;
    band = pred.map((v, k) => { const s = m.sdStep * Math.sqrt(k); return [v - 1.2816 * s, v - 0.6745 * s, v + 0.6745 * s, v + 1.2816 * s]; });
  }
  const n = pred.length, ends = cloud.map((p) => p[p.length - 1]), aiv = tc && tc.ai ? tc.ai.map((w) => w[1]) : [];
  let lo = Math.min(dLo, m.s0, ...pred, ...band.map((b) => b[0]), ...aiv), hi = Math.max(dHi, m.s0, ...pred, ...band.map((b) => b[3]), ...aiv); const pad = (hi - lo) * 0.07; lo -= pad; hi += pad;
  const y = (v) => H - 24 - (v - lo) / (hi - lo) * (H - 24 - top);
  g.strokeStyle = 'rgba(79,140,255,.07)'; g.lineWidth = 1; for (let i = 1; i < 6; i++) { g.beginPath(); g.moveTo(0, top - 10 + i * (H - top) / 6); g.lineTo(W, top - 10 + i * (H - top) / 6); g.stroke(); }
  /* the day's move: the open, the high and the low */
  g.setLineDash([3, 4]); g.strokeStyle = 'rgba(200,215,240,.35)'; g.beginPath(); g.moveTo(8, y(op)); g.lineTo(xNow, y(op)); g.stroke(); g.setLineDash([]);
  g.font = '10.5px JetBrains Mono,monospace'; g.fillStyle = '#8ea3c4'; g.textAlign = 'right'; g.fillText('open ' + fnum(op), xNow - 16, y(op) + 13); g.textAlign = 'left';
  const iH = P.findIndex((x) => x[2] === dHi), iL = P.findIndex((x) => x[3] === dLo);
  if (iH >= 0) { g.fillStyle = '#2de3a5'; g.fillText('▲ high ' + fnum(dHi), Math.min(xNow - 110, Math.max(8, xh(P[iH][0]) - 40)), y(dHi) - 6); }
  if (iL >= 0) { g.fillStyle = '#ff5f75'; g.fillText('▼ low ' + fnum(dLo), Math.min(xNow - 100, Math.max(8, xh(P[iL][0]) - 36)), y(dLo) + 14); }
  /* where half, and 8 in 10, of the paths go */
  [[0, 3, 'rgba(255,207,90,.07)'], [1, 2, 'rgba(255,207,90,.13)']].forEach(([a, b, c]) => { g.fillStyle = c; g.beginPath(); for (let k = 0; k < n; k++) g.lineTo(xs[k], y(band[k][b])); for (let k = n - 1; k >= 0; k--) g.lineTo(xs[k], y(band[k][a])); g.closePath(); g.fill(); });
  const fl = HB.flash > ts ? (HB.flash - ts) / 2500 : 0, hiI = tc ? Math.floor((ts - HB.t0) / 2600) % cloud.length : -1;
  cloud.forEach((p, i) => {                                                 // the faint cloud
    const up = p[p.length - 1] >= p[0];
    g.strokeStyle = fl ? `rgba(255,190,80,${0.05 + fl * 0.25})` : up ? `rgba(45,227,165,${tc ? 0.11 : 0.07})` : `rgba(255,95,117,${tc ? 0.11 : 0.07})`; g.lineWidth = 0.8;
    g.beginPath(); p.forEach((v, k) => (k ? g.lineTo(xs[k], y(v)) : g.moveTo(xs[k], y(v)))); g.stroke();
  });
  if (hiI >= 0) { const p = cloud[hiI], fade = Math.sin(((ts - HB.t0) % 2600) / 2600 * Math.PI); g.strokeStyle = `rgba(190,210,245,${0.1 + 0.28 * fade})`; g.lineWidth = 1.1; g.beginPath(); p.forEach((v, k) => (k ? g.lineTo(xs[k], y(v)) : g.moveTo(xs[k], y(v)))); g.stroke(); }
  const pmv = N50 && N50.day === today() && N50.volume && N50.volume.per_min;        // futures volume under today's line
  if (pmv) { const ks = Object.keys(pmv), vm = Math.max(...ks.map((k) => pmv[k])), base = H - 24; ks.forEach((k) => { const t = +k.slice(0, 2) * 60 + +k.slice(3), x = xh(t + 1), hgt = pmv[k] / vm * 26; g.fillStyle = 'rgba(156,194,255,.28)'; g.fillRect(x, base - hgt, Math.max(1, (xNow - 8) / Math.max(60, t1 - t0) * 0.8), hgt); }); }
  /* today's line: green above the open, red below, glowing */
  const day = P.map((x) => [xh(x[0]), y(x[1])]).concat([[xNow, y(m.s0)]]);
  g.save(); g.beginPath(); g.rect(0, 0, W, y(op)); g.clip(); glowLine(g, day, '#2de3a5', 2.2, 10); g.restore();
  g.save(); g.beginPath(); g.rect(0, y(op), W, H); g.clip(); glowLine(g, day, '#ff5f75', 2.2, 10); g.restore();
  HB.marks.forEach((k) => { const x = xh(k.t); g.strokeStyle = 'rgba(255,190,80,.55)'; g.setLineDash([2, 3]); g.beginPath(); g.moveTo(x, top - 6); g.lineTo(x, H - 24); g.stroke(); g.setLineDash([]); g.fillStyle = '#ffcf5a'; g.font = '9.5px Inter,sans-serif'; g.fillText('NEWS', x + 2, top + 2); });
  /* overnight: from today's close to the predicted open */
  if (tc && !m.live && tc.open) {
    g.setLineDash([2, 4]); g.strokeStyle = 'rgba(255,210,122,.75)'; g.lineWidth = 1.4; g.beginPath(); g.moveTo(xNow, y(m.s0)); g.lineTo(xa, y(pred[0])); g.stroke(); g.setLineDash([]);
    g.fillStyle = '#ffd27a'; g.font = '700 10.5px JetBrains Mono,monospace'; const tx = 'open ≈ ' + fnum(pred[0]) + ' (' + (tc.open.pts >= 0 ? '+' : '−') + fnum(Math.abs(tc.open.pts)) + ')';
    g.fillText(tx, Math.min(W - g.measureText(tx).width - 6, xa + 4), y(pred[0]) + (tc.open.pts < 0 ? 16 : -8));
  }
  /* the AI strategist's own path, dotted, for comparison */
  if (tc && tc.ai) {
    const ta = tc.t[0], tb = tc.t[tc.n - 1] + 1, xt = (t) => xa + (xEnd - xa) * (Math.max(ta, t) - ta) / Math.max(1, tb - ta), ap = tc.ai.map(([t, v]) => [xt(t), y(v)]);
    g.save(); g.setLineDash([5, 4]); g.shadowColor = '#b89cff'; g.shadowBlur = 8; g.strokeStyle = 'rgba(184,156,255,.9)'; g.lineWidth = 1.8; g.beginPath(); ap.forEach(([x, yy], i) => (i ? g.lineTo(x, yy) : g.moveTo(x, yy))); g.stroke(); g.restore();
    g.fillStyle = '#b89cff'; ap.forEach(([x, yy]) => { g.beginPath(); g.arc(x, yy, 2.6, 0, 2 * Math.PI); g.fill(); });
    const [lx, ly] = ap[ap.length - 1]; g.font = '700 10.5px JetBrains Mono,monospace'; g.fillText('AI ' + fnum(tc.ai[tc.ai.length - 1][1]), Math.min(W - 70, lx - 70), ly + 16);
  }
  /* the predicted path: a glowing real-shaped path with a pulse running along it */
  const sd = tc ? (tc.p90 - tc.p10) / 2.56 : m.sdT, end = pred[n - 1], col = end - pred[0] > 0.1 * sd ? '#5ff0b9' : end - pred[0] < -0.1 * sd ? '#ff8fa3' : '#ffd27a', pxy = pred.map((v, k) => [xs[k], y(v)]);
  const ph = ((ts - HB.t0) % 1100) / 1100, beat = ph < 0.12 ? Math.sin(ph / 0.12 * Math.PI) : ph > 0.22 && ph < 0.34 ? 0.6 * Math.sin((ph - 0.22) / 0.12 * Math.PI) : 0;
  g.save(); g.globalAlpha = 0.22 + 0.12 * beat; glowLine(g, pxy, col, 9, 26); g.restore();     // the halo
  glowLine(g, pxy, col, 2.6 + 1.2 * beat, 14 + 16 * beat);
  glowLine(g, pxy, 'rgba(255,255,255,.55)', 0.9, 4);                                           // the bright core
  const u = ((ts - HB.t0) % 3200) / 3200, kf = u * (n - 1), k0 = Math.floor(kf), fr = kf - k0, k1 = Math.min(n - 1, k0 + 1), px_ = pxy[k0][0] + (pxy[k1][0] - pxy[k0][0]) * fr, py_ = pxy[k0][1] + (pxy[k1][1] - pxy[k0][1]) * fr;
  const tail = pxy.slice(Math.max(0, k0 - Math.max(3, Math.round(n * 0.12))), k0 + 1).concat([[px_, py_]]); if (tail.length > 1) glowLine(g, tail, '#fff6d8', 2.4, 18);   // the comet tail behind the pulse
  const rg = g.createRadialGradient(px_, py_, 0, px_, py_, 14); rg.addColorStop(0, 'rgba(255,255,255,.95)'); rg.addColorStop(0.3, col); rg.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = rg; g.beginPath(); g.arc(px_, py_, 14, 0, 2 * Math.PI); g.fill();
  if (tc) {                                                                 // 8 in 10 of the similar sessions closed inside this bar
    const xb = xEnd + 10; g.strokeStyle = 'rgba(255,210,122,.8)'; g.lineWidth = 2; g.beginPath(); g.moveTo(xb, y(tc.p90)); g.lineTo(xb, y(tc.p10)); g.moveTo(xb - 4, y(tc.p90)); g.lineTo(xb + 4, y(tc.p90)); g.moveTo(xb - 4, y(tc.p10)); g.lineTo(xb + 4, y(tc.p10)); g.stroke();
    g.fillStyle = col; g.beginPath(); g.arc(xb, y(tc.p50), 4, 0, 2 * Math.PI); g.fill();
    g.font = '10px JetBrains Mono,monospace'; g.fillStyle = '#b8c7e0'; g.fillText(fnum(tc.p90), xb - 22, y(tc.p90) - 5); g.fillText(fnum(tc.p10), xb - 22, y(tc.p10) + 13);
  }
  g.fillStyle = col; g.font = '700 11.5px JetBrains Mono,monospace'; g.fillText((tc ? 'close ≈ ' : '') + fnum(end), Math.min(W - (tc ? 128 : 58), xEnd - (tc ? 92 : 30)), y(end) - 10);
  g.fillStyle = 'rgba(45,227,165,' + (0.25 + 0.5 * beat) + ')'; g.beginPath(); g.arc(xNow, y(m.s0), 5 + 10 * beat, 0, 2 * Math.PI); g.fill(); g.fillStyle = '#e8eef9'; g.beginPath(); g.arc(xNow, y(m.s0), 3.5, 0, 2 * Math.PI); g.fill();
  g.fillStyle = '#8ea3c4'; g.font = '11px JetBrains Mono,monospace'; if (!tc) [hi - pad, (hi + lo) / 2, lo + pad].forEach((v) => g.fillText(fnum(v), W - 54, y(v) + 4));
  g.fillText('09:15', 8, H - 8); g.fillText(m.live ? 'now' : '15:30', xNow - 14, H - 8); g.fillText(m.live ? '15:30' : 'next session', W - (m.live ? 44 : 86), H - 8);
  if (!HB.tx || ts - HB.tx > 400) {
    HB.tx = ts;
    /* the day's change: against yesterday's close while the session is live (what "today" means to a trader), else since the open */
    const pcl = m.live && S.tc && S.tc.session === 'live' && S.tc.prev_close ? +S.tc.prev_close : null, base = pcl || op, dm = m.s0 - base, dl = pcl ? 'today' : 'since the open', f = (v) => (v >= 0 ? '+' : '−') + fnum(Math.abs(v));
    let t1_, t2_;
    if (tc) {
      const V = tc.view, sl = V.strength === 'edge' ? 'a tested edge' : V.strength === 'lean' ? 'a lean, not an edge' : 'no tested edge';
      t1_ = `NIFTY <b>${fnum(m.s0, 1)}</b> · ${dl} <b class="${dm >= 0 ? 'up' : 'down'}">${f(dm)} (${pc(dm / base * 100)})</b> · ` + (m.live ? '' : tc.open ? `predicted open <b style="color:#ffd27a">${fnum(tc.open.px)} (${f(tc.open.pts)})</b> · ` : '') + `predicted close <b style="color:${col}">${fnum(end)} (${f(end - m.s0)})</b>`;
      const rv_ = RV();
      t2_ = `glowing path: the most typical of the ${tc.k} sessions since 2022 most like ${m.live ? 'today so far' : 'the predicted open'} (closest: ${tc.like}) · 8 in 10 of them closed ${fnum(tc.p10)}–${fnum(tc.p90)} · ` + (S.tc && S.tc.flow && rv_ ? `a range, not a call: the call is your rule's (${rv_.short})` : `the agents: ${V.right_in_100} in 100 ${V.p_up >= 0.5 ? 'up' : 'down'}, ${sl}`);
    } else {
      const above = ends.filter((v) => v >= m.s0).length, pr = m.parts;
      t1_ = `NIFTY <b>${fnum(m.s0, 1)}</b> · ${dl} <b class="${dm >= 0 ? 'up' : 'down'}">${f(dm)} (${pc(dm / base * 100)})</b> · desk's path ${m.live ? 'to 15:30' : 'for the next session'}: <b style="color:${col}">${fnum(end)} (${f(end - m.s0)})</b>`;
      t2_ = `why: ${m.live ? 'live' : 'latest'} call ${f(pr.call)} · trend ${f(pr.trend)} · news ${f(pr.news)}${m.live ? '' : ' · world ' + f(pr.world)} · ${above} of 100 paths end higher · range ±${fnum(m.sdT)}`;
    }
    $('hb-top').innerHTML = t1_ + `<br><span style="color:#8ea3c4">${t2_}</span>` + (fl ? `<br><b style="color:#ffd27a">NEWS · ${HB.flashTxt}</b>` : '');
    HB.topH = $('hb-top').offsetHeight;
  }
  HB.raf = requestAnimationFrame(hbFrame);
}
function hbNews() {
  const M = S.macro || {}, a = (M.alerts || [])[0], n = (S.news || [])[S.news ? S.news.length - 1 : 0], key = (a ? a.key : '') + '|' + (n ? n.headline : '');
  if (HB.lastNews && key !== HB.lastNews) {
    HB.flash = performance.now() + 2500; HB.flashTxt = a && a.key === key.split('|')[0] ? a.title : (n ? String(n.headline).slice(0, 90) : '');
    if (open_()) { const d = IST(); HB.marks.push({ t: d.getHours() * 60 + d.getMinutes(), txt: HB.flashTxt }); HB.marks = HB.marks.slice(-12); }
  }
  HB.lastNews = key;
}
function hbStart() {
  if (!$('hb-cv')) return;
  if (!HB.t0) HB.t0 = performance.now();
  if (!HB.raf) HB.raf = requestAnimationFrame(hbFrame);
}
setInterval(hbNews, 2000);
document.addEventListener('visibilitychange', () => { if (!document.hidden && !$('t-co').hidden) hbStart(); });

/* ---------------- THE ONE TRADE (backend/trade_call.py, docs/data/trade_call.json): the only options suggestion on the dashboard ---------------- */
const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
const dmy = (s) => { const d = String(s || ''); return d.length >= 10 ? +d.slice(8, 10) + ' ' + MON[+d.slice(5, 7) - 1] + (d.slice(0, 4) !== today().slice(0, 4) ? ' ' + d.slice(0, 4) : '') : d; };
const ACT = { BUY: 'BUY', SWITCH: 'SWITCH', EXIT: 'SELL', HOLD: 'HOLD', WAIT: 'WAIT' };
const RV = () => (window.FLW && window.FLW.verdict ? window.FLW.verdict() : null);   /* window.: brain.js has its own FLW (the flows study) */   /* the desk's only call: your rule (docs/flow.js) */
/* One word per option you hold: when any desk's latest read says SELL (the coach, the plan card or the exit plan), every screen says SELL. */
function sellWord(key) {
  const d = today(), T = S.tc, st = T && T.day === d ? ((T.plan || {}).steps || []).find((x) => x.expiry && `NIFTY|${x.expiry}|${Math.round(x.strike)}|${x.kind}` === key) : null;
  const co = S.pc && S.pc.day === d ? (S.pc.legs || []).find((l) => l.key === key) : null, ex = S.ex && String(S.ex.at || '').slice(0, 10) === d ? (S.ex.positions || []).find((p) => p.key === key) : null;
  return co && co.action === 'SELL' ? { why: co.why } : st && st.do === 'SELL' ? { why: st.why } : ex && ex.open !== false && (ex.advice || {}).action === 'SELL' ? { why: ex.advice.why } : null;
}
window.sellWord = sellWord;                                                   /* books.js and agents.js show the same word */
function tcAge() { const T = S.tc; return T && T.at ? (Date.now() - Date.parse(T.at)) / 60000 : null; }
function tcLine() {
  /* one line for other pages: what the one trade says now, with a link to Desk TV */
  const T = S.tc, d = E('div', 'tt-link'); if (!T || !T.plan) { d.textContent = 'The one trade to take is on Desk TV.'; return d; }
  const P = T.plan, V = T.view || {}, c = P.candidate, b = E('span', 'tt-act sm ' + P.action, ACT[P.action] || P.action);
  const what = ['BUY', 'SWITCH', 'EXIT'].includes(P.action) ? P.steps.filter((s) => s.do !== 'HOLD').map((s) => `${s.do} ${s.name}`).join(' · ') : P.headline;
  const a = E('a', '', 'Open Desk TV →'); a.href = '#'; a.onclick = (e) => { e.preventDefault(); setTab('co'); window.scrollTo(0, 0); };
  const rv = RV(), ruled = !!T.flow;
  const bl = ['BUY', 'SWITCH'].includes(P.action) ? [] : (P.gates || []).filter((x) => x.ok === false).map((x) => x.id === 'edge' ? (ruled ? 'your rule is not firing' : 'no edge') : x.id === 'money' ? 'not enough money for 1 lot' : x.id === 'side' ? 'you already hold that side' : x.id === 'rebuy' ? 'no rebuy right after a stop' : x.id === 'time' ? 'outside 09:45–14:45' : x.id === 'trend' ? 'the 2-hour call has not fired with it' : x.id === 'days' ? 'under 3 days to expiry' : 'expiry day');
  const who = ruled ? `your rule: ${rv ? rv.short : 'waiting'}` : `the agents: ${V.right_in_100} in 100 ${V.p_up >= 0.5 ? 'up' : 'down'}`;
  d.append(b, E('span', '', `${what} · ${who}${bl.length ? ' · no BUY because: ' + bl.join(', ') : ''}${!ruled && c && P.action === 'WAIT' ? ` · if you trade anyway: NIFTY ${fnum(c.strike)} ${c.kind}` : ''} · `), a);
  return d;
}
function ttDraw() {
  const box = $('tv-trade'); if (!box) return;
  const T = S.tc;
  if (!T || !T.plan) { box.replaceChildren(E('div', 'tv-k gold', 'The one trade'), E('div', 'tt-sub', 'Waiting for the engine\'s first trade call (backend/trade_call.py). It runs every 30 seconds in market hours.')); return; }
  const P = T.plan, V = T.view || {}, C = P.capital || {}, live = T.session === 'live', age = tcAge();
  const h = E('div', 'tt-top'); h.append(E('span', 'tv-k gold', 'The one trade · the only options suggestion on this dashboard'), E('span', 'tt-at', (live ? 'live' : 'plan for the next session') + ' · built ' + String(T.at || '').slice(11, 16) + ' IST'));
  const els = [h];
  if (open_() && age != null && age > 5) els.push(E('div', 'tt-warn', `The engine's last update was ${Math.round(age)} minutes ago: treat this as stale until it refreshes.`));
  const hd = E('div', 'tt-h'); hd.append(E('span', 'tt-act ' + P.action, ACT[P.action] || P.action), E('span', 'tt-hl', P.headline));
  const vw = E('div', 'tt-vw'), mt = E('div', 'tt-mt'), mk = E('i', ''), rv = RV(), A = T.agents;
  if (T.flow && rv) {
    /* your rule decides: the marker is the share of NIFTY's weight rising (last read when the market is shut) */
    const b = rv.live ? rv.R.breadth : (rv.R.last || {}).breadth;
    mk.style.left = Math.round(b ? b.w_up : 50) + '%'; mt.append(mk);
    vw.append(mt, E('span', '', `Your rule: ${rv.short}${b ? ` · ${Math.round(b.w_up)}% of NIFTY's weight rising${rv.live ? '' : ' at the last read'}` : ''}${A && A.side !== 'NONE' ? ` · the other agents: ${A.agree} with it, ${A.against} against (opinions only)` : ''}`));
  } else {
    mk.style.left = Math.round((V.p_up || 0.5) * 100) + '%'; mt.append(mk);
    const sl = V.strength === 'edge' ? 'a tested edge: the desk trades it' : V.strength === 'lean' ? 'a lean, not an edge (the desk trades at 55 or better)' : 'no tested edge: a coin is 50';
    vw.append(mt, E('span', '', `The agents together: ${V.right_in_100} in 100 that NIFTY goes ${V.p_up >= 0.5 ? 'up' : 'down'}${live ? ' from here' : ' after the open'} · ${sl} · ${V.proven} of ${(T.voters || []).length} agents have a tested record`));
  }
  hd.append(vw); els.push(hd);
  if ((P.gates || []).length && P.action !== 'BUY' && P.action !== 'SWITCH') {
    /* why there is no BUY: the five checks a BUY must pass, and where each stands now */
    const gt = E('div', 'tt-gt'), bl = P.gates.filter((x) => x.ok === false);
    gt.append(E('div', 'k', bl.length ? `Why no BUY: ${bl.length} of ${P.gates.length} checks block it` : 'Every check passes'));
    P.gates.forEach((x) => { const c = E('span', x.ok === true ? 'ok' : x.ok === false ? 'no' : ''); c.append(E('b', '', x.ok === true ? '✓' : x.ok === false ? '✗' : '?'), document.createTextNode(`${x.label} · now ${x.now}`)); gt.append(c); });
    els.push(gt);
  }
  const g = E('div', 'tt-g'), L = E('div', ''), R = E('div', '');
  /* the steps for your account */
  (P.steps || []).forEach((s0) => {
    /* one voice: a sale the coach has called since this plan was built shows at once, and a straddle leg always repeats the coach */
    const co = s0.do === 'HOLD' && s0.expiry ? sellWord(`NIFTY|${s0.expiry}|${Math.round(s0.strike)}|${s0.kind}`) : null, s = co ? { ...s0, do: 'SELL', why: co.why } : s0;
    const r = E('div', 'tt-st ' + s.do.toLowerCase()), nm = E('div', 'nm');
    nm.append(document.createTextNode(s.name + (s.lots ? ` · ${s.lots} lot${s.lots > 1 ? 's' : ''} (${fnum(s.qty)})` : s.qty ? ` · qty ${fnum(s.qty)}` : '')));
    nm.append(E('small', '', [s.why, s.do === 'BUY' && s.target ? `target ${fnum(s.target, 2)} · stop ${fnum(s.stop, 2)}` : s.do === 'HOLD' && s.stop ? `stop ${fnum(s.stop, 2)}${s.target ? ' · target ' + fnum(s.target, 2) : ''}` : ''].filter(Boolean).join(' · ')));
    r.append(E('span', 'do', s.do), nm, E('span', 'v', [s.px ? '@ ' + fnum(s.px, 2) : '', s.value_rs != null ? inr(s.value_rs) : ''].filter(Boolean).join(' · ')));
    L.append(r);
  });
  const c = P.if_you_trade;
  if (c) {
    const f = E('div', 'tt-if'), lots = c.lots;
    f.append(E('div', 'k', T.flow ? 'Your rule\'s option · not a buy for your account now (see the checks)' : P.action === 'WAIT' ? 'Not the desk\'s call · if you trade anyway, take only this one' : 'Not a buy now · the one option for this view'));
    f.append(E('b', '', `BUY NIFTY ${fnum(c.strike)} ${c.kind} · ${dmy(c.expiry)} expiry · near ${fnum(c.px, 2)}`));
    f.append(E('div', 'q', [lots == null ? `1 lot (${c.lot}) = ${inr(c.cost_per_lot)}` : lots ? `${lots} lot${lots > 1 ? 's' : ''} = ${inr(lots * c.cost_per_lot)}` : `1 lot = ${inr(c.cost_per_lot)}: more than you have for it`,
      c.target ? `target ${fnum(c.target, 2)}` : '', c.stop ? `stop ${fnum(c.stop, 2)}` : '', c.max_loss_rs ? `most you lose at the stop ${inr(c.max_loss_rs)}` : '', `exits tested ${c.horizon === 'today' ? 'for today' : 'over the session'}`].filter(Boolean).join(' · ')));
    const jl = E('a', 'tt-jl', 'The same side with a breakeven within 50 points, and what it does to your positions: see the payoff below ↓'); jl.href = '#tv-pf';
    jl.onclick = (e) => { e.preventDefault(); const t = $('tv-pf'); if (t) t.scrollIntoView({ behavior: 'smooth', block: 'start' }); };
    f.append(jl);
    L.append(f);
  }
  if (!(P.steps || []).length && !c) L.append(E('div', 'tt-sub', 'Nothing to do: no position to manage and no option worth naming.'));
  L.append(E('div', 'tt-cap', C.buying_power == null ? 'Connect INDmoney to size this from your F&O buying power.' : `Money for it: F&O buying power ${inr(C.buying_power)}${C.freed_by_sells ? ` + ${inr(C.freed_by_sells)} from the sells` : ''} = ${inr(C.available)} · at most ${C.max_lots} lots · 1 lot = ${C.lot} · new buys only ${P.entry_window} IST`));
  if ((P.why || []).length) { const u = E('ul', 'tt-why'); P.why.forEach((w) => u.append(E('li', '', w))); L.append(u); }
  /* the predictions */
  const pr = E('div', 'tt-pr'), O = T.open, Cl = T.close;
  if (O) { const d = E('div', ''); d.append(E('small', '', 'Predicted open · next session'), E('b', O.pts >= 0 ? 'up' : 'down', fnum(O.px)), E('em', O.pts >= 0 ? 'up' : 'down', `${O.pts >= 0 ? '+' : '−'}${fnum(Math.abs(O.pts))} pts (${pc(O.pct)})`), E('p', '', `${(O.inputs || []).join(' · ')}${(O.inputs || []).length ? '. ' : ''}This model called the gap's direction right ${O.hit}% of ${O.tested_days} tested days. ${O.note}`)); pr.append(d); }
  else if (live && T.prev_close) { const d0 = hbDay().pts, op = d0.length ? d0[0][4] : null; if (op) { const d = E('div', ''), gp = op - T.prev_close; d.append(E('small', '', 'Today\'s open'), E('b', gp >= 0 ? 'up' : 'down', fnum(op)), E('em', gp >= 0 ? 'up' : 'down', `${gp >= 0 ? '+' : '−'}${fnum(Math.abs(gp))} pts vs yesterday's close`), E('p', '', 'The open is the most predictable part of the day: see the record below.')); pr.append(d); } }
  const an = (T.voters || []).find((v) => /^Similar past days/.test(v.name));
  if (Cl) { const d = E('div', ''), mv = Cl.p50 - (live ? T.spot : (O ? O.px : T.spot)); d.append(E('small', '', 'Predicted close · 15:30'), E('b', mv >= 0 ? 'up' : 'down', fnum(Cl.p50)), E('em', '', `8 in 10: ${fnum(Cl.p10)} – ${fnum(Cl.p90)}`), E('p', '', `${(T.path || {}).k || 40} past sessions since 2022 most like ${live ? 'today so far' : 'the predicted open'}; the closest: ${dmy(Cl.like)}. ${Math.round(((T.path || {}).up_share || 0) * 100)} of 100 of them ${live ? 'rose from here' : 'closed above their open'}${an && an.hit ? `, but tested on ${fnum(an.days)} days this read is right only ${an.hit}% of the time: a range, not a direction` : ''}.`)); pr.append(d); }
  R.append(pr);
  const F = T.facts || {};
  if (F.first30_range_share_pct != null) R.append(E('div', 'tt-fact', `What 1,216 sessions of 1-minute NIFTY (2022–2026) say: the first 30 minutes make ${Math.round(F.first30_range_share_pct)}% of the day's range and set the day's high or low by 09:45 on ${Math.round(F.high_low_by_0945_pct)}% of days. After that, the rest of the day follows the first 30 minutes only ${F.rest_follows_first30_pct}% of the time. The open is where the measured edge is (the gap's direction: ${F.gap_right_pct}% right, ${F.gap_big_right_pct}% when a big gap is expected); the rest of the day is close to a coin.`));
  const rc = T.record || {}, cnt = (x) => x && x.of ? `${x.right} of ${x.of} (${x.pct}%)` : 'no days yet';
  R.append(E('div', 'tt-rec', `Live record, scored at 15:31 every day: open direction ${cnt(rc.open)} · close direction ${cnt(rc.close_direction)} · close inside the 8-in-10 range ${cnt(rc.close_in_range)}${rc.ai && rc.ai.of ? ` · AI strategist's close ${cnt(rc.ai)}` : ''}${rc.ai_open && rc.ai_open.of ? ` · AI strategist's open ${cnt(rc.ai_open)}` : ''}.`));
  if (T.ai && T.ai.direction) {
    const X = T.ai, a = E('div', 'tt-ai'), lv = [X.open && X.open.pts != null ? `open ${X.open.pts >= 0 ? '+' : '−'}${fnum(Math.abs(X.open.pts))} pts` : '', X.close && X.close.p50 ? `close ${fnum(X.close.p50)}${X.close.low && X.close.high ? ` (${fnum(X.close.low)}–${fnum(X.close.high)})` : ''}` : ''].filter(Boolean).join(' · ');
    a.append(E('b', '', `AI strategist's opinion (Claude, every hour; your rule decides)${X.time ? ' · ' + X.time : ''}: ${X.direction}${X.prob_up != null ? ` · ${Math.round(X.prob_up * 100)} in 100 up from 09:45` : ''}${lv ? ' · ' + lv : ''}`), E('div', '', String(X.why || '')));
    if (X.open && X.open.why) a.append(E('div', 'q', 'The open: ' + X.open.why));
    if (X.trade) a.append(E('div', 'q', 'On your rule\'s trade: ' + X.trade + (T.flow ? ' (an opinion: only your rule buys)' : ' (one view among the agents; the one trade above already weighs it by its record)')));
    if ((X.watch || []).length) a.append(E('div', 'q', 'Watching: ' + X.watch.join(' · ')));
    R.append(a);
  }
  g.append(L, R); els.push(g);
  /* the agents and how much each counts */
  const dt = E('details', 'tt-ag'); dt.append(E('summary', '', T.flow ? `The ${(T.voters || []).length} forecasting agents and their records (opinions: your rule alone decides)` : `How the ${(T.voters || []).length} agents voted, and how much each counts`));
  (T.voters || []).forEach((v) => { const r = E('div', 'tt-vr'); r.append(E('span', 'n', v.name), E('span', 'd ' + (v.direction === 'UP' ? 'up' : v.direction === 'DOWN' ? 'down' : ''), v.direction), E('span', 'h', v.days ? `${v.hit != null ? v.hit + '% right' : '—'} of ${fnum(v.days)} days` : 'no record yet'), E('span', 'w', v.weight ? 'counts ' + v.weight : 'shown, not counted: ' + v.unweighted)); if (v.note) r.append(E('small', '', v.note)); dt.append(r); });
  dt.append(E('p', 'tt-sub', T.flow ? 'Your rule decides the side. Since 23 Dec the one trade buys only when the 2-hour call fires the same way (11:46–13:59, 3 or more days to expiry), because your rule alone, bought in the morning, lost in the tests. The EMA9/VWAP desk and the setup engine still follow your rule from 09:45 to 14:45. At most 2 lots. The straddle desk buys one paper straddle every trading day (both sides, so not a direction call). These agents are kept as opinions, each with its measured record, and the panel above shows which of them agree with your rule right now.' : 'Each agent counts by its measured record: the square root of its tested days (up to 500) when it is right more often than a coin. They share most of their inputs, so their edges are averaged, not added. The desk buys only on 55 in 100 or better, between 09:45 and 14:45, never on options that expire today, at most 2 lots.'));
  els.push(dt, E('div', 'tt-foot', 'A suggestion only: nothing is ordered for you; you place it on INDmoney. Not investment advice.'));
  box.replaceChildren(...els);
}
async function tcLoad() { if ($('t-co').hidden && $('t-over').hidden && $('t-fno').hidden) return; const t = await get('trade_call'); if (t) { S.tc = t; ttDraw(); drawMoves(); } }
setInterval(tcLoad, 15000); setTimeout(tcLoad, 900); window.tcLine = tcLine;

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
  const call = $('gw-call'); call.replaceChildren(tcLine(), E('div', 'gw-ctx', c ? `Context, not a call: the world factors say ${c.headline.charAt(0).toLowerCase() + c.headline.slice(1)}. ${c.measured || ''} Only your rule (the 50 stocks and the option money) decides calls or puts.` : 'The live call starts before 09:15 on market days.'));
  const cz = M.day === today() ? M.caution : null; if (cz && cz.level) lines.push(`<b style="color:#ff8fa3">${cz.level === 'HIGH' ? 'CAUTION' : 'WATCH'}</b>: ${(cz.moves || []).map((m) => m.text).join(', ') || 'shock headlines'}. A shock against Indian shares may be building. Context for your rule: the desk buys only what your rule says, and it sees a real selloff in the 50 stocks and the option money as it happens.`);
  const h = hz(), mv = (ep.moves || {})[h], rg = (ep.ranges || {})[h];
  if (mv && rg) lines.push(`Expected range ${h === 'today' ? 'for the rest of today' : 'next session'}: <b>${fnum(rg[0])} – ${fnum(rg[1])}</b> (±${fnum(mv)} points, ATM IV ${ep.atm_iv}%). NIFTY ends inside it about two times in three.`);
  if (W && W.res && W.sup) lines.push(`Resistance <b>${fnum(W.res)}</b> (the most call open interest) · support <b>${fnum(W.sup)}</b> (the most put open interest).`);
  if (W && W.pcr) lines.push(`Put-call ratio <b>${W.pcr.toFixed(2)}</b>: ${W.pcr >= 1.2 ? 'far more puts written than calls, writers are defending the downside (supportive)' : W.pcr <= 0.8 ? 'far more calls written, writers are capping the upside (heavy)' : 'balanced: no strong push from option writers'}.`);
  const IR = OC && OC.iv_rank; if (IR && IR.pct != null) lines.push(`Option prices: ATM IV <b>${IR.iv}%</b>, higher than on <b>${Math.round(IR.pct)}%</b> of the last ${IR.sessions} sessions: <b>${IR.label}</b>. ${IR.label === 'cheap' ? 'Buyers get relatively good value today.' : IR.label === 'expensive' ? 'You pay up today: NIFTY has to move further for a buyer to win.' : ''}`);
  lines.push('Strike: buy at the money or one strike (100 points) in the money; out-of-the-money was never better in our tests. Do not buy a call and a put together: NIFTY moved only about half of what options priced, in every IV level.');
  const I = M.implied || {}; if (I.nifty_pts != null && M.day === today()) lines.push(`World markets point to <b>${I.nifty_pts > 0 ? '+' : ''}${fnum(I.nifty_pts)}</b> NIFTY points since the last close; ${Math.abs(I.nifty_pts) < 20 ? 'a small push either way' : I.nifty_pts > 0 ? 'a tailwind for calls' : 'a headwind for calls'}.`);
  const vx = (S.prices && S.prices.indices || {})['India VIX']; if (vx && vx.last) lines.push(`India VIX <b>${fnum(vx.last, 2)}</b> (${pc(vx.chg_pct || 0)}): ${(vx.chg_pct || 0) > 3 ? 'traders expect bigger moves; take profits quickly' : (vx.chg_pct || 0) < -3 ? 'options are getting cheaper; time decay hurts buyers more' : 'calm: buyers need a real move to win'}.`);
  const ev = (M.events || []).filter((e) => e.status === 'today' || e.status === 'just out')[0]; if (ev) lines.push(`Big day: <b>${ev.title}</b> (${ev.when_text}). ${ev.playbook || ''}`);
  if (N50 && N50.day === today() && N50.summary) { const s5 = N50.summary, sc = N50.sectors.slice().sort((a, b) => Math.abs(b.pts) - Math.abs(a.pts)).slice(0, 2); lines.push(`Inside NIFTY: <b>${s5.up}</b> of 50 stocks up, <b>${s5.down}</b> down (${s5.mood.toLowerCase()}); ${sc.map((x) => `${x.sector} <b>${x.pts >= 0 ? '+' : ''}${fnum(x.pts)}</b> pts`).join(', ')}.${s5.narrow ? ' ' + s5.narrow : ''}`); }
  const FW = (S.sm || {}).flow; if (FW && FW.day) lines.push(`Big money: FIIs ${FW.chg < 0 ? 'added' : 'cut'} <b>${fnum(Math.abs(FW.chg))}</b> net ${FW.chg < 0 ? 'short' : 'long'} NIFTY-futures contracts (${FW.day}); they are <b>${FW.long_pct}%</b> long. Context only: on its own this called the next day right 49.8% of the time.`);
  lines.push('Never buy options that expire today. Exit when NIFTY turns 0.25% back from its best since your entry: our tests beat both waiting for a big target and jumping out on every wiggle.');
  $('gw-list').innerHTML = lines.map((x) => `<li>${x}</li>`).join('');
  $('gw-note').textContent = 'rebuilt ' + new Date().toTimeString().slice(0, 5);
}
const _drawFC = typeof drawFC === 'function' ? drawFC : null;
window.drawFC = drawFC = function () {
  if (!window.LiveCharts || !S.lc) return; let c = (S.lc.charts || []).find((x) => x.id === 'fno'); if (!c) return;
  const V = FV && FV.day === today() ? FV : null, P = (V && V.prediction) || {}, X = (V && V.chart) || {}, W = walls(), ep = (OC && OC.epm) || {}, rg = (ep.ranges || {})[hz()];
  const extra = []; if (W && W.res) extra.push({ px: W.res, label: `Resistance ${fnum(W.res)} (call wall)`, kind: 'stop' }); if (W && W.sup) extra.push({ px: W.sup, label: `Support ${fnum(W.sup)} (put wall)`, kind: 'target' });
  if (rg) { extra.push({ px: rg[1], label: 'Expected high (EPM)', kind: 'ref' }); extra.push({ px: rg[0], label: 'Expected low (EPM)', kind: 'ref' }); }
  const pm = N50 && N50.day === today() && N50.volume && N50.volume.per_min;            // the index has no volume: show the near-month future's
  if (pm) c = Object.assign({}, c, { candles: c.candles.map((k) => { const v = pm[new Date((k[0] + 19800) * 1000).toISOString().slice(11, 16)]; return v ? [k[0], k[1], k[2], k[3], k[4], v] : k; }) });
  const rv = RV(), ch = Object.assign({}, c, { id: 'fnoP', label: 'NIFTY 50' + (rv ? ' · your rule: ' + rv.short : V ? (P.source ? ' · live call: ' : " · desk's call: ") + (P.direction === 'SIDEWAYS' ? 'no clear direction' : String(P.direction || '').toLowerCase()) : ''), levels: [...(c.levels || []), ...(X.levels || []), ...extra],
    trade: Object.assign({}, c.trade || {}, { forecast: [...((c.trade && c.trade.forecast) || []), ...(X.forecast || [])] }) }), data = { updated_at: S.lc.updated_at, charts: [ch] };
  if (!FCH) FCH = window.LiveCharts.mount($('fc-box'), { initial: 'fnoP', data }); else FCH.update(data);
  $('fcc-note').textContent = '1-minute candles · volume: NIFTY future · walls, expected range and the call drawn in · updated ' + String(S.lc.updated_at || '').slice(11, 16) + ' IST';
};
setInterval(() => { if (!$('t-fno').hidden) { gwDraw(); drawFC(); } }, 15000);

/* ---------------- Big money: FII positions in NIFTY futures, December, and what our tests found ---------------- */
let FLW = null, DEC = null;
async function bmLoad() { if (!FLW) [FLW, DEC] = await Promise.all([jfetch(RAWQ + 'flows.json'), jfetch(RAWQ + 'december.json')]); bmDraw(); }
function bmDraw() {
  const box = $('bm'); if (!box || $('t-fno').hidden) return;
  const F = (S.sm || {}).flow || {}, ser = (F.series || []).filter((x) => x.chg != null), out = [];
  $('bm-note').textContent = F.day ? 'NSE participant data for ' + F.day : 'waiting for NSE\'s participant file';
  if (F.day) {
    const lean = { PUTS: ['PUTS ▼', 'down'], CALLS: ['CALLS ▲', 'up'] }[F.lean] || ['NO LEAN', 'side'];
    out.push(`<div class="gw-call"><span class="big ${lean[1]}" style="font-size:20px">${lean[0]}</span><span>${F.text}</span></div>`);
  }
  if (ser.length > 2) {
    const mx = Math.max(1, ...ser.map((x) => Math.abs(x.chg))), w = 100 / ser.length, lp = ser.map((x) => x.long_pct), lmax = Math.max(...lp, 30), lmin = Math.min(...lp, 0);
    out.push(`<h4 class="bm-h">Each day's change in FII net NIFTY futures (green: added longs, red: added shorts) · line: % of their futures that are long</h4><svg class="bm-svg" viewBox="0 0 100 40" preserveAspectRatio="none">` +
      `<line x1="0" x2="100" y1="20" y2="20" stroke="#2a3d60" stroke-width=".2"/>` +
      ser.map((x, i) => { const h = Math.abs(x.chg) / mx * 18; return `<rect x="${i * w + w * 0.15}" y="${x.chg >= 0 ? 20 - h : 20}" width="${w * 0.7}" height="${Math.max(0.3, h)}" fill="${x.chg >= 0 ? '#2de3a5' : '#ff5f75'}" opacity="${Math.abs(x.chg) >= 9000 ? 1 : 0.45}"><title>${x.day}: ${x.chg >= 0 ? '+' : ''}${fnum(x.chg)} contracts; ${x.long_pct}% long</title></rect>`; }).join('') +
      `<polyline fill="none" stroke="#ffcf5a" stroke-width=".5" points="${ser.map((x, i) => `${i * w + w / 2},${(38 - (x.long_pct - lmin) / Math.max(1, lmax - lmin) * 36).toFixed(2)}`).join(' ')}"/></svg>` +
      `<div class="bm-ax"><span>${ser[0].day.slice(5)}</span><span>bright bars: changes of 9,000+ contracts (a "big" day)</span><span>${ser[ser.length - 1].day.slice(5)}</span></div>`);
  }
  const R = (FLW && FLW.results) || {}, P = (FLW && FLW.fii_predicts_next_session) || {}, a0 = P.abs_change_ge_0 || {}, a3 = P.abs_change_ge_30000 || {};
  const pf = (k) => (R[k] && R[k].profit_factor != null ? R[k].profit_factor : '—'), nt = (k) => (R[k] ? sg(R[k].net_rs) : '—');
  if (FLW) {
    out.push(`<h4 class="bm-h">Tested on real NIFTY option prices, ${FLW.period} (1 lot, after costs)</h4><ul class="bm-l">` +
      `<li>The next session moved the way FIIs had leaned (up after they added longs, down after they added shorts) on <b>${a0.same_direction_pct}%</b> of ${a0.days} days. <b>On its own, the FII futures change is a coin toss for the next day.</b>${a3.days ? ` Only the rare huge days (30,000+ contracts, ${a3.days} days) leaned ${a3.same_direction_pct}% the FIIs' way: too few to trade on.` : ''}</li>` +
      `<li>Buying the option the FIIs' way at 09:45 once the first 30 minutes agreed: profit factor <b>${pf('fii|atm|09:45c|trail')}</b> (${nt('fii|atm|09:45c|trail')}). Buying in the direction of the market's own first 30 minutes: <b>${pf('morning|atm|09:45c|trail')}</b> (${nt('morning|atm|09:45c|trail')}).</li>` +
      `<li>A coin-flip direction with the same exits: profit factor <b>${pf('coin|atm|09:45c|trail')}</b>. That is the cost of buying options without an edge.</li></ul>`);
  }
  if (DEC && DEC.decembers) {
    const d = DEC.decembers, mx = Math.max(...d.map((x) => Math.abs(x.return_pct)));
    out.push(`<h4 class="bm-h">December, measured: NIFTY rose in ${DEC.december_up} of ${DEC.december_count} Decembers since 2015, ${DEC.december_avg_pct > 0 ? '+' : ''}${DEC.december_avg_pct}% on average (all months: +${DEC.all_months_avg_pct}%)</h4><div class="bm-dec">` +
      d.map((x) => `<div title="${x.year}: ${x.return_pct}%${x.fii_futures_net_change != null ? ' · FII futures ' + fnum(x.fii_futures_net_change) : ''}"><i style="height:${Math.abs(x.return_pct) / mx * 44 + 2}px;background:${x.return_pct >= 0 ? '#2de3a5' : '#ff5f75'}"></i><b class="${x.return_pct >= 0 ? 'up' : 'down'}">${x.return_pct > 0 ? '+' : ''}${x.return_pct}%</b><span>${x.year}</span>${x.fii_futures_net_change != null ? `<em class="${x.fii_futures_net_change >= 0 ? 'up' : 'down'}">FII ${x.fii_futures_net_change >= 0 ? '+' : '−'}${fnum(Math.abs(x.fii_futures_net_change / 1000))}k</em>` : ''}</div>`).join('') +
      `</div><div class="bm-ax"><span>In every December since 2022, NIFTY went the way FIIs built their futures over the month (4 of 4: a small sample). A slow-inflow December is not automatically a falling one.</span></div>`);
  }
  box.innerHTML = out.join('') || '<div class="empty">Waiting for data</div>';
}
setInterval(() => { if (!$('t-fno').hidden) bmDraw(); }, 30000);
function alDraw() {
  const box = $('al-row'); if (!box) return; const A = (S.status || {}).alerts;
  if (!A) { box.textContent = ''; return; }
  if (A.on) { box.innerHTML = `🔔 Phone alerts on · ${A.sent_today} sent today${A.failed_today ? ` · <span class="down">${A.failed_today} failed</span>` : ''}${A.held_today ? ` · ${A.held_today} BUY held back by your STOP` : ''}${A.lost ? ` · <span class="down">${A.lost} lost</span>` : ''}${A.last ? ' · last: ' + A.last : ''} · <a href="#fno" id="pa-go">set price and day high / low alerts →</a>`;
    const g = $('pa-go'); if (g) g.onclick = (e) => { e.preventDefault(); setTab('fno'); setTimeout(() => { const c = $('pa-card'); if (c) c.scrollIntoView({ block: 'start' }); }, 200); }; return; }
  box.innerHTML = '🔕 <b>Phone alerts are off.</b> Every option buy and sell, your price alerts and the COO\'s messages (with Approve / Reject buttons) are sent to your phone once you add a GitHub secret <code>NTFY_TOPIC</code> (any long random name, e.g. balaji-desk-7q2x9) at <a href="https://github.com/balakodavati123-ops/Website-Rules/settings/secrets/actions/new" target="_blank" rel="noopener">repository secrets</a>, install the free <a href="https://ntfy.sh" target="_blank" rel="noopener">ntfy</a> app and subscribe to the same name.';
}
setInterval(alDraw, 10000);

/* ---------------- Caution banner: a market shock building against Indian shares, on every tab ---------------- */
function czDraw() {
  let bar = $('cz-bar');
  if (!bar) { const nav = $('nav'); if (!nav) return; bar = E('div', 'cz'); bar.id = 'cz-bar'; nav.parentNode.insertBefore(bar, nav.nextSibling); }
  const M = S.macro || {}, c = M.day === today() ? M.caution : null;
  if (!c || !c.level) { bar.hidden = true; return; }
  bar.hidden = false; bar.className = 'cz ' + (c.level === 'HIGH' ? 'hi' : 'wa');
  const call = (M.call || {}).direction;
  bar.innerHTML = `<b>${c.level === 'HIGH' ? '⚠ CAUTION' : '⚠ WATCH'}</b><span>${(c.moves || []).map((m) => m.text).join(' · ') || ''}${c.n_headlines ? ` · ${c.n_headlines} shock headline${c.n_headlines > 1 ? 's' : ''}` : ''}</span>` +
    (c.headlines && c.headlines[0] ? `<span class="cz-h">“${c.headlines[0]}”</span>` : '') +
    `<span class="cz-d">Desk: no call buys against it${call === 'DOWN' ? ' · live call DOWN: puts favoured' : call === 'UP' ? ' · live call still UP' : ''}</span>`;
}
setInterval(czDraw, 5000); setTimeout(czDraw, 1500);

/* ---------------- The fast call and the quantum calls: the trade to take now, on every tab ---------------- */
let FCD = null, QCD = null, QPD = null, FCat = 0;
function callBar(id, F, tag, after, pre) {
  const nav = $('nav'); if (!nav) return;
  let bar = $(id); if (!bar) { bar = E('div', 'fc'); bar.id = id; }
  if (after.nextSibling !== bar) after.parentNode.insertBefore(bar, after.nextSibling);
  F = F && F.day === today() && !F.locked ? F : null; const W = F && F.switch, wc = W && W.call && W.call.status === 'OPEN' && !W.call.paper ? W.call : null, a = wc || (F && F.active);
  const hmN = new Date(Date.now() + 330 * 60000).toISOString().slice(11, 16);
  if (W && !W.buy && hmN <= W.until && !(a && !a.paper)) {                                    /* your rule turned round and no BUY goes with it: what to sell */
    const o = W.side < 0 ? 'CALLS' : 'PUTS';
    bar.hidden = false; bar.className = 'fc ' + (W.side < 0 ? 'dn' : 'up');
    bar.innerHTML = `<b>${tag} · ⇄ SELL YOUR ${o}</b><span>your rule turned to ${W.side < 0 ? 'puts' : 'calls'} at ${W.at}</span><span class="fc-n">No new BUY: ${W.why_paper}</span>`;
    return bar;
  }                 /* locked: a call that lost in its test is followed on paper, off this bar */
  if (a && a.paper) {
    const dn = a.side === 'PUT';
    bar.hidden = false; bar.className = 'fc pre';
    bar.innerHTML = `<b>${tag} · ${a.again ? `PAPER, trade ${a.again} today` : 'NIFTY likely'} ${dn ? '▼ DOWN' : '▲ UP'} to ${a.until}</b><span>${a.again ? '' : 'No BUY: '}${a.why_paper}</span><span class="fc-n">${a.name} on paper${a.now != null ? ` ₹${a.entry.toFixed(2)} → ₹${a.now.toFixed(2)}` : ''}</span><span class="fc-r" title="${F.record_line || ''}">ⓘ</span>`;
    return bar;
  }
  const last = F && !a ? (F.calls || []).filter((c) => c.status === 'CLOSED' && !c.paper).slice(-1)[0] : null;
  const t = new Date(Date.now() + 330 * 60000), nowM = t.getUTCHours() * 60 + t.getUTCMinutes(), mm = (hm) => +hm.slice(0, 2) * 60 + +hm.slice(3, 5);
  const rs = (v) => `<i class="${v >= 0 ? 'up' : 'down'}">${v >= 0 ? '+' : '−'}₹${Math.abs(v).toLocaleString('en-IN', { maximumFractionDigits: 0 })}</i>`;
  if (a) {
    const dn = a.side === 'DOWN' || a.side === 'PUT', pnl = a.now != null ? (a.now - a.entry) * a.lot : null;
    bar.hidden = false; bar.className = 'fc ' + (dn ? 'dn' : 'up');
    bar.innerHTML = `<b>${tag} · ${wc ? `⇄ SELL ${dn ? 'CALLS' : 'PUTS'}, ` : dn ? '▼ ' : '▲ '}BUY ${dn ? 'PUT' : 'CALL'}</b><span class="fc-t">${a.name} @ ₹${a.entry.toFixed(2)}</span>` +
      `<span>${a.target ? `Target <b>₹${a.target.toFixed(2)}</b> · ` : ''}${a.stop ? `Stop <b>₹${a.stop.toFixed(2)}</b> · ` : 'No stop · '}Exit by <b>${a.until}</b></span>` +
      `<span class="fc-n">${a.at}${a.now != null ? ` · now ₹${a.now.toFixed(2)} ${rs(pnl)}` : ''}</span><span class="fc-r" title="${F.record_line || ''}">ⓘ</span>`;
    return bar;
  }
  if (last && last.exit_at && nowM - mm(last.exit_at) <= 15) {
    bar.hidden = false; bar.className = 'fc out';
    bar.innerHTML = `<b>${tag} · SELL ${last.name} @ ₹${last.exit.toFixed(2)} · ${last.why_out}</b><span>bought ₹${last.entry.toFixed(2)} at ${last.at} · ${rs(last.rs)} a lot</span>` +
      `<span class="fc-r" title="${F.record_line || ''}">ⓘ</span>`;
    return bar;
  }
  const P = pre && pre.day === today() && pre.plan && pre.plan.ok ? pre.plan : null;
  if (P && nowM < mm(pre.confirm_at || '09:20') + (pre.confirm ? 15 : 0)) {   /* the quantum pre-open plan: before 09:20, then confirmed or called off */
    const p = (P.plans || []).find((x) => x.name === (P.verdict === 'BUY' ? P.best : P.top)) || {}, T = p.ticket || {}, src = `${pre.source || ''} · ${pre.at || ''}`;
    const g = `NIFTY open ≈ ${Math.round(P.open_est).toLocaleString('en-IN')} (${P.gap_pts >= 0 ? '+' : '−'}${Math.abs(Math.round(P.gap_pts))})`;
    if (pre.confirm && pre.confirm !== 'confirmed') {
      bar.hidden = false; bar.className = 'fc out';
      bar.innerHTML = `<b>${tag} PRE-OPEN · OFF</b><span>${P.verdict === 'BUY' ? p.name + ': ' : ''}${pre.confirm}</span><span class="fc-n">${g}</span>`;
      return bar;
    }
    if (P.verdict === 'BUY' && !pre.confirm) {
      const dn = p.side < 0;
      bar.hidden = false; bar.className = 'fc pre';
      bar.innerHTML = `<b>${tag} PRE-OPEN · ${dn ? '▼ BUY PUT' : '▲ BUY CALL'}</b><span class="fc-t">${p.name} at ${(T.entry || {}).at || '09:20'}</span>` +
        `<span>if NIFTY <b>${P.band_920[0].toLocaleString('en-IN')}–${P.band_920[1].toLocaleString('en-IN')}</b> · ≈ ₹${((T.entry || {}).pay || 0).toFixed(2)}` +
        `${T.target && T.target.px ? ` · Target <b>₹${T.target.px.toFixed(2)}</b>` : ''}${T.stop && T.stop.px ? ` · Stop <b>₹${T.stop.px.toFixed(2)}</b>` : ''} · Exit by <b>${T.exit_by || P.exit_by}</b></span>` +
        `<span class="fc-n">${g} · ${src}</span><span class="fc-r" title="${pre.record || ''}">ⓘ</span>`;
      return bar;
    }
    if (P.verdict !== 'BUY') {
      bar.hidden = false; bar.className = 'fc pre';
      const n = (v) => Math.round(v).toLocaleString('en-IN');
      bar.innerHTML = `<b>${tag} PRE-OPEN · ◆ NO TRADE before 09:20</b><span>${g} · 09:20 likely <b>${n(P.band_920[0])}–${n(P.band_920[1])}</b> · close 8 in 10 <b>${n(P.close[0])}–${n(P.close[2])}</b></span>` +
        `<span class="fc-n">${src}</span><span class="fc-r" title="${P.locked ? `Model likes ${P.locked}, but ${P.lock_why}. ` : ''}${pre.record || ''}">ⓘ</span>`;
      return bar;
    }
  }
  bar.hidden = true; return bar;
}
/* Your daily loss STOP (backend/loss_guard.py): today's INDmoney P&L against your limit; after the STOP no BUY alert reaches your phone */
let LGD = null;
function lgBar(after) {
  let bar = $('lg-bar'); if (!bar) { bar = E('div', 'fc lg'); bar.id = 'lg-bar'; }
  if (after.nextSibling !== bar) after.parentNode.insertBefore(bar, after.nextSibling);
  let G = LGD && LGD.day === today() && LGD.pnl != null ? LGD : null;
  if (!G) { bar.hidden = true; return bar; }
  if (G.fast && G.fast.at > (G.at || '')) G = Object.assign({}, G, { pnl: G.fast.pnl, at: G.fast.at, left: (G.limit || 5000) + G.fast.pnl });   // live option prices between INDmoney reads
  const lim = G.limit || 5000, loss = Math.max(0, -G.pnl), f = (v) => '₹' + Math.abs(Math.round(v)).toLocaleString('en-IN');
  const pnl = `<i class="${G.pnl >= 0 ? 'up' : 'down'}">${G.pnl >= 0 ? '+' : '−'}${f(G.pnl)}</i>`;
  const how = `Booked ${G.realized >= 0 ? '+' : '−'}${f(G.realized)}, open positions ${G.moved >= 0 ? '+' : '−'}${f(G.moved)} since yesterday's close, charges about ${f(G.charges || 0)}. Read ${String(G.at || '').slice(11, 16)}.`;
  bar.hidden = false;
  if (G.stopped) {
    bar.className = 'fc lg stop';
    bar.innerHTML = `<b>STOP · ${G.stopped}</b><span>Today ${pnl} · your ${f(lim)} limit is hit: sell what you hold, no new trades today</span>` +
      `<span class="fc-n">${(G.held || []).length} BUY alert${(G.held || []).length === 1 ? '' : 's'} held back</span><span class="fc-r" title="${how}">ⓘ</span>`;
    return bar;
  }
  bar.className = 'fc lg' + (G.warned ? ' warn' : '');
  const best = G.peak >= 500 ? ` · best <i class="up">+${f(G.peak)}</i> ${G.peak_at || ''}` + (G.locked ? ` · LOCK IT sent ${G.locked}` : '') : '';
  const cost = G.near_cost ? ` · BACK NEAR COST sent ${G.near_cost}` : '';
  const rec = 'BACK NEAR COST: an alert when your positions were ₹5,000+ under what you paid and get back within ₹1,000. LOCK IT: an alert when today reached +₹2,000 or more and gave back half. Both watch your own P&L, not the market.';
  bar.innerHTML = `<b>DAILY LIMIT</b><span>Today ${pnl}${best}${cost} · ${f(Math.max(0, G.left))} left of ${f(lim)}</span>` +
    `<span class="lg-m"><i style="width:${Math.min(100, loss / lim * 100).toFixed(0)}%"></i></span><span class="fc-r" title="${how} STOP alert at −${f(lim)}, warning at −${f(lim * 0.7)}. ${rec}">ⓘ</span>`;
  return bar;
}
/* The way out (backend/way_out.py): options held at a loss, the NIFTY levels for each exit step and the final call before expiry */
let WOD = null;
function woBar(after) {
  let bar = $('wo-bar'); if (!bar) { bar = E('div', 'fc lg'); bar.id = 'wo-bar'; }
  if (after.nextSibling !== bar) after.parentNode.insertBefore(bar, after.nextSibling);
  const W = WOD && WOD.on && WOD.pnl != null ? WOD : null;
  if (!W) { bar.hidden = true; return bar; }
  const rs = (v) => `<i class="${v >= 0 ? 'up' : 'down'}">${v >= 0 ? '+' : '−'}₹${Math.abs(Math.round(v)).toLocaleString('en-IN')}</i>`;
  const n = (v) => v ? Math.round(v).toLocaleString('en-IN') : '—', st = (s) => s === 0 ? 'no loss' : `−₹${s / 1000}k`;
  const L = (W.levels || {}).rows || [], S = (W.levels || {}).steps || [], O = W.odds || {}, i0 = S.indexOf(0);
  const fin = L[L.length - 1], names = (W.legs || []).map((l) => l.name).join(' + ');
  const tbl = L.map((r) => `${r.at}: ` + S.map((s, i) => `${st(s)} ≤ ${n(r.nifty[i])}`).join(' · ')).join('\n');
  const ch = O.touch ? `\n\nChance by ${O.until} (option prices' own volatility, ${O.iv}%, no direction): ` + S.map((s, i) => `${st(s)} ${Math.round(O.touch[i])}%`).join(' · ') : '';
  const how = `NIFTY at or under these levels for each exit (volatility unchanged):\n${tbl}${ch}\n\nAlerts: SELL NOW as the loss shrinks to each step, SELL NOW when a bounce of ₹4,000+ gives back 40%, today's levels at the first read, a close plan at 15:20, FINAL CALL ${W.final_day} 14:30 and LAST CALL 15:10. Alerts only.`;
  bar.hidden = false; bar.className = 'fc lg warn';
  bar.innerHTML = `<b>WAY OUT</b><span>${names} · now ${rs(W.pnl)} after charges · worst ${rs(W.worst)} ${W.worst_at || ''}</span>` +
    (L.length && i0 >= 0 ? `<span>no loss at NIFTY <b>${n(L[0].nifty[i0])}</b> now${fin && fin !== L[0] ? `, <b>${n(fin.nifty[i0])}</b> ${fin.at}` : ''}${O.touch ? ` · chance ${Math.round(O.touch[i0])}%` : ''}</span>` : '') +
    `<span class="fc-n">final call ${W.final_day ? new Date(W.final_day + 'T00:00:00Z').toUTCString().slice(0, 11) : ''} 14:30</span><span class="fc-r" title="${how}">ⓘ</span>`;
  return bar;
}
/* Overnight watch (backend/overnight.py): NIFTY's likely open and what the options you carry are worth then, 15:30 to 09:15 */
let OVD = null;
function ovBar(after) {
  let bar = $('ov-bar'); if (!bar) { bar = E('div', 'fc lg'); bar.id = 'ov-bar'; }
  if (after.nextSibling !== bar) after.parentNode.insertBefore(bar, after.nextSibling);
  const t = new Date(Date.now() + 330 * 60000), hm = t.toISOString().slice(11, 16), td = t.toISOString().slice(0, 10);
  const night = hm >= '15:30' || hm < '09:20', O = OVD && OVD.view && OVD.est && OVD.open_day >= td && night ? OVD : null;
  if (!O) { bar.hidden = true; return bar; }
  const f = (v) => `<i class="${v >= 0 ? 'up' : 'down'}">${v >= 0 ? '+' : '−'}₹${Math.abs(Math.round(v)).toLocaleString('en-IN')}</i>`, p = (v) => (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(2) + '%';
  const E_ = O.est, V = O.view, T = E_.test || {}, A = O.auction, day = new Date(O.open_day + 'T00:00:00Z').toUTCString().slice(0, 11);
  const sg = Object.entries(V.if_gap || {}).map(([g, v]) => `NIFTY ${g}%: ${v >= 0 ? '+' : '−'}₹${Math.abs(Math.round(v)).toLocaleString('en-IN')}`).join(' · ');
  const legs = (V.legs || []).map((l) => `${l.name} ×${l.qty}: ₹${l.close} → ${l.value_at_open != null ? '₹' + l.value_at_open : '?'} (${l.at_open_rs != null ? (l.at_open_rs >= 0 ? '+' : '−') + '₹' + Math.abs(Math.round(l.at_open_rs)) : '?'})`).join('\n');
  const how = `Gap model ${E_.check}: tested on ${T.days} days (${String(T.from || '').slice(0, 7)} to ${String(T.to || '').slice(0, 7)}), side right ${Math.round(T.direction_hit || 0)} in 100, off by ${(T.mae_pct || 0).toFixed(2)}% on average.` +
    `\n${sg}${V.stop_gap != null ? `\nA gap of ${p(V.stop_gap)} uses your whole day limit at the open.` : ''}\n\nAt the open (closing price → likely):\n${legs}`;
  bar.hidden = false; bar.className = 'fc lg' + (V.likely_rs <= -2500 ? ' warn' : '');
  if (A) {
    bar.innerHTML = `<b>OPEN · AUCTION</b><span>NIFTY ${p(A.pct)} · your options ${f(A.book_rs)} at the open</span><span class="fc-r" title="${how}">ⓘ</span>`;
    return bar;
  }
  bar.innerHTML = `<b>OVERNIGHT · ${day}</b><span>NIFTY ${E_.edge ? `${p(E_.pct)} likely` : 'too early to call'} (8 in 10 ${p(E_.p10)} to ${p(E_.p90)})` +
    `${O.gift ? ` · GIFT ${p(O.gift.pct)}` : ''}</span><span>your options ${f(V.likely_rs)} at the open (${f(V.low_rs)} to ${f(V.high_rs)}) · up ${V.chance_up}%</span><span class="fc-r" title="${how}">ⓘ</span>`;
  return bar;
}
async function fcDraw() {
  if (Date.now() - FCat >= 10000) { FCat = Date.now(); try { const [f, q, qp, lg, ov, wo] = await Promise.all([get('fast_call'), get('quantum_calls'), get('quantum_preopen'), get('loss_guard'), get('overnight'), get('way_out')]); if (f) FCD = f; if (q) QCD = q; if (qp) QPD = qp; if (lg) LGD = lg; if (ov) OVD = ov; if (wo) WOD = wo; } catch (e) { } }
  const nav = $('nav'); if (!nav) return;
  const g = ovBar(woBar(lgBar(nav))), b1 = callBar('qc-bar', QCD, 'QUANTUM', g, QPD), b2 = callBar('fc-bar', FCD, 'FAST', b1 || g);       // first under the tabs, above the WATCH banner
  const stop = LGD && LGD.day === today() && LGD.stopped;
  for (const b of [b1, b2]) if (b && !b.hidden && stop && /\b(up|dn|pre)\b/.test(b.className) && !b.querySelector('.lg-x')) b.insertAdjacentHTML('beforeend', '<span class="fc-n lg-x">STOP is on: paper only, not for you today</span>');
}
setInterval(fcDraw, 3000); setTimeout(fcDraw, 1200);

/* ---------------- NIFTY 50: heatmap of the stocks inside the index ---------------- */
let N50 = null, N50sel = null, OB50 = null, SWD = null; const N50prev = {};
async function n50Load() {
  const [d, ob, sw] = await Promise.all([get('nifty50'), get('order_books').catch(() => null), get('swarm').catch(() => null)]);
  OB50 = ob && ob.day === today() && ob.all50 && ob.all50.stocks ? ob.all50 : null;
  SWD = sw && sw.day === today() && sw.agents ? sw : null;
  if (d && d.stocks) { N50 = d; n50Draw(); }
}
function hcol(c) { const a = Math.min(1, Math.abs(c) / 3), g = [16, 185, 129], r = [244, 63, 94], b = [27, 36, 56], t = c >= 0 ? g : r, m = (i) => Math.round(b[i] + (t[i] - b[i]) * (0.25 + 0.75 * a)); return Math.abs(c) < 0.05 ? '#2a3550' : `rgb(${m(0)},${m(1)},${m(2)})`; }
function squarify(items, x, y, w, h) {
  /* items: [{v, ...}] sorted by v desc; returns [{...item, x, y, w, h}] */
  const out = [], tot = items.reduce((a, b) => a + b.v, 0); if (!tot) return out;
  let rest = items.slice(), X = x, Y = y, W = w, H = h, T = tot;
  while (rest.length) {
    const horiz = W >= H, side = horiz ? H : W; let row = [], best = Infinity;
    for (let i = 0; i < rest.length; i++) {
      const r = rest.slice(0, i + 1), s = r.reduce((a, b) => a + b.v, 0), len = s / T * (horiz ? W : H);
      const worst = Math.max(...r.map((it) => { const o = it.v / s * side; return Math.max(len / o, o / len); }));
      if (worst > best) break; best = worst; row = r;
    }
    const s = row.reduce((a, b) => a + b.v, 0), len = s / T * (horiz ? W : H); let off = 0;
    row.forEach((it) => { const o = it.v / s * side; out.push(horiz ? { ...it, x: X, y: Y + off, w: len, h: o } : { ...it, x: X + off, y: Y, w: o, h: len }); off += o; });
    if (horiz) { X += len; W -= len; } else { Y += len; H -= len; } T -= s; rest = rest.slice(row.length);
  }
  return out;
}
/* The swarm (backend/swarm.py): one agent per order book, a weighted vote on NIFTY, every vote scored 15 minutes later */
function swHtml() {
  const D = window.swarmLive ? swarmLive(SWD) : SWD; if (!D) return '';
  const C = D.card || {}, A = C.swarm || {}, sideC = D.side === 'UP' ? 'up' : D.side === 'DOWN' ? 'down' : '';
  const col = (v) => v == null ? '#2a3140' : v >= 0 ? `rgba(45,227,165,${(0.18 + Math.min(1, v) * 0.82).toFixed(2)})` : `rgba(255,95,117,${(0.18 + Math.min(1, -v) * 0.82).toFixed(2)})`;
  const GN = { stocks: '50 stocks', future: 'Future', calls: 'Calls', puts: 'Puts' };
  const grp = Object.entries(D.groups || {}).map(([g, x]) => `<div class="sw-g"><small>${GN[g] || g} · ${Math.round((D.weights || {})[g] * 100)}%</small>` +
    `<div class="bar"><i style="${x.vote >= 0 ? 'left:50%' : `left:${50 - Math.abs(x.vote) * 50}%`};width:${Math.abs(x.vote) * 50}%;background:${x.vote >= 0 ? '#2de3a5' : '#ff5f75'}"></i></div>` +
    `<b class="${x.vote >= 0 ? 'up' : 'down'}">${x.vote >= 0 ? '+' : ''}${x.vote.toFixed(2)}</b><span>${x.up}▲ ${x.down}▼ of ${x.n}</span></div>`).join('');
  const cells = (D.agents || []).map((a) => `<i style="background:${col(a.v)}" title="${a.id} (${a.g}): vote ${a.v >= 0 ? '+' : ''}${a.v}${a.b != null ? ` · order book ${a.b >= 0 ? '+' : ''}${a.b}` : ''}"></i>`).join('');
  const days = Object.keys(C.days || {}).length;
  const rec = A.calls ? `Scored since ${C.since}: ${A.calls} calls, ${A.hit_pct}% right, ${A.pts >= 0 ? '+' : ''}${fnum(A.pts)} NIFTY pts in the calls' direction over ${days} day${days === 1 ? '' : 's'}.` +
    (C.best && C.best.length ? ` Best agents so far: ${C.best.map((x) => `${x.id} ${x.hit_pct}%`).join(', ')}.` : '') : `Scoring started ${C.since || 'today'}: the first calls are checked 15 minutes after they are made.`;
  return `<div class="sw"><div class="sw-h"><small>Swarm · ${D.n_agents} agents · every order book${D.live ? ' · votes from live ticks' : ''}</small><b class="${sideC}">${D.side || '–'} ${D.consensus != null ? (D.consensus >= 0 ? '+' : '') + D.consensus.toFixed(2) : ''}</b>` +
    `<span title="Each agent votes from its own order book and its price over the last 5 minutes. Groups: ${D.weights_note}.">ⓘ</span></div>` +
    `<div class="sw-gs">${grp}</div><div class="sw-cells">${cells}</div><p class="sw-r">${rec} Not proven yet: no phone alerts from the swarm until its record says so.</p></div>`;
}
let OBNOW = null;
function obTip(sym) {
  const O = OBNOW || OB50, r = O && O.stocks.find((y) => y.sym === sym);
  return r && r.book != null ? ` · order book ${r.book >= 0 ? 'buyers' : 'sellers'} ahead ${Math.abs(r.book * 100).toFixed(0)}%` : '';
}
function n50Draw() {
  if (!N50 || !$('n50-map') || $('t-n50').hidden) return;
  const D = window.n50Live ? n50Live(N50) : N50, S_ = D.summary, mapEl = $('n50-map'), OBL = window.ob50Live ? ob50Live(OB50, D) : OB50, W = mapEl.clientWidth || 900, H = Math.max(420, Math.min(W < 600 ? 760 : 620, Math.round(W * (W < 600 ? 2.0 : 0.52))));
  const nf = (S.macro || {}).nifty || {};
  OBNOW = OBL; N50D = D;
  $('n50-note').innerHTML = (window.liveBadge ? liveBadge(N50.at) : `updated ${D.at} IST`) + (D.live ? ` <span class="mut">${D.live} of 50 stocks ticking</span>` : '');
  const bias = S_.up >= 30 ? 'up' : S_.down >= 30 ? 'down' : 'side', arrow = { up: '▲', down: '▼', side: '◆' }[bias];
  $('n50-sum').innerHTML = `<div class="n50-mood ${bias}"><b>${arrow} ${S_.mood}</b><span>${S_.up} up · ${S_.down} down · ${S_.flat} flat</span></div>` +
    `<div class="n50-br"><i class="u" style="width:${S_.up / S_.seen * 100}%"></i><i class="f" style="width:${S_.flat / S_.seen * 100}%"></i><i class="d" style="width:${S_.down / S_.seen * 100}%"></i></div>` +
    `<div class="n50-k"><div><small>Weighted move</small><b class="${S_.weighted_chg >= 0 ? 'up' : 'down'}">${pc(S_.weighted_chg)}</b></div><div><small>Stocks add up to</small><b class="${S_.pts >= 0 ? 'up' : 'down'}">${S_.pts >= 0 ? '+' : ''}${fnum(S_.pts)} pts</b>${nf.chg_pts != null ? `<span>NIFTY ${nf.chg_pts >= 0 ? '+' : ''}${fnum(nf.chg_pts)}</span>` : ''}</div>` +
    `<div><small>Lifting NIFTY</small><b class="up">${S_.leaders.slice(0, 3).join(', ')}</b></div><div><small>Dragging NIFTY</small><b class="down">${S_.laggards.slice(0, 3).join(', ')}</b></div></div>` +
    (S_.narrow ? `<div class="n50-warn">⚠ ${S_.narrow}</div>` : '') +
    (OBL && OBL.n ? `<div class="n50-ob" title=""Every stock's whole order book: (buy qty − sell qty) / (buy + sell), weighted by index weight. Recorded every minute from 18 Dec 2026; no history to test it on yet, so it is context, not a signal. Tested on 2023-26 minute prices: the 50 stocks did not tell NIFTY's turns at its day lows and highs.">` +
      `<small>Order books, all ${OBL.n}${OBL.live ? ' · live' : ''}</small><b class="${OBL.book >= 0 ? 'up' : 'down'}">${OBL.book >= 0 ? 'buyers' : 'sellers'} ahead ${Math.abs(OBL.book * 100).toFixed(0)}%</b>` +
      `<span>buyers ahead in ${(OBL.buy_w * 100).toFixed(0)}% of the weight · best 5 ${OBL.top5 >= 0 ? '+' : ''}${(OBL.top5 * 100).toFixed(0)}% · above VWAP ${(OBL.vwap_w * 100).toFixed(0)}%</span></div>` : '') + swHtml();
  /* treemap: sectors by weight, stocks by weight inside each */
  const secs = D.sectors.map((x) => ({ v: x.w, sec: x })), rects = squarify(secs, 0, 0, W, H), small = W < 600;
  let html = '';
  rects.forEach((r) => {
    const st = D.stocks.filter((x) => x.sector === r.sec.sector).map((x) => ({ v: x.w, st: x })).sort((a, b) => b.v - a.v);
    squarify(st, r.x + 1, r.y + 15, r.w - 2, r.h - 16).forEach((b) => {
      const x = b.st, prev = N50prev[x.sym], fl = prev != null && Math.abs(prev - x.chg) >= 0.03 ? (x.chg > prev ? ' fu' : ' fd') : '', fs = Math.max(8, Math.min(12, (b.w - 8) / (x.sym.length * 0.64))), big = b.w > 70 && b.h > 48, mid = b.w > 34 && b.h > 30 && fs >= 8.5;
      html += `<div class="hb2${fl}${N50sel === x.sym ? ' sel' : ''}" data-s="${x.sym}" style="left:${b.x}px;top:${b.y}px;width:${Math.max(0, b.w - 2)}px;height:${Math.max(0, b.h - 2)}px;background:${hcol(x.chg)}" title="${x.name}: ${pc(x.chg)} · ${x.pts >= 0 ? '+' : ''}${x.pts} NIFTY pts · weight ${x.w}%${x.exact ? '' : ' (approx)'}${obTip(x.sym)}">` +
        (mid ? `<b style="font-size:${fs.toFixed(1)}px">${x.sym}</b>` : '') + (mid ? `<span style="font-size:${Math.min(11.5, fs).toFixed(1)}px">${x.chg >= 0 ? '▲' : '▼'}${Math.abs(x.chg).toFixed(2)}%</span>` : '') + (big ? `<em>${x.pts >= 0 ? '+' : ''}${x.pts} pts</em>` : '') + (x.news.length && mid ? '<i class="nw">●</i>' : '') + `</div>`;
      N50prev[x.sym] = x.chg;
    });
    html += `<div class="hsec" style="left:${r.x}px;top:${r.y}px;width:${r.w}px;height:${r.h}px"><span class="${r.sec.chg >= 0 ? 'up' : 'down'}" style="max-width:${Math.max(0, r.w - 8)}px">${r.w < 150 ? r.sec.sector.split(/[ ,&]/)[0] : r.sec.sector} ${r.sec.chg >= 0 ? '+' : ''}${r.sec.chg}%</span></div>`;
  });
  mapEl.style.height = H + 'px'; mapEl.innerHTML = html;
  mapEl.querySelectorAll('.hb2').forEach((el) => (el.onclick = () => { N50sel = el.dataset.s; n50Det(); mapEl.querySelectorAll('.hb2').forEach((e) => e.classList.toggle('sel', e === el)); }));
  n50Det();
  const mx = Math.max(1, ...D.sectors.map((x) => Math.abs(x.pts)));
  $('n50-sec').innerHTML = D.sectors.slice().sort((a, b) => a.pts - b.pts).map((x) => `<div class="sr"><span>${x.sector}<small> · ${x.w}% · ${x.up}/${x.n} up</small></span><div class="bar"><i style="${x.pts >= 0 ? 'left:50%' : `left:${50 - Math.abs(x.pts) / mx * 50}%`};width:${Math.abs(x.pts) / mx * 50}%;background:${x.pts >= 0 ? '#2de3a5' : '#ff5f75'}"></i></div><b class="${x.pts >= 0 ? 'up' : 'down'}">${x.pts >= 0 ? '+' : ''}${fnum(x.pts)}</b></div>`).join('');
  const DN = { crude: '🛢 Crude', rupee: '₹ Rupee', us_yields: '🇺🇸 US yields', rates: '🏦 Rate fears' };
  $('n50-drv').innerHTML = D.drivers.length ? D.drivers.map((d) => `<div class="drv"><div class="drv-h"><b>${DN[d.driver] || d.driver}${d.move != null ? ` ${d.driver === 'rupee' ? (d.move > 0 ? 'weaker' : 'stronger') + ' ' + Math.abs(d.move).toFixed(2) + '%' : (d.move > 0 ? '+' : '') + d.move.toFixed(1) + '%'}` : ''}</b>${d.hurt_avg_chg != null ? `<span class="${d.hurt_avg_chg >= 0 ? 'up' : 'down'}">the stocks it hurts: ${pc(d.hurt_avg_chg)} on average, ${d.hurt_pts >= 0 ? '+' : ''}${fnum(d.hurt_pts)} NIFTY pts</span>` : ''}</div><p>${d.why}.</p><div class="drv-s">${d.hurt.map((x) => `<span class="down">${x}</span>`).join('')}${d.helped.map((x) => `<span class="up">${x}</span>`).join('')}</div></div>`).join('')
    : '<div class="empty">No big driver right now (crude, the rupee and US yields are calm)</div>';
  const V = D.volume || {};
  $('n50-vnote').textContent = V.rv15 ? `${V.level} · ${V.rv15}x the usual` : 'appears in market hours';
  if (V.series && V.series.length > 3) {
    const se = V.series, vm = Math.max(...se.map((x) => x[2])), pl = Math.min(...se.map((x) => x[1])), ph = Math.max(...se.map((x) => x[1])), n = se.length, w = 100 / n;
    $('n50-vol').innerHTML = `<svg class="n50-vs" viewBox="0 0 100 50" preserveAspectRatio="none">${se.map((x, i) => `<rect x="${i * w}" y="${50 - x[2] / vm * 22}" width="${w * 0.8}" height="${x[2] / vm * 22}" fill="${i && x[1] >= se[i - 1][1] ? '#2de3a5' : '#ff5f75'}" opacity=".55"/>`).join('')}` +
      `<polyline fill="none" stroke="#9cc2ff" stroke-width=".5" points="${se.map((x, i) => `${i * w + w / 2},${(25 - (x[1] - pl) / Math.max(1, ph - pl) * 23).toFixed(2)}`).join(' ')}"/></svg><div class="bm-ax"><span>${se[0][0]}</span><span>line: NIFTY future · bars: volume (green up, red down)</span><span>${se[n - 1][0]}</span></div><p class="n50-vt">${V.text}</p>`;
  } else $('n50-vol').innerHTML = '<div class="empty">The futures volume read starts once the market opens</div>';
}
let N50D = null;
function n50Det() {
  const x = (N50D || N50) && (N50D || N50).stocks.find((s) => s.sym === N50sel), box = $('n50-det'); if (!box) return;
  if (!x) { box.innerHTML = '<div class="mut" style="font-size:12px">Tap any box to see that stock\'s headlines, drivers and day range.</div>'; return; }
  const pos = x.hi > x.lo ? (x.px - x.lo) / (x.hi - x.lo) * 100 : 50;
  box.innerHTML = `<div class="d-h"><b>${x.name}</b><span class="${x.chg >= 0 ? 'up' : 'down'}">${fnum(x.px, 2)} · ${x.chg >= 0 ? '▲' : '▼'} ${Math.abs(x.chg).toFixed(2)}% · ${x.pts >= 0 ? '+' : ''}${x.pts} NIFTY pts</span><span class="mut">${x.sector} · weight ${x.w}%${x.exact ? '' : ' (approx)'} · turnover ₹${fnum(x.turnover_cr)} cr</span></div>` +
    `<div class="d-r"><span>low ${fnum(x.lo, 1)}</span><div><i style="left:${pos}%"></i></div><span>high ${fnum(x.hi, 1)}</span></div>` +
    (x.drivers.length ? `<div class="d-d">${x.drivers.map((d) => `<span class="${d.effect === 'hurts' ? 'down' : 'up'}">${d.driver.replace('_', ' ')} ${d.effect} it</span>`).join('')}</div>` : '') +
    (x.news.length ? `<ul class="d-n">${x.news.map((n) => `<li><span class="mut">${n.time || ''} · ${n.source || ''}</span> ${n.headline}</li>`).join('')}</ul>` : '<div class="mut" style="font-size:12px">No headline on it today.</div>') + n50Depth(x);
}
function n50Depth(x) {                                    /* the stock's own order book from the live feed: five best bids and offers, every tick */
  const b = window.bookOf && bookOf(x.key); if (!b || !(b.bids.length || b.asks.length)) return x.key ? '<div class="mut" style="font-size:11.5px;margin-top:6px">Its live order book shows here when ⚡ Live prices on this device is on.</div>' : '';
  const q = (v) => (v >= 1e5 ? (v / 1e5).toFixed(1) + 'L' : v.toLocaleString('en-IN')), rows = (a, c) => a.map(([qq, p]) => `<tr><td class="${c}">${q(qq)}</td><td>${fnum(p, 2)}</td></tr>`).join('');
  const tot = b.tbq + b.tsq, bw = tot ? b.tbq / tot * 100 : 50;
  return `<div class="n50-dp"><small>Order book · live · whole book: ${q(b.tbq)} to buy, ${q(b.tsq)} to sell${b.atp ? ` · VWAP ${fnum(b.atp, 2)} (${b.vwap > 0 ? 'above' : b.vwap < 0 ? 'below' : 'at'})` : ''}</small>` +
    `<div class="bar"><i style="width:${bw.toFixed(1)}%"></i></div><table><tr><td class="mut">bids</td><td class="mut">price</td></tr>${rows(b.bids, 'bq')}</table><table><tr><td class="mut">offers</td><td class="mut">price</td></tr>${rows(b.asks, 'aq')}</table></div>`;
}
setInterval(() => { if (!$('t-n50').hidden || !$('t-fno').hidden || !$('t-co').hidden) n50Load(); }, 20000);
window.addEventListener('resize', () => { if (!$('t-n50').hidden) n50Draw(); });
/* for docs/live.js and docs/agents.js: the 50 stocks, the order books, the swarm and their drawing, read live */
window.B50 = { get N50() { return N50; }, get OB50() { return OB50; }, get SWD() { return SWD; } };
Object.assign(window, { n50Load, n50Draw, wmCalc, wmDraw });

/* ---------------- Expiry day (0DTE): the study (quant/results/zero_dte.json) and today's rules ---------------- */
let XD = null, XDd = 150;
async function xdLoad() { if (!XD) XD = await jfetch(RAWQ + 'zero_dte.json'); xdDraw(); xpDraw(); }
const XDN = { buy_call: 'Buy far call', buy_put: 'Buy far put', buy_strangle: 'Buy far call + put', buy_trend: 'Buy with the morning move', buy_fade: 'Buy against the morning move',
  sell_call_spread: 'Sell call spread (+100 hedge)', sell_put_spread: 'Sell put spread (+100 hedge)', sell_condor: 'Sell both spreads (condor)', sell_trend_spread: 'Sell the spread on the far side' };
const XDT = ['09:30', '11:00', '12:30', '13:30', '14:30'];
function xdPf(x) { return x == null ? '—' : (+x).toFixed(2); }
function xdDraw() {
  const box = $('xd'); if (!box || !XD) return;
  const P = XD.playbook || {}, f = P.far_otm_buys || {}, la = P.far_otm_buys_after_1230 || {}, cs = P.credit_spreads_100_200 || {}, cm = P.credit_spreads_morning || {}, ps = P.put_spreads_midday || {};
  const cal = ((XD.monte_carlo || {}).calibration) || [], c9 = cal.find((c) => c.mc_win_prob === '90-100%') || {};
  $('xd-note').textContent = `${XD.expiry_days} expiry days, ${XD.period} · real NIFTY option prices · lot ${XD.lot} · held to settlement, after slippage and charges`;
  const ratio = cm.avg_loss_rs && cm.avg_win_rs ? Math.round(-cm.avg_loss_rs / cm.avg_win_rs) : null;
  let h = `<div class="xd-t">` +
    `<div class="kpi"><div class="l">Buying far out of the money</div><div class="v down">${f.expired_worthless_pct ?? '—'}% expired at 0</div><div class="s">${fnum(f.trades)} trades 150+ points out · won ${f.win_rate ?? '—'}% · profit factor ${xdPf(f.profit_factor)} · net ${inr(f.net_rs)}. Bought after 12:30: ${la.expired_worthless_pct ?? '—'}% worthless.</div></div>` +
    `<div class="kpi"><div class="l">Selling far out in the morning (100-pt hedge)</div><div class="v" style="color:var(--amber)">wins ${cm.win_rate ?? '—'}% · PF ${xdPf(cm.profit_factor)}</div><div class="s">${fnum(cm.trades)} spreads 100–200 points out at 09:30 / 11:00 · average win ${inr(cm.avg_win_rs)}, average loss ${inr(cm.avg_loss_rs)}${ratio ? ` — one loss wipes out about ${ratio} wins` : ''}. A high win rate is not a profit.</div></div>` +
    `<div class="kpi"><div class="l">Monte Carlo (1,000 outcomes)</div><div class="v up">said ${c9.mc_said_pct ?? '—'}% → won ${c9.actual_win_pct ?? '—'}%</div><div class="s">It predicts the most probable finish well — but the market already prices it: trades it rated 90%+ likely to win averaged ${inr(c9.actual_avg_rs)} each.</div></div>` +
    `<div class="kpi"><div class="l">Best family found: put spreads 12:30–13:30</div><div class="v ${(ps.profit_factor || 0) >= 1.2 ? 'up' : ''}">PF ${xdPf(ps.profit_factor)} · won ${ps.win_rate ?? '—'}%</div><div class="s">${fnum(ps.trades)} trades · first half PF ${xdPf(((ps.by_half || {}).first || {}).profit_factor)}, second half PF ${xdPf(((ps.by_half || {}).second || {}).profit_factor)} · worst ${inr(ps.worst_rs)} · needs the 2% expiry-day margin; not enabled (live allows debit structures only).</div></div></div>`;
  h += `<div class="xd-ctl">Strike distance from NIFTY: ${[100, 150, 200, 300, 500].map((d) => `<button data-d="${d}" class="${d === XDd ? 'on' : ''}">${d} pts</button>`).join('')}<span>· each cell: how often it won, and its profit factor (above 1 = made money) · ⚑ = the profit came from its 5 best days (without them it lost)</span></div>`;
  const G = {}; (XD.grid || []).forEach((r) => { G[r.strategy + '|' + r.time + '|' + r.dist] = r; });
  h += `<div class="tw"><table class="xdg"><thead><tr><th class="s">Entered at →</th>${XDT.map((t) => `<th>${t}</th>`).join('')}</tr></thead><tbody>` +
    Object.keys(XDN).map((k) => `<tr><th class="s">${XDN[k]}</th>${XDT.map((t) => {
      const r = G[k + '|' + t + '|' + XDd]; if (!r || r.trades < 30) return `<td class="c n"><b>—</b><span>${r ? r.trades + ' trades' : 'no credit'}</span></td>`;
      const pf = r.profit_factor ?? 0, luck = pf >= 1 && (r.net_without_best5_rs ?? 0) < 0, cl = luck ? 'a' : pf >= 1.3 ? 'g' : pf >= 0.9 ? 'a' : 'r';
      return `<td class="c ${cl}" title="${r.trades} trades · avg ${inr(r.avg_rs)} · worst ${inr(r.worst_rs)} · best ${inr(r.best_rs)} · without the 5 best: ${inr(r.net_without_best5_rs)}"><b>${r.win_rate}%</b><span>PF ${xdPf(r.profit_factor)}${luck ? ' ⚑' : ''}</span></td>`;
    }).join('')}</tr>`).join('') + `</tbody></table></div>`;
  const pcrRow = (nm, F) => { const B = (F || {}).by_pcr || {}; if (!B.low) return '';
    return `<tr><td>${nm}</td>${['low', 'middle', 'high'].map((k) => { const x = B[k] || {}; return `<td class="r num">won ${x.win_rate ?? '—'}% · PF ${xdPf(x.profit_factor)}</td>`; }).join('')}</tr>`; };
  const pc = (cs.by_pcr || {}).cut || [];
  h += `<div class="xd-h">Does the buyer/seller ratio help? (PCR = put OI ÷ call OI at entry)</div><div class="tw"><table><thead><tr><th>Family</th><th class="r">PCR lowest third</th><th class="r">PCR middle third</th><th class="r">PCR highest third</th></tr></thead><tbody>` +
    pcrRow('Far-OTM buys (150+ pts)', f) + pcrRow('Credit spreads 100–200 pts', cs) + pcrRow('Put spreads 12:30–13:30', ps) + `</tbody></table></div>` +
    (pc.length ? `<div class="mut" style="font-size:11.5px;margin-top:4px">For the credit spreads, "low" is PCR up to ${pc[0]} and "high" above ${pc[1]}. High PCR = writers selling puts (seen as support).</div>` : '');
  h += `<div class="xd-h">Monte Carlo: what it said vs what happened</div><div class="xd-cal">${cal.map((c) => `<span class="mut">${c.mc_win_prob} · ${fnum(c.trades)}</span><span title="Monte Carlo said"><i style="width:${c.mc_said_pct}%"></i></span><span title="actually won"><i class="a" style="width:${c.actual_win_pct}%"></i></span>`).join('')}</div>` +
    `<div class="mut" style="font-size:11.5px;margin-top:4px">Blue: the chance Monte Carlo gave · green: how often those trades actually won. The two match — the probability is right; the price already contains it.</div>`;
  const M = XD.one_vs_many || {};
  h += `<div class="xd-h">One trade or three on the same expiry day?</div><div class="tw"><table><thead><tr><th>Structure</th><th class="r">One trade at 12:30</th><th class="r">Three trades (11:00, 12:30, 14:30)</th><th class="r">Worst day, three trades</th><th class="r">Entries move together</th></tr></thead><tbody>` +
    Object.entries(M).map(([k, v]) => { const o = v['one_trade_12:30'] || {}, t = v.three_trades_same_day || {}, cr = Object.values(v.outcome_correlation_between_entries || {}).filter((x) => x != null);
      return `<tr><td>${XDN[k.split(' ')[0]] || k} · ${k.split(' ')[1]} pts</td><td class="r num">won ${o.win_rate}% · PF ${xdPf(o.profit_factor)}</td><td class="r num">won ${t.win_rate}% · PF ${xdPf(t.profit_factor)}</td><td class="r num">${inr(t.worst_rs)}</td><td class="r num">${cr.length ? Math.max(...cr).toFixed(2) : '—'}</td></tr>`; }).join('') + `</tbody></table></div>` +
    `<div class="mut" style="font-size:11.5px;margin-top:4px">More entries on the same day did not raise the chance of a winning day. The best single entry beat three entries (the extra ones were weaker), and three entries made the worst day worse — they all settle at the same closing price, so a big move hits every one. Probability builds across many expiry days, not within one.</div>`;
  const R = XD.rules || {};
  const RL = { weekly_expiry: 'Weekly expiry', monthly_expiry: 'Monthly expiry', close: 'Last trade', settlement: 'Settlement', lot: 'Lot size', premium: 'Premium',
    extra_elm_short_expiry_day: 'Extra margin on options sold', calendar_spread: 'Calendar spreads', stt: 'STT' };
  h += `<div class="xd-h">NSE / SEBI rules applied</div><ul class="xd-l">${Object.keys(RL).filter((k) => R[k]).map((k) => `<li><b>${RL[k]}:</b> ${R[k]}</li>`).join('')}</ul>` +
    `<div class="xd-h">What the desk does on expiry day</div><ul class="xd-l"><li><b>One trade</b> at most (other days: three).</li><li><b>No far-OTM lottery buys after 12:30</b>: a structure betting on an option 150+ points from the money is rejected (insurance legs of a hedged pair are allowed). Those options expired at zero ${la.expired_worthless_pct ?? '—'}% of the time.</li><li>No new entry after 14:30; an option bought and left in the money is sold before 15:30 to avoid 0.15% STT on its value.</li><li>Selling spreads stays <b>off</b>: live allows hedged debit structures only, and every option sold on expiry day needs an extra 2% margin (more than a ₹25–30k account has). Turning it on is your decision.</li></ul>`;
  box.innerHTML = h;
  box.querySelectorAll('.xd-ctl button').forEach((b) => b.onclick = () => { XDd = +b.dataset.d; xdDraw(); });
}
function xpDraw() {
  const card = $('xp-card'); if (!card) return;
  const on = OC && OC.expiry === today(); card.hidden = !on; if (!on) return;
  const P = (XD && XD.playbook) || {}, la = P.far_otm_buys_after_1230 || {}, S0 = OC.spot, elm = S0 ? Math.round(0.02 * S0 * 65) : null;
  const R = (XD && XD.rules) || {};
  $('xp-note').textContent = R.monthly_expiry && XD ? `${XD.expiry_days} past expiry days measured` : '';
  $('xp').innerHTML = `<ul class="xd-l"><li>NIFTY options expiring today trade until <b>15:30</b> and settle in cash at NIFTY's <b>closing price</b> (average of the last 30 minutes).</li>` +
    `<li>Every option <b>sold</b> today needs an extra <b>2% margin</b>${elm ? ` — about <b>${inr(elm)}</b> a lot at ${fnum(S0)}` : ''}. Calendar spreads get no margin relief today.</li>` +
    `<li>A bought option left in the money pays <b>0.15% STT</b> on its value at settlement — sell it before 15:30.</li>` +
    `<li>Desk today: <b>one trade</b> at most, nothing new after 14:30, and <b>no lottery tickets after 12:30</b>${la.expired_worthless_pct != null ? ` (options 150+ points out bought after 12:30 expired at zero on ${la.expired_worthless_pct}% of ${fnum(la.trades)} tries)` : ''}.</li></ul>`;
}
setInterval(() => { if (!$('t-fno').hidden) xpDraw(); }, 10000);

/* ---------------- Why NIFTY moves: the daily analyst (docs/data/why.json, docs/models/why_model.json) ---------------- */
/* ---------------- Exit plan: the options you hold (backend/exit_plan.py, quant/run_exit_plan.py) ---------------- */
let EXM = null, EXL = false;
function exDraw() {
  const box = $('ex-body'); if (!box) return;
  if (!EXM && !EXL) { EXL = true; jfetch(RAWM + 'exit_model.json').then((m) => { if (m) { EXM = m; exDraw(); } }); }
  const X = S.ex || {}, P = (X.positions || []).filter((p) => p.open !== false);
  const rs = (x) => x == null ? '—' : '₹' + fnum(x, x < 100 ? 2 : 0), pc = (x) => x == null ? '—' : Math.round(x) + '%';
  const dt = (d) => d ? new Date(d + 'T00:00:00').toLocaleDateString('en-IN', { weekday: 'short', day: '2-digit', month: 'short' }) : '—';
  $('ex-note').textContent = X.at ? `updated ${String(X.at).slice(11, 16)} IST · NIFTY ${fnum(X.spot, 0)} · alerts only, never an order` : 'shown once you hold a NIFTY option in INDmoney';
  let h = '';
  if (!P.length) h += '<div class="mut">No open NIFTY option in INDmoney right now. When you buy one, the desk sends its exit plan to your phone within a minute, then tells you when it turns green or red, checks it at 09:30, 13:00 and 14:45, and watches the stop and the time stop.</div>';
  P.forEach((p) => {
    const s = p.state || {}, o = p.odds || {}, ts = p.time_stop || {};
    const co = sellWord(p.key);      /* one voice: a SELL anywhere is a SELL here */
    const fl = p.flip || {}, a = p.advice && co && p.advice.action !== 'SELL' ? { ...p.advice, action: 'SELL', why: String(co.why || '').replace(/\.$/, ''), note: '' } : p.advice || null, net = p.pnl_net_rs;
    h += `<div class="ex-pos"><div class="ex-t"><b>${p.name}</b>${net != null ? `<span class="ex-pill ${fl.state === 'green' || (!fl.state && net >= 0) ? 'g' : 'r'}">${(fl.state || (net >= 0 ? 'green' : 'red')).toUpperCase()} ${net >= 0 ? '+' : '−'}₹${fnum(Math.abs(Math.round(net)))} after charges</span>` : ''} <span class="mut">· ${fnum(p.qty)} qty · paid ${rs(p.avg)} · now ${rs(p.ltp)} · ${s.left} session${s.left === 1 ? '' : 's'} to expiry · ${Math.abs(s.otm)} pts ${s.itm ? 'in' : 'out of'} the money</span></div>`;
    if (a) h += `<div class="ex-rec ${a.action === 'SELL' ? 'sell' : a.action === 'HOLD' ? '' : 'caution'}"><span class="ex-act ${a.action === 'SELL' ? 'down' : a.action === 'HOLD' ? 'up' : ''}">${a.action}</span>${a.why}.${a.note ? `<div style="margin-top:3px">${a.note}</div>` : ''}` +
      ((a.conditions || []).length ? `<div class="mut" style="margin-top:6px">Market at ${a.at}: ${a.for} sign${a.for === 1 ? '' : 's'} for this ${p.kind}, ${a.against} against</div><ul class="ex-c">` +
        a.conditions.map((c) => `<li><span class="v ${c.vote > 0 ? 'up' : c.vote < 0 ? 'down' : 'mut'}">${c.vote > 0 ? '+' : c.vote < 0 ? '−' : '·'}</span>${c.sign}: <b>${c.reading}</b> <span class="mut">— ${c.record}</span></li>`).join('') + '</ul>' : '') +
      (a.risks || []).map((r) => `<div style="margin-top:4px"><b style="color:var(--amber)">Risk</b> ${r}</div>`).join('') +
      '<div class="mut" style="margin-top:6px;font-size:11.5px">SELL comes only from the tested plan (for an option bought today: 30% stop, half the gain, NIFTY turning, 15:15; then stop, time stop, expiry-day rules). Market signs can turn HOLD into HOLD, CAUTION; none has a tested edge on direction after 09:15.</div></div>';
    h += `<div class="wy-k">` +
      `<div class="kpi"><div class="l">Stop</div><div class="v down">${rs(p.stop)}</div><div class="s">${p.day_exit ? (p.day_exit.level_why === 'LOCK' ? 'half of its best gain is kept' : '30% below your price, bought today') : `${p.mode === 'expiry_day' ? '30%' : '40%'} below ${rs(p.ref)}, ${p.basis}`}</div></div>` +
      `<div class="kpi"><div class="l">Target</div><div class="v ${p.target ? 'up' : 'mut'}">${p.target ? rs(p.target) : 'none'}</div><div class="s">${p.target ? '+30%, the expiry-day plan' : 'a fixed target sells the few big winners that pay for the losers'}</div></div>` +
      `<div class="kpi"><div class="l">Time stop</div><div class="v">${dt(ts.date)} ${ts.at || ''}</div><div class="s">${ts.rule || ''}</div></div>` +
      `<div class="kpi"><div class="l">Held to expiry</div><div class="v">${pc(o.expires_worthless_pct)}</div><div class="s">of ${fnum(o.n)} cases like this expired worthless; ${pc(o.settles_above_now_pct)} settled above ${rs(p.ltp)}</div></div></div>`;
    if ((p.ladder || []).length) h += '<div class="tw"><table class="wyt"><thead><tr><th>Price</th><th class="r">From now</th><th class="r">Before expiry</th><th class="r">Before the stop</th></tr></thead><tbody>' +
      p.ladder.map((x) => `<tr><td>${x.name === 'stop' ? '<span class="down">the stop</span>' : x.name} <b class="num">${rs(x.price)}</b></td><td class="r num ${x.pct >= 0 ? 'up' : 'down'}">${x.pct > 0 ? '+' : ''}${x.pct}%</td><td class="r num">${pc(x.touch)}</td><td class="r num">${x.name === 'stop' ? '' : pc(x.before_stop)}</td></tr>`).join('') + '</tbody></table></div>';
    if (p.odds_note) h += `<div class="mut" style="font-size:11.5px;margin-top:4px">${p.odds_note}</div>`;
    h += '</div>';
  });
  if (P.length) h += '<div class="mut" style="font-size:11.5px">Chances are how often options in the same state (sessions to expiry, time of day, distance from NIFTY) traded at each price, Oct 2024 – Dec 2026; a price and the stop in the same minute count as the stop. What you paid does not change what the option does next.</div>';
  box.innerHTML = h;
  const how = $('ex-how'); if (!how || !EXM) return;
  const M = EXM, PL = (M.plans || {}).overall || {}, BS = (M.plans || {}).by_situation || [], best = Object.values(M.best || {}), held = best.filter((b) => b.held_up).length;
  const half = (v) => v && v.trades ? `<td class="r num ${v.avg_return_pct >= 0 ? 'up' : 'down'}">${v.avg_return_pct > 0 ? '+' : ''}${v.avg_return_pct}%</td>` : '<td class="r">—</td>';
  let g = `<div class="mut" style="font-size:12px;margin:6px 0">${fnum(M.entries)} option buys (${M.expiries} weekly expiries, ${M.period}): calls and puts from 200 points in the money to 400 out, bought at 09:30, 11:30 and 13:30 on each of the last five sessions, followed minute by minute on real Upstox prices with full charges. First half: up to ${M.split}; second half: after it.</div>` +
    '<div class="tw"><table class="wyt"><thead><tr><th>Exit plan</th><th class="r">Avg, first half</th><th class="r">Avg, second half</th><th class="r">₹ a lot, 2nd half</th><th class="r">Win rate</th><th class="r">Profit factor</th></tr></thead><tbody>' +
    Object.entries(PL).map(([k, v]) => `<tr${k === 'desk plan' ? ' style="font-weight:600"' : ''}><td>${k}</td>${half(v.first)}${half(v.second)}<td class="r num">${v.second ? sg(v.second.avg_rs) : '—'}</td><td class="r num">${v.second ? v.second.win_rate + '%' : '—'}</td><td class="r num">${v.second && v.second.profit_factor != null ? v.second.profit_factor : '—'}</td></tr>`).join('') + '</tbody></table></div>';
  g += '<div class="wy-h">By situation: the desk plan against holding to expiry (first half / second half)</div><div class="tw"><table class="wyt"><thead><tr><th>Bought with</th><th>Strike</th><th class="r">Desk plan</th><th class="r">Hold to expiry</th></tr></thead><tbody>' +
    BS.map((r) => { const d = r['desk plan'] || {}, x = r['hold to expiry'] || {}, f = (v) => v && v.trades ? (v.avg_return_pct > 0 ? '+' : '') + v.avg_return_pct + '%' : '—';
      return `<tr><td>${r.sessions_left}</td><td>${r.strike}</td><td class="r num">${f(d.first)} / ${f(d.second)}</td><td class="r num">${f(x.first)} / ${f(x.second)}</td></tr>`; }).join('') + '</tbody></table></div>';
  const dp = PL['desk plan'] || {}, ho = PL['hold to expiry'] || {}, tg = PL['desk plan + sell at +100%'] || {}, sgp = (x) => x == null ? '—' : (x > 0 ? '+' : '') + x + '%';
  g += '<ul class="wy-l">' +
    `<li><b>Holding to expiry was the worst choice in every situation, in both halves</b> (${sgp((ho.first || {}).avg_return_pct)} and ${sgp((ho.second || {}).avg_return_pct)} a trade). Worst of all: an out-of-the-money option carried into expiry day.</li>` +
    `<li>A stop on the premium did most of the work. A fixed profit target made results worse (+100% target: ${sgp((tg.first || {}).avg_return_pct)} / ${sgp((tg.second || {}).avg_return_pct)}), because it sells the few big winners that pay for the many small losses. Moving the stop to cost after +50% did not help either.</li>` +
    `<li><b>No exit plan turns a random option buy into a profit</b>: the desk plan averaged ${sgp((dp.first || {}).avg_return_pct)} and ${sgp((dp.second || {}).avg_return_pct)} a trade. The exit decides how much you lose when wrong; the edge has to come from the entry.</li>` +
    `<li>Fine-tuning per situation did not survive: of ${best.length} situations, the best of 420 plans picked on the first half held up on the second half in only ${held}. So the desk uses one simple plan everywhere, and gives you the odds for your option's state instead.</li></ul>` +
    '<div class="mut" style="font-size:11.5px">quant/run_exit_plan.py · docs/models/exit_model.json · Upstox expired option 1-minute candles. Past odds, not a forecast; not investment advice.</div>';
  how.innerHTML = g;
}

let WY = null, WYM = null, WYt = 'today';
async function wyLoad() { const d = await get('why'); if (d) WY = d; if (!WYM) WYM = await jfetch(RAWM + 'why_model.json'); wyDraw(); }
function wyPct(r) { return r && r.right_pct != null ? `${r.right_pct}%` : '—'; }
function wyCls(r) { return !r ? 'c' : r.verdict === 'edge' ? 'e' : r.verdict === 'reversed' ? 'x' : 'c'; }
function wyRec(r) { return r ? `<span class="${wyCls(r)}" title="${r.days} days · ${r.verdict}">${wyPct(r)}</span>` : '—'; }
function wyDraw() {
  const box = $('why'); if (!box) return;
  const M = WYM || {}, W = WY || {}, B = W.brief || {}, R = W.review || {}, st = W.stats || {};
  $('why-note').textContent = W.day ? `${W.day}${B.at ? ' · before the open ' + B.at : ''}${R.at ? ' · after the close ' + R.at : ''} · measured on ${fnum(M.days)} sessions ${M.from || ''} – ${M.to || ''}` : (M.days ? `measured on ${fnum(M.days)} sessions` : '—');
  document.querySelectorAll('#why-tabs button').forEach((b) => { b.classList.toggle('on', b.dataset.w === WYt); b.onclick = () => { WYt = b.dataset.w; wyDraw(); }; });
  const S = M.signals || {}, wm = M.where_it_moves || {}, sz = M.size || {}, wf = M.walk_forward_vote || {}, ar = M.after_a_run || {};
  let h = '';
  if (WYt === 'today') {
    if (!B.day && !R.day) { box.innerHTML = '<div class="mut">The first note arrives at 08:50 on the next trading day; the why-it-moved review at 15:40.</div>'; return; }
    const lg = B.lean_gap || {}, ld = B.lean_day || {}, z = B.size || {};
    const dir = (x) => x === 'UP' ? '<span class="up">▲ up</span>' : x === 'DOWN' ? '<span class="down">▼ down</span>' : '<span class="mut">no lean</span>';
    if (B.day) h += `<div class="wy-k">` +
      `<div class="kpi"><div class="l">Opening gap</div><div class="v">${dir(lg.direction)}</div><div class="s">${lg.direction !== 'NONE' && lg.direction ? `${lg.for} signs to ${lg.against} · right ${lg.tested_right_pct}% in 2025–26 tests` : 'overnight signs quiet or split'}</div></div>` +
      `<div class="kpi"><div class="l">Full day</div><div class="v">${dir(ld.direction)}</div><div class="s">${ld.direction !== 'NONE' && ld.direction ? `right ${ld.tested_right_pct}% in tests — a small edge, mostly the gap` : 'no lean'}</div></div>` +
      `<div class="kpi"><div class="l">After 09:15</div><div class="v mut">no tested edge</div><div class="s">best combination ${((wf.session || {}).test_right_pct) ?? '—'}%: could be luck</div></div>` +
      `<div class="kpi"><div class="l">Size of the day</div><div class="v">±${fnum(z.sigma_pts)} pts</div><div class="s">India VIX ${z.vix ? (+z.vix).toFixed(1) : '—'} · 1%+ day chance ${z.big_day_odds_pct ?? '—'}% (normal ${sz.base_big_day_pct ?? 18}%)</div></div></div>`;
    const nt = [B.note, R.note].filter(Boolean); if (nt.length) h += `<div class="mut" style="font-size:11.5px;margin:-4px 0 6px">${nt.join(' ')}</div>`;
    if (R.day) h += `<div class="wy-h">Why NIFTY moved today · ${R.at}</div><ul class="wy-l">${(R.lines || []).map((l) => `<li>${l}</li>`).join('')}</ul>`;
    const J = W.jolts || [];
    if (J.length) h += `<div class="wy-h">Jolts today · sudden moves and what was around them</div>` + J.slice(-6).reverse().map((j) => `<div class="wy-j"><b class="${j.pts > 0 ? 'up' : 'down'}">${j.pts > 0 ? '+' : ''}${j.pts} pts in ${j.window_min} min</b> <span class="mut">${j.from}–${j.at} · NIFTY ${fnum(j.price)}</span><br>${(j.why || []).join('<br>')}</div>`).join('');
    if (B.day) h += `<div class="wy-h">Before the open · ${B.at}</div><ul class="wy-l">${(B.lines || []).map((l) => `<li>${l}</li>`).join('')}</ul>` +
      `<div class="tw"><table class="wyt"><thead><tr><th>Sign known before 09:15</th><th>Reading</th><th>Points</th><th class="r">Right on the gap</th><th class="r">Right on the day</th><th class="r">Right after 09:15</th></tr></thead><tbody>` +
      (B.signs || []).map((g) => `<tr><td>${g.label}${g.strong ? ' <b class="x">strong</b>' : ''}</td><td class="num">${g.reading}</td><td>${g.points === 'UP' ? '<span class="up">▲</span>' : g.points === 'DOWN' ? '<span class="down">▼</span>' : '<span class="mut">–</span>'}</td>` +
        `<td class="r num">${wyRec(g.record.gap)}</td><td class="r num">${wyRec(g.record.day)}</td><td class="r num">${wyRec(g.record.session)}</td></tr>`).join('') + `</tbody></table></div>` +
      `<div class="mut" style="font-size:11.5px;margin-top:4px">How often each sign pointed the right way, Feb 2022 – Dec 2026 (strong readings use the strong-day record). <span class="up">Green</span> = an edge in both halves of the history; amber = right less than half the time (the opposite reading worked); grey = a coin toss. Gaps were up ${M.base_rates ? M.base_rates.gap_up_pct : '—'}% of days anyway.</div>`;
    if (R.day && (R.big_legs || []).length) h += `<div class="wy-h">The day's swings</div><div class="tw"><table class="wyt"><thead><tr><th>When</th><th class="r">Points</th><th>From → to</th><th>Headlines around it</th></tr></thead><tbody>` +
      (R.legs || []).filter((l) => Math.abs(l.pts) >= 40).map((l) => { const b = (R.big_legs || []).find((x) => x.from === l.from && x.to === l.to) || {};
        return `<tr><td class="num">${l.from}–${l.to}</td><td class="r num ${l.pts > 0 ? 'up' : 'down'}">${l.pts > 0 ? '+' : ''}${fnum(l.pts)}</td><td class="num">${fnum(l.start)} → ${fnum(l.end)}</td><td style="font-size:11.5px">${(b.headlines || []).map((x) => `<span class="mut">${x.hm}</span> ${x.headline}`).join('<br>') || '<span class="mut">—</span>'}</td></tr>`; }).join('') + `</tbody></table></div>`;
  } else if (WYt === 'hist') {
    const ss = S.spx || {}, au = ar.two_sessions_up_1pct || {}, ad = ar.two_sessions_down_1pct || {}, vh = (sz.warnings || {}).india_vix_high || {};
    h += `<div class="wy-k">` +
      `<div class="kpi"><div class="l">Decided overnight</div><div class="v">${wm.gap_share_of_variance_pct ?? '—'}%</div><div class="s">of NIFTY's daily movement is in the opening gap, before anyone in India can trade</div></div>` +
      `<div class="kpi"><div class="l">Last night's S&amp;P 500 → the gap</div><div class="v up">${wyPct(ss.gap)}</div><div class="s">right on ${fnum((ss.gap || {}).days)} days · on the full day ${wyPct(ss.day)} · after 09:15 ${wyPct(ss.session)}</div></div>` +
      `<div class="kpi"><div class="l">Direction after 09:15</div><div class="v mut">${((wf.session || {}).test_right_pct) ?? '—'}%</div><div class="s">best combination, tested on 2025–26 (interval ${((wf.session || {}).ci95 || []).join('–')}%): no reliable edge</div></div>` +
      `<div class="kpi"><div class="l">Size is more predictable</div><div class="v" style="color:var(--amber)">${vh.big_day_pct ?? '—'}% vs ${sz.base_big_day_pct ?? '—'}%</div><div class="s">chance of a 1%+ day with India VIX at 17+, against an average day</div></div></div>`;
    h += `<div class="tw"><table class="wyt"><thead><tr><th>Sign known before 09:15</th><th class="r">Right on the gap</th><th class="r">Right on the day</th><th class="r">Right after 09:15</th><th class="r">Days</th></tr></thead><tbody>` +
      Object.entries(S).filter(([k]) => k !== 'gap').sort((a, b) => ((b[1].day || {}).right_pct || 0) - ((a[1].day || {}).right_pct || 0)).map(([k, v]) => `<tr><td>${v.label}</td><td class="r num">${wyRec(v.gap)}</td><td class="r num">${wyRec(v.day)}</td><td class="r num">${wyRec(v.session)}</td><td class="r num">${fnum((v.day || {}).days)}</td></tr>`).join('') +
      (S.gap ? `<tr><td>${S.gap.label}</td><td class="r">—</td><td class="r">—</td><td class="r num">${wyRec(S.gap.session)}</td><td class="r num">${fnum((S.gap.session || {}).days)}</td></tr>` : '') + `</tbody></table></div>`;
    const W8 = sz.warnings || {};
    h += `<div class="wy-h">Big-day warnings (a 1%+ close-to-close move; ${sz.base_big_day_pct}% of all days)</div><div class="tw"><table class="wyt"><thead><tr><th>Warning before 09:15</th><th class="r">Days</th><th class="r">Big day followed</th><th class="r">× normal</th></tr></thead><tbody>` +
      Object.values(W8).map((w) => `<tr><td>${w.label}</td><td class="r num">${fnum(w.days)}</td><td class="r num">${w.big_day_pct}%</td><td class="r num ${w.lift >= 1.5 ? 'up' : ''}">${w.lift}×</td></tr>`).join('') + `</tbody></table></div>`;
    h += `<ul class="wy-l"><li>After two sessions up 1%+, NIFTY rose again the next day ${au.next_day_same_way_pct}% of ${au.days} times and fell 1%+ within three days only ${au.next3_reverse_1pct_pct}% of the time. Betting on a quick reversal after a rally has been the losing side.</li>` +
      `<li>After two sessions down 1%+, the next three days were a coin toss (${ad.next3_same_way_pct}% kept falling).</li>` +
      `<li>The day's high or low came in the first 30 minutes on about a third of days (high ${(wm.high_made_pct || {})['09:15-09:44']}%, low ${(wm.low_made_pct || {})['09:15-09:44']}%), and in the last hour on about a quarter.</li>` +
      `<li>A strong first hour (0.4%+) carried on for the rest of the day ${wm.after_strong_first_hour_rest_continues_pct}% of ${wm.after_strong_first_hour_days} times: barely better than a coin.</li>` +
      `<li>Over four sessions NIFTY fell 1%+ ${((M.n_session_moves || {})['4'] || {})['fall_1pct_or_more']}% of the time and rose 1%+ ${((M.n_session_moves || {})['4'] || {})['rise_1pct_or_more']}%. An out-of-the-money option bought four days before expiry needs one of those, and quickly.</li></ul>` +
      `<div class="mut" style="font-size:11.5px">quant/run_why.py · NIFTY 1-minute candles (Upstox), Yahoo Finance daily closes, NSE participant open interest. With 16 signs and 3 targets tested, one or two small "edges" can be luck: trust the big, steady ones (overnight US → gap; India VIX → size).</div>`;
  } else {
    const lg = st.lean_gap || {}, ld = st.lean_day || {};
    h += `<div class="wy-k"><div class="kpi"><div class="l">Days recorded</div><div class="v">${st.days || 0}</div><div class="s">since the analyst started</div></div>` +
      `<div class="kpi"><div class="l">Gap lean right</div><div class="v">${lg.days ? `${lg.right} of ${lg.days}` : '—'}</div><div class="s">tested on 2025–26: ${(wf.gap || {}).test_right_pct ?? '—'}%</div></div>` +
      `<div class="kpi"><div class="l">Day lean right</div><div class="v">${ld.days ? `${ld.right} of ${ld.days}` : '—'}</div><div class="s">tested on 2025–26: ${(wf.day || {}).test_right_pct ?? '—'}%</div></div>` +
      `<div class="kpi"><div class="l">Day inside ±1 VIX move</div><div class="v">${st.inside_sigma_pct ?? '—'}%</div><div class="s">${st.big_days || 0} big (1%+) days so far</div></div></div>`;
    h += (st.signs || []).length ? `<div class="tw"><table class="wyt"><thead><tr><th>Sign</th><th class="r">Days on</th><th class="r">Right on the gap</th><th class="r">Right on the day</th><th class="r">Right after 09:15</th><th class="r">2022–26 (day)</th></tr></thead><tbody>` +
      st.signs.map((r) => `<tr><td>${r.label}</td><td class="r num">${r.days}</td><td class="r num">${r.gap_right_pct}%</td><td class="r num">${r.day_right_pct}%</td><td class="r num">${r.session_right_pct}%</td><td class="r num mut">${r.hist_day_pct ?? '—'}%</td></tr>`).join('') + `</tbody></table></div>` +
      `<div class="mut" style="font-size:11.5px;margin-top:4px">A few weeks of live days prove nothing either way; the 2022–26 column is the one with enough days behind it.</div>` : '<div class="mut">The live record starts with the first review at 15:40.</div>';
  }
  box.innerHTML = h;
}
setInterval(() => { if (!$('t-fno').hidden) wyLoad(); }, 60000);

/* ---------------- IV rank: are options cheap or expensive today? ---------------- */
let IVRES = null;
async function ivLoad() { if (!IVRES) IVRES = await jfetch(RAWQ + 'ivrank.json'); ivDraw(); }
function ivDraw() {
  const box = $('oc-ivr'); if (!box) return; const R = OC && OC.iv_rank;
  if (!R || R.pct == null) { box.innerHTML = OC && OC.expiry === today() ? '<span class="mut">IV rank is skipped on expiry day (same-day options are priced differently)</span>' : ''; return; }
  const B = (IVRES && IVRES.buckets && IVRES.buckets[R.label]) || {}, col = R.label === 'cheap' ? '#2de3a5' : R.label === 'expensive' ? '#ff8fa3' : '#ffd27a';
  box.innerHTML = `<div class="ivr-h"><b style="color:${col}">IV ${R.label.toUpperCase()}</b><span>ATM IV ${R.iv}% · higher than ${Math.round(R.pct)}% of the last ${R.sessions} sessions (range ${R.low}%–${R.high}%)</span></div>` +
    `<div class="ivr-g"><i style="left:${R.pct}%"></i><span style="left:30%"></span><span style="left:70%"></span></div><div class="ivr-l"><span>cheap</span><span>middle</span><span>expensive</span></div>` +
    (B.days ? `<div class="ivr-t">On ${R.label} days since Oct 2024 (${B.days}): NIFTY moved more than options priced on <b>${B.moved_more_than_priced_pct}%</b> of days · call + put together: profit factor <b>${(B.straddle || {}).profit_factor}</b> · one side in the morning's direction, at the money: <b>${((B.call_or_put || {}).ATM || {}).profit_factor}</b>, 100 points in the money: <b>${((B.call_or_put || {}).ITM || {}).profit_factor}</b>, out of the money: <b>${((B.call_or_put || {}).OTM || {}).profit_factor}</b>.</div>` : '');
}
setInterval(() => { if (!$('t-oc').hidden || !$('t-fno').hidden) ivDraw(); }, 5000);

/* ---------------- Option writers' map: OI by strike, walls, max pain, today's fresh writing ---------------- */
let OIRES = null;
async function oiLoad() { if (!OIRES) OIRES = await jfetch(RAWQ + 'oi.json'); wmDraw(); }
function wmCalc(C) {
  const R = (C && C.rows || []).filter((r) => r.ce && r.pe && r.ce.oi != null && r.pe.oi != null); if (R.length < 9) return null;
  const S = C.spot, up = R.filter((r) => r.k >= S), dn = R.filter((r) => r.k <= S), by = (a, f) => a.reduce((b, r) => (f(r) > f(b) ? r : b), a[0]);
  const cw = up.length && by(up, (r) => r.ce.oi).k, pw = dn.length && by(dn, (r) => r.pe.oi).k, ncw = up.length && by(up, (r) => r.ce.doi || 0).k, npw = dn.length && by(dn, (r) => r.pe.doi || 0).k;
  const pain = R.reduce((b, x) => { const v = R.reduce((a, r) => a + Math.max(0, x.k - r.k) * r.pe.oi + Math.max(0, r.k - x.k) * r.ce.oi, 0); return v < b[1] ? [x.k, v] : b; }, [null, Infinity])[0];
  const co = R.reduce((a, r) => a + r.ce.oi, 0), po = R.reduce((a, r) => a + r.pe.oi, 0), cd = R.reduce((a, r) => a + (r.ce.doi || 0), 0), pd = R.reduce((a, r) => a + (r.pe.doi || 0), 0);
  return { R, S, cw, pw, ncw, npw, pain, pcr: co ? po / co : null, cd, pd };
}
function wmDraw() {
  const box = $('wm'); if (!box || $('t-oc').hidden) return; const W = wmCalc(window.ocLiveChain ? ocLiveChain(OC) : OC);
  if (!W) { box.innerHTML = '<div class="empty">Waiting for the option chain</div>'; return; }
  $('wm-note').innerHTML = `expiry ${OC.expiry} · ${OC.day === today() ? '' : 'last session '}` + (window.liveBadge ? liveBadge(String(OC.at || '').slice(0, 8)) : '');
  const mx = Math.max(...W.R.map((r) => Math.max(r.ce.oi, r.pe.oi))), rows = W.R.slice().sort((a, b) => b.k - a.k); let spotDone = false;
  const tag = (r) => [r.k === W.cw ? '<em class="wmc">call wall</em>' : '', r.k === W.pw ? '<em class="wmp">put wall</em>' : '', r.k === W.pain ? '<em class="wmn">max pain</em>' : '', r.k === W.ncw && r.k !== W.cw ? '<em class="wmc">new call writing</em>' : '', r.k === W.npw && r.k !== W.pw ? '<em class="wmp">new put writing</em>' : ''].join('');
  let html = '<div class="wm-h"><span>PUT writers (support) ◀</span><span>strike</span><span>▶ CALL writers (resistance)</span></div>';
  rows.forEach((r) => {
    if (!spotDone && r.k < W.S) { html += `<div class="wm-spot"><span>NIFTY ${fnum(W.S, 1)}</span></div>`; spotDone = true; }
    const pb = r.pe.oi / mx * 100, cb = r.ce.oi / mx * 100, pa = Math.max(0, r.pe.doi || 0) / mx * 100, ca = Math.max(0, r.ce.doi || 0) / mx * 100;
    html += `<div class="wm-r${r.k === W.cw || r.k === W.pw ? ' strong' : ''}"><div class="wm-l"><i style="width:${pb}%"></i><b style="width:${Math.min(pa, pb)}%"></b><span>${fnum(r.pe.oi / 1e5, 1)}L${r.pe.doi ? ` <small class="${r.pe.doi > 0 ? 'up' : 'down'}">${r.pe.doi > 0 ? '+' : ''}${fnum(r.pe.doi / 1e5, 1)}</small>` : ''}</span></div>` +
      `<div class="wm-k">${fnum(r.k)}${tag(r)}</div><div class="wm-c"><i style="width:${cb}%"></i><b style="width:${Math.min(ca, cb)}%"></b><span>${fnum(r.ce.oi / 1e5, 1)}L${r.ce.doi ? ` <small class="${r.ce.doi > 0 ? 'down' : 'up'}">${r.ce.doi > 0 ? '+' : ''}${fnum(r.ce.doi / 1e5, 1)}</small>` : ''}</span></div></div>`;
  });
  const lean = W.pd > 0 && W.cd <= 0 ? 'Put writers are adding and call writers are leaving: writers lean UP.' : W.cd > 0 && W.pd <= 0 ? 'Call writers are adding and put writers are leaving: writers lean DOWN.' : W.pd > W.cd ? 'More fresh put writing than call writing: a mild lean up.' : W.cd > W.pd ? 'More fresh call writing than put writing: a mild lean down.' : 'Writers are balanced.';
  const Rz = (OIRES && OIRES.results) || {}, ex = OC.expiry === today(), key = (t) => `${t} ${ex ? 'expiry days' : 'other days'}`, nowT = IST().toTimeString().slice(0, 5), t0 = nowT < '11:30' ? '10:30' : nowT < '13:30' ? '12:30' : '14:30', T = Rz[key(t0)];
  const RG = OIRES && OIRES.range && OIRES.range[key(t0)], ww = W.cw - W.pw, near = W.R.filter((r) => Math.abs(r.k - W.S) <= 200).reduce((a, r) => a + r.ce.oi + r.pe.oi, 0), all_ = W.R.reduce((a, r) => a + r.ce.oi + r.pe.oi, 0), conc = all_ ? near / all_ : null;
  let rng = '';
  if (RG && RG.wall_w && RG.wall_w.cut) { const b = (v, c) => (v <= c[0] ? 'low' : v <= c[1] ? 'middle' : 'high'), bw = b(ww, RG.wall_w.cut), bc = conc != null && RG.concentration ? b(conc, RG.concentration.cut) : null, big = bw === 'high' || bc === 'low', small = bw === 'low' && bc === 'high';
    rng = `<p class="wm-t"><b>Range read (measured):</b> walls ${fnum(ww)} points apart (${bw === 'low' ? 'narrow' : bw === 'high' ? 'wide' : 'typical'}: NIFTY then travelled ${RG.wall_w[bw].avg_range_after_pct}% on average for the rest of the day)${bc ? `; ${Math.round(conc * 100)}% of the OI sits within 200 points (${bc === 'high' ? 'packed near the money' : bc === 'low' ? 'spread out' : 'typical'}: ${RG.concentration[bc].avg_range_after_pct}%)` : ''}. ${big ? '<b>Writers expect room to move: a bigger day is more likely.</b>' : small ? '<b>Writers have NIFTY boxed in: a small day is more likely; option buyers need a catalyst.</b>' : 'A typical day is the base case.'} OI tells how far, not which way.</p>`; }
  html += `<div class="wm-sum"><p><b>Call wall ${fnum(W.cw)}</b> (most call OI above NIFTY: writers bet it stays below) · <b>put wall ${fnum(W.pw)}</b> (most put OI below: writers bet it stays above) · <b>max pain ${fnum(W.pain)}</b> · PCR <b>${W.pcr ? W.pcr.toFixed(2) : '—'}</b>. Today: calls ${W.cd >= 0 ? '+' : ''}${fnum(W.cd / 1e5, 1)}L, puts ${W.pd >= 0 ? '+' : ''}${fnum(W.pd / 1e5, 1)}L. ${lean}</p>` +
    (T ? `<p class="wm-t"><b>Measured (${OIRES.period}, ${T.sessions} ${ex ? 'expiry' : 'non-expiry'} sessions at ${t0}):</b> NIFTY closed between the walls on <b>${T.close_inside_walls_pct}%</b> of days, against <b>${T.same_width_band_around_nifty_pct}%</b> for a band of the same width simply centred on NIFTY. It moved toward max pain on <b>${T.moved_toward_max_pain_pct}%</b> of days; guessing "close = max pain" was off by ${T.error_if_close_eq_max_pain_pts} points on average, against ${T.error_if_close_eq_now_pts} for "close = where NIFTY is now".${T.same_width_band_around_nifty_pct >= T.close_inside_walls_pct && T.error_if_close_eq_now_pts <= T.error_if_close_eq_max_pain_pts ? ' <b>Verdict: the walls show where writers sit today; they did not predict the close better than NIFTY\'s own position. Use them as levels to watch, not as a target.</b>' : ''}</p>` : '') + rng + '</div>';
  box.innerHTML = html;
}
setInterval(() => { if (!$('t-oc').hidden) wmDraw(); }, 5000);

/* ---------------- Event agent card + instant notifications on this device ---------------- */
let EVS = null;
const NKEY = 'desk_notify_seen', notifyOn = () => { try { return localStorage.getItem('desk_notify') === '1' && 'Notification' in window && Notification.permission === 'granted'; } catch (e) { return false; } };
function beep() { try { const a = new (window.AudioContext || window.webkitAudioContext)(), o = a.createOscillator(), g = a.createGain(); o.frequency.value = 880; g.gain.value = 0.08; o.connect(g); g.connect(a.destination); o.start(); setTimeout(() => { o.frequency.value = 1320; }, 120); setTimeout(() => { o.stop(); a.close(); }, 260); } catch (e) {} }
function notifyOnce(id, title, body) {
  let seen = {}; try { seen = JSON.parse(localStorage.getItem(NKEY) || '{}'); } catch (e) {}
  const d = today(); if (seen.d !== d) seen = { d, ids: [] };
  if (seen.ids.includes(id)) return; seen.ids.push(id); try { localStorage.setItem(NKEY, JSON.stringify(seen)); } catch (e) {}
  if (!notifyOn()) return;
  try { const n = new Notification(title, { body, tag: id, requireInteraction: true }); n.onclick = () => { window.focus(); n.close(); }; } catch (e) {}
  beep();
}
function notifyScan(first) {
  const d = today(), mark = (id, t, b) => (first ? (() => { let s = {}; try { s = JSON.parse(localStorage.getItem(NKEY) || '{}'); } catch (e) {} if (s.d !== d) s = { d, ids: [] }; if (!s.ids.includes(id)) s.ids.push(id); try { localStorage.setItem(NKEY, JSON.stringify(s)); } catch (e) {} })() : notifyOnce(id, t, b));
  (S.trades || []).filter((t) => t.desk === 'FNO' && t.day === d).forEach((t) => {
    const legs = (t.legs || []).map((l) => `${l.side === 'S' ? 'SELL' : 'BUY'} ${fnum(l.strike)} ${l.kind} @ ${fnum(l.entry, 1)}`).join(' + ');
    mark(t.id + ':open', `Desk bought: ${legs}`, `${t.label} · ${t.reason || ''}`.slice(0, 240));
    if (t.status === 'WIN' || t.status === 'LOSS') mark(t.id + ':close', `Desk sold: ${t.label} ${sg(Math.round(+t.pnl_rs || 0))}`, `${t.why || ''}`.slice(0, 240));
  });
  ((EVS || {}).signals || []).forEach((g) => mark('ev:' + g.pid + ':' + g.at, `EVENT: ${g.name} (prices confirm)`, `${g.headline} · Consider ${g.buy}`.slice(0, 240)));
  ((DCS || {}).day === d ? (DCS.payloads || []) : []).forEach((p) => { const I = p.instrument || {}; mark('dec:' + p.id, p.type === 'setup' || p.type === 'breakout' ? `${p.type.toUpperCase()} ${p.directional_bias}: ${(((p.strategy_structure || {}).name) || '').replace(/_/g, ' ')} x${p.recommended_lots} · debit ${inr(p.total_net_debit_rs)} · target ${(p.expected_target_exit || {}).structure_value} · stop ${(p.downside_stop_loss || {}).structure_value}` : p.type === 'profit_zone' ? `PROFIT ZONE: ${(p.strategy_structure || '').toString().replace(/_/g, ' ')} · stop to cost ${p.stop_moved_to}` : `PRE-MARKET ${p.directional_bias}: gap ${p.expected_gap_pts} pts${p.extreme_gap ? ' (EXTREME)' : ''}`, JSON.stringify(p).slice(0, 240)); });
  const cz = (S.macro || {}).day === d ? (S.macro || {}).caution : null; if (cz && cz.level === 'HIGH') mark('caution:' + d, '⚠ CAUTION: shock against Indian shares', cz.text.slice(0, 240));
}
let NSCAN = 0; setInterval(() => { notifyScan(NSCAN++ === 0); }, 8000);
async function evLoad() { const e = await get('event_signals'); if (e) { EVS = e; } eaDraw(); }
setInterval(evLoad, 15000); setTimeout(evLoad, 2500);
function eaDraw() {
  let card = $('ea-card'); const ov = document.querySelector('#t-over .ov2'); if (!ov) return;
  if (!card) { card = E('div', 'card'); card.id = 'ea-card'; card.innerHTML = '<h2>Event agent · headline → playbook → price confirms → alert <em id="ea-note">—</em></h2><div id="ea-n"></div><div id="ea"></div>'; ov.parentNode.insertBefore(card, ov.nextSibling); }
  const st = notifyOn();
  $('ea-n').innerHTML = st ? '<div class="al-row">🔔 Instant notifications are on for this device (keep this page open in a tab).</div>' : '<div class="al-row"><button class="btn" id="ea-on">🔔 Notify me on this device</button> A pop-up and a sound the moment the desk buys or sells an option, an event is confirmed, or a caution trips, while this page is open. For alerts with the page closed, set the <code>NTFY_TOPIC</code> secret (phone app).</div>';
  const b = $('ea-on'); if (b) b.onclick = async () => { try { const r = await Notification.requestPermission(); if (r === 'granted') { localStorage.setItem('desk_notify', '1'); notifyOnce('test:' + Date.now(), 'Desk notifications are on', 'You will hear a chime and see the trade here.'); } } catch (e) {} eaDraw(); };
  const E_ = EVS || {}, W = Object.values(E_.watch || {}), d = today();
  $('ea-note').textContent = E_.day === d ? `${W.length} event${W.length === 1 ? '' : 's'} today · ${(E_.signals || []).length} confirmed` : 'watching the news';
  if (E_.day !== d || !W.length) { $('ea').innerHTML = '<div class="empty">No playbook event yet today. Watching: RBI hike or cut, US yields jump, crude spike or Gulf shipping attack.</div>'; return; }
  $('ea').innerHTML = W.map((w) => { const g = (E_.signals || []).find((x) => x.pid === w.pid), cls = w.status === 'confirmed' ? 'buyc' : w.status === 'watching' ? 'wait' : 'both';
    return `<div class="mv"><div><span class="vb ${cls}">${w.status.toUpperCase()}</span><span class="ins">${g ? g.name : w.pid.replace('_', ' ')}</span></div><div class="why">${w.seen} · ${w.headline}</div>` +
      `<div class="rw"><div><small>Gap since headline</small><b class="${(w.spread_now || 0) >= 0 ? 'up' : 'down'}">${w.spread_now != null ? (w.spread_now >= 0 ? '+' : '') + w.spread_now + '%' : '—'}</b></div><div><small>Confirmed at</small><b>${w.at || '—'}</b></div><div><small>After 60 min</small><b>${w['60m'] != null ? (w['60m'] >= 0 ? '+' : '') + w['60m'] + '%' : '—'}</b></div><div><small>To now / close</small><b>${w.close != null ? (w.close >= 0 ? '+' : '') + w.close + '%' : '—'}</b></div></div>` +
      (g ? `<div class="why">${g.why}. Consider ${g.buy}. Strongest: ${g.strongest.join(', ')} · weakest: ${g.weakest.join(', ')}. ${g.exit}</div>` : '') + '</div>'; }).join('');
}

/* ---------------- Decision engine: JSON payloads, session map, pre-market ---------------- */
let DCS = null;
async function decLoad() { const d = await get('decisions'); if (d) DCS = d; decDraw(); mcDraw(); }
setInterval(decLoad, 10000); setTimeout(decLoad, 3000);
function decDraw() {
  const ov = document.querySelector('#t-over .ov2'); if (!ov) return; let card = $('dc-card');
  if (!card) { card = E('div', 'card'); card.id = 'dc-card'; card.innerHTML = '<h2>Decision feed · structured payloads (paper) <em id="dc-note">—</em></h2><div id="dc-k"></div><div id="dc"></div>'; ov.parentNode.insertBefore(card, ov.nextSibling); }
  const D = DCS || {}, C = D.calib || {}, P = (D.day === today() ? D.payloads || [] : []).slice().reverse(), pos = (D.day === today() ? D.positions || [] : []);
  $('dc-note').textContent = D.day === today() ? `${P.length} payload${P.length === 1 ? '' : 's'} today` : 'waiting for the session';
  $('dc-k').innerHTML = `<div class="n50-k"><div><small>Setups scored</small><b>${C.setups || 0}</b><span>${C.wins || 0} won</span></div><div><small>Total result</small><b class="${(C.r_total || 0) >= 0 ? 'up' : 'down'}">${(C.r_total || 0) >= 0 ? '+' : ''}${C.r_total || 0} R</b><span>1 R = the risk to the stop</span></div>` +
    `<div><small>Losing-streak cap</small><b class="${(D.risk || {}).halted ? 'down' : ''}">${(D.risk || {}).streak_used_pct ?? 0}% of 10%</b><span>${(D.risk || {}).halted ? 'HALTED for today' : `risk ${(D.risk || {}).risk_per_trade_pct ?? '—'}% a trade · 95% worst streak ${(D.risk || {}).streak_p95 ?? '—'} losses (1,000 sequences)`}</span></div><div><small>Session map calibration</small><b>${C.mc_days ? Math.round(100 * C.mc_inside_10_90 / C.mc_days) + '%' : '—'}</b><span>closes inside the 10-90% band (80% = honest) · ${C.mc_days || 0} days</span></div><div><small>Pre-market forecast</small><b>${C.pm_days ? Math.round(100 * C.pm_dir_right / C.pm_days) + '%' : '—'}</b><span>direction right · ${C.pm_days || 0} days</span></div></div>`;
  const open = pos.filter((p) => p.status === 'open'), sig = (D.day === today() ? D.payloads || [] : []).filter((p) => p.schema && (p.type === 'setup' || p.type === 'breakout')).slice(-1)[0];
  const ticket = (p) => { const ss = p.strategy_structure || {}, M = p.pnl_milestone || {}, T = p.expected_target_exit || {}, L = p.downside_stop_loss || {}, B = p.breakevens_at_expiry || {};
    return `<div class="tk"><div class="tk-h"><span class="vb ${p.directional_bias === 'BULLISH' ? 'buyc' : 'buyp'}">${p.type.toUpperCase()} ${p.directional_bias}</span><b>${(ss.name || '').replace(/_/g, ' ')}</b><span class="bd ${ss.live_eligible ? 'good' : 'warn'}">${ss.status}</span><span class="mut">${p.time} · window ${(p.entry_window || []).join('–')}</span></div>` +
      `<table class="tk-l"><thead><tr><th>Action</th><th>Instrument</th><th>Expiry</th><th class="r">Qty</th><th class="r">Entry</th><th class="r">Cost</th></tr></thead><tbody>${(p.legs || []).map((l) => `<tr><td class="${l.action === 'BUY' ? 'up' : 'down'}">${l.action}</td><td>${l.instrument}</td><td>${l.expiry}</td><td class="r num">${l.qty}</td><td class="r num">${fnum(l.entry_price, 2)}</td><td class="r num">${inr(l.cost_rs)}</td></tr>`).join('')}</tbody></table>` +
      `<div class="tk-g">${[['Recommended lots', p.recommended_lots + (p.recommended_lots ? '' : ' (needs ' + inr(p.min_capital_one_lot_rs) + ')')], ['Total net debit', inr(p.total_net_debit_rs)], ['Target exit', `${T.structure_value} · NIFTY ${fnum(T.nifty_level)} · +${inr(T.gain_rs)}`], ['Stop loss', `${L.structure_value}${L.nifty_level ? ' · NIFTY ' + fnum(L.nifty_level) : ''} · −${inr(L.loss_rs)}`], ['Break-evens (expiry)', `${B.downside ? fnum(B.downside) : '—'} / ${B.upside ? fnum(B.upside) : '—'}`], ['Expectancy / lot', inr(p.expectancy_rs_per_lot)], ['Capital base', inr(p.capital_base_rs) + (p.capital_source ? ' · ' + p.capital_source : '')], ['Streak risk left', `${inr(p.streak_risk_remaining_rs)} (${p.risk_per_trade_pct}% a trade)`]].map(([a, b]) => `<div><small>${a}</small><b>${b}</b></div>`).join('')}</div>` +
      `<div class="tk-m"><div><i style="width:${Math.max(0, Math.min(100, M.progress_pct || 0))}%"></i></div><span>P&amp;L milestone: ${inr(M.cumulative_rs)} of ${inr(M.target_rs)} (${M.progress_pct}%) · next ${inr(M.next_milestone_rs)}${M.wins_like_this_to_target ? ' · ' + M.wins_like_this_to_target + ' wins like this to go' : ''}</span></div>` +
      `<div class="why">${(p.rationale || []).join(' ')} ${ss.evidence ? '· Evidence: ' + ss.evidence : ''}</div></div>`; };
  const skip = D.day === today() && D.last_skip ? `<details class="dcp"><summary><b class="mut">NO SIGNAL</b> ${D.last_skip.time} · ${D.last_skip.why}</summary><ul class="d-n">${(D.last_skip.rejected || []).map((r) => `<li><b>${r.structure.replace(/_/g, ' ')}</b>: ${r.reason}</li>`).join('')}</ul></details>` : '';
  $('dc').innerHTML = (sig ? ticket(sig) : '') + skip + (open.length ? open.map((p) => `<div class="mv"><span class="vb ${p.side > 0 ? 'buyc' : 'buyp'}">OPEN</span><span class="ins">${(p.name || '').replace(/_/g, ' ')} x${p.lots} · since ${p.opened}</span><div class="why">cost ${fnum(p.debit, 2)} · now ${p.value_now != null ? fnum(p.value_now, 2) : '—'} · target ${fnum(p.target_exit, 2)} · stop ${fnum(p.stop_exit, 2)}${p.pz ? ' (moved to cost at ' + p.pz + ')' : ''}</div></div>`).join('') : '') +
    (P.length ? P.slice(0, 6).map((p) => `<details class="dcp"${p === P[0] ? ' open' : ''}><summary><b class="${p.directional_bias === 'BULLISH' ? 'up' : p.directional_bias === 'BEARISH' ? 'down' : ''}">${p.type.replace('_', ' ').toUpperCase()}</b> ${p.time} · ${((p.strategy_structure || {}).name || p.strategy_structure || p.directional_bias || '').toString().replace(/_/g, ' ')} ${p.total_net_debit_rs != null ? '· debit ' + inr(p.total_net_debit_rs) + ' · ' + p.recommended_lots + ' lot(s)' : ''}</summary><pre>${JSON.stringify(p, null, 1).replace(/</g, '&lt;')}</pre><button class="btn" data-copy="${encodeURIComponent(JSON.stringify(p))}">Copy JSON</button></details>`).join('')
      : '<div class="empty">No setup yet. A setup needs your rule saying the same side (09:45–14:45, not on expiry day), plus the live call and 3 of 4 agreeing layers (1,000 paths, 15-minute trend, order flow, news), a breakout, or a price-confirmed event.</div>');
  $('dc').querySelectorAll('[data-copy]').forEach((b) => (b.onclick = () => { try { navigator.clipboard.writeText(decodeURIComponent(b.dataset.copy)); b.textContent = 'Copied'; } catch (e) {} }));
}
function mcDraw() {
  const box = $('mc'); if (!box || $('t-fno').hidden) return; const D = DCS || {}, M = D.day === today() ? D.mc : null, PM = D.day === today() ? D.pm : null;
  let html = '';
  if (PM) html += `<div class="mv"><span class="vb ${PM.directional_bias === 'BULLISH' ? 'buyc' : PM.directional_bias === 'BEARISH' ? 'buyp' : 'wait'}">PRE-MARKET ${PM.directional_bias}</span><span class="ins">gap ${PM.expected_gap_pts >= 0 ? '+' : ''}${PM.expected_gap_pts} pts (${pc(PM.expected_gap_pct)})${PM.extreme_gap ? ' · EXTREME GAP' : ''}</span><div class="rw"><div><small>First 10 minutes</small><b>${fnum(PM.first_10min_range[0])} – ${fnum(PM.first_10min_range[1])}</b></div><div><small>Made at</small><b>${PM.made_at}</b></div><div><small>Actual</small><b>${D.pm_scored ? (D.pm_scored.actual_pts >= 0 ? '+' : '') + D.pm_scored.actual_pts + ' pts' + (D.pm_scored.in_range ? ' ✓' : ' ✗') : '—'}</b></div><div><small>Entry window</small><b style="font-size:11.5px">${PM.entry_window}</b></div></div><div class="why">${PM.note}</div></div>`;
  if (M) {
    const H = M.hist || { counts: [] }, mx = Math.max(1, ...H.counts), n = H.counts.length, xv = (i) => H.from + H.step * (i + 0.5);
    const seg = (cls, p, txt) => `<div class="${cls}" style="flex:${Math.max(p, 0.07)}" title="${Math.round(p * 100)}% ${txt}"><b>${Math.round(p * 100)}%</b>${p >= 0.18 ? ' ' + txt : ''}</div>`;
    html += `<div class="mc-p">${seg('dn', M.p_break_down, 'close below ' + fnum(M.day_low))}${seg('in', M.p_inside, "inside today's range")}${seg('up', M.p_break_up, 'close above ' + fnum(M.day_high))}</div>` +
      `<svg class="mc-h" viewBox="0 0 100 40" preserveAspectRatio="none">${H.counts.map((c, i) => { const v = xv(i); return `<rect x="${i * 100 / n}" y="${40 - c / mx * 36}" width="${100 / n * 0.85}" height="${c / mx * 36}" fill="${v > M.day_high ? '#2de3a5' : v < M.day_low ? '#ff5f75' : '#4f8cff'}" opacity=".8"/>`; }).join('')}` +
      `<line x1="${(M.spot - H.from) / (H.step * n) * 100}" x2="${(M.spot - H.from) / (H.step * n) * 100}" y1="0" y2="40" stroke="#fff" stroke-width=".4"/></svg>` +
      `<div class="bm-ax"><span>${fnum(H.from)}</span><span>closing level of each of the 1,000 paths · white line: NIFTY now ${fnum(M.spot, 1)}</span><span>${fnum(H.from + H.step * n)}</span></div>` +
      `<div class="mc-k"><span>Median close <b>${fnum(M.p50)}</b></span><span>50% band <b>${fnum(M.p25)} – ${fnum(M.p75)}</b></span><span>80% band <b>${fnum(M.p10)} – ${fnum(M.p90)}</b></span><span>Expected range left <b>±${fnum(M.exp_range / 2)}</b></span><span>Drift <b>${M.drift_pts >= 0 ? '+' : ''}${M.drift_pts} pts</b> (${Object.entries(M.drift_parts || {}).map(([k, v]) => `${k} ${v >= 0 ? '+' : ''}${v}`).join(', ') || 'no lean'})</span><span>ATR(15m) <b>${M.atr15}</b> · IV <b>${M.iv}%</b>${M.flow != null ? ` · order flow <b>${M.flow > 0 ? '+' : ''}${M.flow}</b>` : ''}</span></div>` +
      `<div class="why">${D.mc_scored ? `Today's 10:00 map: close ${fnum(D.mc_scored.close)} ${D.mc_scored.inside_10_90 ? 'landed inside' : 'fell outside'} its 80% band. ` : ''}Simulated, not foreseen: the paths spread by the options' own volatility and lean only as far as the tested layers justify. Calibration is scored daily in the Decision feed (Overview).</div>`;
  }
  $('mc-note').textContent = M ? `updated ${M.at} · ${M.minutes_left} minutes left` : PM ? 'pre-market' : 'runs in market hours';
  box.innerHTML = html || '<div class="empty">The session map runs from 09:15; the pre-market forecast from 07:30.</div>';
}
setInterval(() => { if (!$('t-fno').hidden) mcDraw(); }, 10000);

/* ---------------- Primary NIFTY chart: zones, EPM envelope, breakout path, entry window, exits ---------------- */
function pmcDraw() {
  const cv = $('pmc-cv'); if (!cv || $('t-fno').hidden) return;
  const W = cv.clientWidth, H = cv.clientHeight, dpr = window.devicePixelRatio || 1; if (!W) return;
  if (cv.width !== Math.round(W * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  const cs = candles(), dOf = (c) => new Date((c[0] + 19800) * 1000).toISOString().slice(0, 10), last = cs.length ? dOf(cs[cs.length - 1]) : '';
  const day = cs.filter((c) => dOf(c) === last), S0 = spot(); if (!day.length || !S0) { g.fillStyle = '#8ea3c4'; g.font = '13px Inter,sans-serif'; g.fillText('Waiting for NIFTY prices…', 14, H / 2); return; }
  const D = (DCS && DCS.day === today()) ? DCS : {}, Z = D.zones || null, M = D.mc || null, iv = (OC && OC.epm && OC.epm.atm_iv) || 13, live = open_();
  const now = live ? hm() : 930, left = Math.max(0, 930 - now), sig = Z ? Z.session_sigma : S0 * iv / 100 * Math.sqrt(Math.max(left, 1) / 375 / 252);
  const prev = Z ? Z.prev_close : (day[0][1]), sdd = Z ? Z.day_sigma : prev * iv / 100 * Math.sqrt(1 / 252);
  const res = Z ? Z.resistance : [prev + 0.8 * sdd, prev + 1.2 * sdd], sup = Z ? Z.support : [prev - 1.2 * sdd, prev - 0.8 * sdd];
  const pos = ((D.positions || []).filter((p) => p.status === 'open')[0]) || null, pay = pos ? (D.payloads || []).find((p) => p.id === pos.id) : (D.payloads || []).filter((p) => p.type === 'breakout' || p.type === 'setup').slice(-1)[0];
  let lo = Math.min(...day.map((c) => c[3]), sup[0], S0 - 2 * sig), hi = Math.max(...day.map((c) => c[2]), res[1], S0 + 2 * sig); const pad = (hi - lo) * 0.05; lo -= pad; hi += pad;
  const t0 = 555, t1 = 930, x = (m) => 8 + (W - 70) * (m - t0) / (t1 - t0), y = (v) => H - 22 - (v - lo) / (hi - lo) * (H - 40), mOf = (c) => Math.floor(((c[0] + 19800) % 86400) / 60);
  g.strokeStyle = 'rgba(79,140,255,.07)'; for (let k = 0; k < 6; k++) { g.beginPath(); g.moveTo(0, 18 + k * (H - 40) / 5); g.lineTo(W, 18 + k * (H - 40) / 5); g.stroke(); }
  const zone = (a, b, col, txt) => { g.fillStyle = col; g.fillRect(0, y(b), W, y(a) - y(b)); g.fillStyle = '#cbd6ea'; g.font = '600 10.5px Inter,sans-serif'; g.fillText(txt, 10, y(b) + 12); };
  zone(res[0], res[1], 'rgba(255,95,117,.13)', `RESISTANCE ZONE ${fnum(res[0])}–${fnum(res[1])} (EPM)`);
  zone(sup[0], sup[1], 'rgba(45,227,165,.13)', `SUPPORT FLOOR ${fnum(sup[0])}–${fnum(sup[1])} (EPM)`);
  const wall = (v, col, txt) => { if (!v || v < lo || v > hi) return; g.setLineDash([6, 4]); g.strokeStyle = col; g.beginPath(); g.moveTo(0, y(v)); g.lineTo(W - 62, y(v)); g.stroke(); g.setLineDash([]); g.fillStyle = col; g.font = '10px Inter,sans-serif'; g.fillText(txt, W - 200, y(v) - 3); };
  if (Z) { wall(Z.call_wall, 'rgba(255,143,163,.8)', `call wall ${fnum(Z.call_wall)}`); wall(Z.put_wall, 'rgba(95,240,185,.8)', `put wall ${fnum(Z.put_wall)}`); }
  g.setLineDash([2, 4]); g.strokeStyle = 'rgba(200,215,240,.35)'; g.beginPath(); g.moveTo(0, y(prev)); g.lineTo(W - 62, y(prev)); g.stroke(); g.setLineDash([]);
  if (left > 0) {                                                                  // expected-move envelope from now to 15:30
    [[2, 'rgba(255,207,90,.08)'], [1, 'rgba(255,207,90,.16)']].forEach(([n, col]) => { g.fillStyle = col; g.beginPath(); g.moveTo(x(now), y(S0)); for (let m = now; m <= t1; m += 5) g.lineTo(x(m), y(S0 + n * sig * Math.sqrt((m - now) / left))); for (let m = t1; m >= now; m -= 5) g.lineTo(x(m), y(S0 - n * sig * Math.sqrt((m - now) / left))); g.closePath(); g.fill(); });
    if (M) { g.setLineDash([5, 5]); g.strokeStyle = '#ffcf5a'; g.beginPath(); g.moveTo(x(now), y(S0)); g.lineTo(x(t1), y(M.p50)); g.stroke(); g.setLineDash([]); g.fillStyle = '#ffcf5a'; g.font = '700 11px JetBrains Mono,monospace'; g.fillText('median ' + fnum(M.p50), x(t1) - 92, y(M.p50) - 6); }
  }
  // price: 1-minute candles as a line with high-low ticks
  g.strokeStyle = 'rgba(156,194,255,.35)'; day.forEach((c) => { const xx = x(mOf(c) + 1); g.beginPath(); g.moveTo(xx, y(c[2])); g.lineTo(xx, y(c[3])); g.stroke(); });
  g.strokeStyle = '#4f8cff'; g.lineWidth = 1.8; g.beginPath(); day.forEach((c, i) => (i ? g.lineTo(x(mOf(c) + 1), y(c[4])) : g.moveTo(x(mOf(c) + 1), y(c[4])))); if (live) g.lineTo(x(now), y(S0)); g.stroke(); g.lineWidth = 1;
  g.fillStyle = '#fff'; g.beginPath(); g.arc(x(now), y(S0), 3.5, 0, 2 * Math.PI); g.fill();
  if (pay && pay.projected_path) {                                                // breakout / setup: projected path, entry window, exits
    const U = pay.underlying || {}, tm = (h) => +h.slice(0, 2) * 60 + +h.slice(3, 5), e0 = tm(pay.entry_window[0]), e1 = tm(pay.entry_window[1]);
    g.fillStyle = 'rgba(255,207,90,.12)'; g.fillRect(x(e0), 18, x(e1) - x(e0), H - 40); g.fillStyle = '#ffd27a'; g.font = '700 10px Inter,sans-serif'; g.fillText('ENTRY WINDOW', x(e0) + 3, 30);
    const col = pay.directional_bias === 'BULLISH' ? '#5ff0b9' : '#ff8fa3'; g.save(); g.shadowColor = col; g.shadowBlur = 12; g.strokeStyle = col; g.lineWidth = 2.4; g.beginPath(); g.moveTo(x(tm(pay.time)), y(U.entry));
    pay.projected_path.forEach(([h, v]) => g.lineTo(x(tm(h)), y(v))); g.stroke(); g.restore();
    [[U.expected_move_target, '#5ff0b9', 'TARGET (expected move) '], [pos ? pos.stop : U.stop_loss, '#ff5f75', pos && pos.pz ? 'STOP at entry (profit zone) ' : 'STOP (half the adverse move) ']].forEach(([v, c, txt]) => { if (v == null) return; g.strokeStyle = c; g.beginPath(); g.moveTo(x(tm(pay.time)), y(v)); g.lineTo(W - 62, y(v)); g.stroke(); g.fillStyle = c; g.font = '700 10.5px JetBrains Mono,monospace'; g.fillText(txt + fnum(v), Math.max(10, x(tm(pay.time)) + 4), y(v) - 4); });
  }
  g.fillStyle = '#8ea3c4'; g.font = '11px JetBrains Mono,monospace'; [hi - pad, (hi + lo) / 2, lo + pad].forEach((v) => g.fillText(fnum(v), W - 56, y(v) + 4)); ['09:15', '11:00', '13:00', '15:30'].forEach((h) => { const m = +h.slice(0, 2) * 60 + +h.slice(3); g.fillText(h, x(m) - 14, H - 6); });
  $('pmc-note').textContent = `NIFTY ${fnum(S0, 1)} · expected move left ±${fnum(sig)} · ${pay ? (pay.type === 'breakout' ? 'BREAKOUT ' : 'SETUP ') + pay.directional_bias + ' at ' + pay.time : 'no setup'}${D.risk && D.risk.halted ? ' · HALTED: losing-streak cap reached' : ''}`;
  if (!$('pmc-leg').childElementCount) $('pmc-leg').replaceChildren(...[['rgba(255,95,117,.6)', 'resistance zone (EPM)'], ['rgba(45,227,165,.6)', 'support floor (EPM)'], ['rgba(255,207,90,.5)', 'expected-move envelope (1 and 2 sigma) to 15:30'], ['#ffcf5a', 'median of 1,000 paths'], ['#5ff0b9', 'projected breakout path, target'], ['#ff5f75', 'stop (half the adverse move)'], ['rgba(255,207,90,.3)', 'entry window']].map(([c, t]) => { const s_ = E('span', ''); const i = E('i', ''); i.style.background = c; s_.append(i, document.createTextNode(t)); return s_; }));
}
setInterval(() => { if (!$('t-fno').hidden) pmcDraw(); }, 3000);

/* ---------------- NIFTY 50 pro chart (TradingView Lightweight Charts): candles, volume, EMA crossovers, zones, breakouts, traps, entries/exits ---------------- */
const PRO = { tf: 5, chart: null, s: {}, lines: [], lib: null, sig: '' };
function proLib() { if (window.LightweightCharts) return Promise.resolve(); if (PRO.lib) return PRO.lib; PRO.lib = new Promise((res, rej) => { const x = document.createElement('script'); x.src = 'https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js'; x.onload = res; x.onerror = rej; document.head.appendChild(x); }); return PRO.lib; }
function proBars(tf) {
  const cs = candles(), dOf = (c) => new Date((c[0] + 19800) * 1000).toISOString().slice(0, 10), last = cs.length ? dOf(cs[cs.length - 1]) : '', day = cs.filter((c) => dOf(c) === last);
  const pm = N50 && N50.volume && N50.volume.per_min || {}, hhmm = (e) => new Date((e + 19800) * 1000).toISOString().slice(11, 16), out = [];
  day.forEach((c) => { const m = Math.floor(((c[0] + 19800) % 86400) / 60), k = Math.floor((m - 555) / tf), t = c[0] - ((m - 555) % tf) * 60 + 19800, v = pm[hhmm(c[0])] || 0, b = out[out.length - 1];
    if (!b || b.k !== k) out.push({ k, time: t, open: c[1], high: c[2], low: c[3], close: c[4], v }); else { b.high = Math.max(b.high, c[2]); b.low = Math.min(b.low, c[3]); b.close = c[4]; b.v += v; } });
  return { bars: out, day, date: last };
}
function emaS(xs, n) { const k = 2 / (n + 1); let e = null; return xs.map((x) => (e = e == null ? x : e + k * (x - e))); }
function proTraps(day) {
  /* the day's high (low) broken by a 1-minute close, then a close back inside within 5 minutes: chasers trapped (tested: a coin flip after, so: don't chase) */
  const out = []; let hi = day.length ? day[0][4] : 0, lo = hi, cool = -99;
  for (let i = 1; i < day.length; i++) { const c = day[i][4], hb = hi, lb = lo; hi = Math.max(hi, c); lo = Math.min(lo, c); if (i - cool < 15) continue;
    for (const [side, lvl, broke] of [[1, hb, c > hb * 1.0003], [-1, lb, c < lb * 0.9997]]) { if (!broke) continue; const j = day.slice(i + 1, i + 6).findIndex((x) => side * (x[4] - lvl) < 0); if (j >= 0) { out.push({ time: day[i + 1 + j][0], side, lvl }); cool = i; } } }
  return out;
}
async function proDraw(force) {
  const box = $('pro-box'); if (!box || $('t-fno').hidden) return;
  try { await proLib(); } catch (e) { box.innerHTML = '<div class="empty">Could not load the chart library.</div>'; return; }
  const L = window.LightweightCharts, { bars, day } = proBars(PRO.tf); if (!bars.length) { box.innerHTML = '<div class="empty">Waiting for NIFTY candles</div>'; return; }
  if (!PRO.chart) {
    box.innerHTML = '';
    PRO.chart = L.createChart(box, { autoSize: true, layout: { background: { color: '#050c19' }, textColor: '#8ea3c4', fontFamily: 'JetBrains Mono, monospace' },
      grid: { vertLines: { color: 'rgba(79,140,255,.06)' }, horzLines: { color: 'rgba(79,140,255,.06)' } }, rightPriceScale: { borderColor: '#1d2f52' },
      timeScale: { borderColor: '#1d2f52', timeVisible: true, secondsVisible: false, rightOffset: 12 }, crosshair: { mode: 0 } });
    PRO.s.c = PRO.chart.addCandlestickSeries({ upColor: '#2de3a5', downColor: '#ff5f75', borderVisible: false, wickUpColor: '#2de3a5', wickDownColor: '#ff5f75' });
    PRO.s.v = PRO.chart.addHistogramSeries({ priceScaleId: 'vol', priceFormat: { type: 'volume' }, priceLineVisible: false, lastValueVisible: false });
    PRO.chart.priceScale('vol').applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
    PRO.s.e9 = PRO.chart.addLineSeries({ color: '#ffcf5a', lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false });
    PRO.s.e21 = PRO.chart.addLineSeries({ color: '#a78bfa', lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false });
    PRO.s.path = PRO.chart.addLineSeries({ color: '#5ff0b9', lineWidth: 2, lineStyle: 2, priceLineVisible: false, lastValueVisible: false });
  }
  const closes = bars.map((b) => b.close), e9 = emaS(closes, 9), e21 = emaS(closes, 21), vs = bars.map((b) => b.v), haveV = vs.some((x) => x > 0);
  PRO.s.c.setData(bars.map(({ time, open, high, low, close }) => ({ time, open, high, low, close })));
  PRO.s.v.setData(bars.map((b, i) => { const avg = vs.slice(Math.max(0, i - 20), i).reduce((a, x) => a + x, 0) / Math.max(1, Math.min(20, i)), strong = i > 5 && b.v > 1.5 * avg;
    return { time: b.time, value: b.v || 0, color: b.close >= b.open ? (strong ? 'rgba(45,227,165,.85)' : 'rgba(45,227,165,.35)') : (strong ? 'rgba(255,95,117,.85)' : 'rgba(255,95,117,.35)') }; }));
  PRO.s.e9.setData(bars.map((b, i) => ({ time: b.time, value: e9[i] }))); PRO.s.e21.setData(bars.map((b, i) => ({ time: b.time, value: e21[i] })));
  const mk = [];
  for (let i = 1; i < bars.length; i++) { if (e9[i - 1] <= e21[i - 1] && e9[i] > e21[i]) mk.push({ time: bars[i].time, position: 'belowBar', color: '#ffcf5a', shape: 'arrowUp', text: 'EMA 9/21 ↑' }); if (e9[i - 1] >= e21[i - 1] && e9[i] < e21[i]) mk.push({ time: bars[i].time, position: 'aboveBar', color: '#a78bfa', shape: 'arrowDown', text: 'EMA 9/21 ↓' }); }
  const traps = proTraps(day), toBar = (ep) => { const t = ep + 19800; let b = bars[0].time; bars.forEach((x) => { if (x.time <= t) b = x.time; }); return b; };
  traps.forEach((tp) => mk.push({ time: toBar(tp.time), position: tp.side > 0 ? 'aboveBar' : 'belowBar', color: '#ff8fa3', shape: 'circle', text: tp.side > 0 ? 'Bull trap' : 'Bear trap' }));
  const d = today();
  const at = (hhmm) => { const m = +hhmm.slice(0, 2) * 60 + +hhmm.slice(3, 5); let b = null; bars.forEach((x) => { const xm = Math.floor((x.time % 86400) / 60); if (xm <= m) b = x.time; }); return b; };
  (S.trades || []).filter((t) => t.desk === 'FNO' && t.day === d && t.opened).forEach((t) => { const legs = (t.legs || []).map((l) => `${l.side === 'S' ? 'S' : 'B'} ${fnum(l.strike)}${l.kind}`).join('+'); const a = at(t.opened); if (a) mk.push({ time: a, position: 'belowBar', color: '#4f8cff', shape: 'arrowUp', text: 'Desk ' + legs });
    if (t.closed && (t.status === 'WIN' || t.status === 'LOSS')) { const b_ = at(t.closed); if (b_) mk.push({ time: b_, position: 'aboveBar', color: t.status === 'WIN' ? '#2de3a5' : '#ff5f75', shape: 'square', text: 'Exit ' + sg(Math.round(+t.pnl_rs || 0)) }); } });
  const D = (DCS && DCS.day === d) ? DCS : {};
  (D.positions || []).forEach((p) => { const a = at(p.opened); if (a) mk.push({ time: a, position: 'belowBar', color: '#ffd27a', shape: 'arrowUp', text: 'Agent ' + String(p.name || '').replace(/_/g, ' ') });
    if (p.exit_time) { const b_ = at(p.exit_time); if (b_) mk.push({ time: b_, position: 'aboveBar', color: (p.r || 0) > 0 ? '#2de3a5' : '#ff5f75', shape: 'square', text: `Agent exit ${p.r}R` }); } });
  mk.sort((a, b) => a.time - b.time); PRO.s.c.setMarkers(mk);
  PRO.lines.forEach((l) => { try { PRO.s.c.removePriceLine(l); } catch (e) {} }); PRO.lines = [];
  const line = (price, color, title, style) => { if (price == null || !isFinite(price)) return; PRO.lines.push(PRO.s.c.createPriceLine({ price, color, lineWidth: 1, lineStyle: style == null ? 2 : style, axisLabelVisible: true, title })); };
  const Z = D.zones, W = walls(), hiD = Math.max(...day.map((c) => c[2])), loD = Math.min(...day.map((c) => c[3]));
  if (Z) { line(Z.resistance[0], 'rgba(255,95,117,.6)', 'resistance zone'); line(Z.resistance[1], '#ff5f75', 'breakout above', 0); line(Z.support[1], 'rgba(45,227,165,.6)', 'support zone'); line(Z.support[0], '#2de3a5', 'breakdown below', 0); line(Z.prev_close, 'rgba(200,215,240,.5)', 'prev close', 3); }
  if (W) { line(W.res, 'rgba(255,143,163,.9)', 'call wall', 1); line(W.sup, 'rgba(95,240,185,.9)', 'put wall', 1); }
  line(hiD, 'rgba(156,194,255,.6)', 'day high', 3); line(loD, 'rgba(156,194,255,.6)', 'day low', 3);
  const pos = (D.positions || []).find((p) => p.status === 'open'), pay = pos ? (D.payloads || []).find((p) => p.id === pos.id) : null;
  if (pay && pay.underlying) { line(pay.underlying.expected_move_target, '#5ff0b9', 'agent target', 0); line(pay.underlying.stop_loss, '#ff5f75', 'agent stop', 0); }
  const P = pay && pay.projected_path ? pay.projected_path.map(([h, v]) => { const m = +h.slice(0, 2) * 60 + +h.slice(3, 5); return { time: bars[0].time - (Math.floor((bars[0].time % 86400) / 60) - m) * 60, value: v }; }).filter((x) => x.time > bars[bars.length - 1].time) : [];
  PRO.s.path.setData(P.length ? [{ time: bars[bars.length - 1].time, value: bars[bars.length - 1].close }, ...P] : []);
  if (force) PRO.chart.timeScale().fitContent();
  $('pro-leg').textContent = `candles: NIFTY ${PRO.tf}-minute · volume: NIFTY future (bright = 1.5x the recent average) · yellow EMA 9 · purple EMA 21 · ● traps · ▲ entries · ■ exits${haveV ? '' : ' · volume appears in market hours'}`;
  $('pro-note').textContent = `${bars.length} candles · updated ${new Date().toTimeString().slice(0, 5)}`;
  proSit(bars, e9, e21, traps, hiD, loD);
}
function proSit(bars, e9, e21, traps, hiD, loD) {
  const n = bars.length - 1, c = bars[n].close, trend = e9[n] > e21[n] && c > e21[n] ? 'up' : e9[n] < e21[n] && c < e21[n] ? 'down' : 'range';
  const D = (DCS && DCS.day === today()) ? DCS : {}, M = D.mc, IR = OC && OC.iv_rank, cz = (S.macro || {}).day === today() ? (S.macro || {}).caution : null, Z = D.zones;
  const vs = bars.map((b) => b.v), avg = vs.slice(Math.max(0, n - 20), n).reduce((a, x) => a + x, 0) / Math.max(1, Math.min(20, n)), rv = avg ? vs[n] / avg : null;
  const lastTrap = traps[traps.length - 1], sig = (D.payloads || []).filter((p) => p.schema && (p.type === 'setup' || p.type === 'breakout')).slice(-1)[0];
  let fit, why;
  if (cz && cz.level === 'HIGH') { fit = 'No calls. Puts only through a hedged structure the agent prices positive'; why = 'A shock is building against Indian shares (CAUTION).'; }
  else if (trend === 'range') { fit = 'Stand aside: no directional buys'; why = `EMA 9 and 21 are tangled: a range. Range days eat option buyers (a 09:20-15:15 straddle had profit factor 0.65; one-side buys lose to time decay). Wait for a close beyond ${Z ? fnum(Z.resistance[1]) + ' / ' + fnum(Z.support[0]) : 'the EPM zone'}.`; }
  else if (IR && IR.label === 'expensive') { fit = `Trend ${trend}, but options are expensive: only a hedged ${trend === 'up' ? 'call' : 'put'} buy if the agent's expectancy is positive`; why = `ATM IV is higher than on ${Math.round(IR.pct)}% of the last ${IR.sessions} sessions: the move must be bigger to pay.`; }
  else { fit = `Hedged ${trend === 'up' ? 'call' : 'put'} buy (with an opposite protective buy), entries on pullbacks to EMA 21, not on breakouts`; why = `Trend ${trend}: EMA 9 ${trend === 'up' ? 'above' : 'below'} EMA 21 with price on the same side${IR ? `; IV ${IR.label}` : ''}.`; }
  const cards = [['Trend', trend === 'up' ? '▲ Up' : trend === 'down' ? '▼ Down' : '◆ Range', trend === 'up' ? 'up' : trend === 'down' ? 'down' : ''], ['Volume now', rv ? rv.toFixed(1) + 'x recent' : '—', rv && rv > 1.5 ? 'up' : ''],
    ['Options', IR ? `${IR.label} (IV ${IR.iv}%)` : '—', ''], ['Close beyond range', M ? `▲${Math.round(M.p_break_up * 100)}% · ▼${Math.round(M.p_break_down * 100)}%` : '—', ''], ['Day range', `${fnum(loD)} – ${fnum(hiD)}`, '']];
  $('pro-sit').innerHTML = `<div class="n50-k">${cards.map(([a, b, cl_]) => `<div><small>${a}</small><b class="${cl_}">${b}</b></div>`).join('')}</div>` +
    `<div class="mv"><span class="vb ${trend === 'up' && !(cz && cz.level === 'HIGH') ? 'buyc' : trend === 'down' || (cz && cz.level === 'HIGH') ? 'buyp' : 'wait'}">BEST FIT NOW</span><span class="ins">${fit}</span><div class="why">${why} ${sig ? `Latest agent signal ${sig.time}: ${(sig.strategy_structure || {}).name || ''} (${(sig.strategy_structure || {}).status || ''}).` : D.last_skip ? `Agent at ${D.last_skip.time}: ${D.last_skip.why}.` : ''}</div></div>` +
    (lastTrap ? `<div class="n50-warn">⚠ ${lastTrap.side > 0 ? 'Bull' : 'Bear'} trap at ${new Date((lastTrap.time + 19800) * 1000).toISOString().slice(11, 16)}: NIFTY broke the day's ${lastTrap.side > 0 ? 'high' : 'low'} ${fnum(lastTrap.lvl)} and snapped back. ${lastTrap.side > 0 ? 'Buyers' : 'Sellers'} who chased are trapped. Tested on 2 years: after a trap, and after a breakout that held, the next hour was a coin flip, so the rule is simple: do not chase breaks of the day's high or low.</div>` : '') +
    `<div class="why">Tested context: EMA crossovers on 60-minute candles made the lab's best strategies (EMA 13/34: profit factor 1.84, but they depend on a few big trades); on 1-5 minute candles crossovers alone lose to costs. Volume did not tell real moves from fake ones (a 15-minute push carried on 46% of the time on heavy volume).</div>`;
}
document.addEventListener('click', (ev) => { const b = ev.target.closest('#pro-tf button'); if (!b) return; PRO.tf = +b.dataset.tf; document.querySelectorAll('#pro-tf button').forEach((x) => x.classList.toggle('on', x === b)); proDraw(true); });
setInterval(() => { if (!$('t-fno').hidden) proDraw(false); }, 15000);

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
async function msLoad() { if (!MS) [MS, MR] = await Promise.all([jfetch(RAWM + 'masters.json'), jfetch(RAWQ + 'masters.json')]); if (!FLW) FLW = await jfetch(RAWQ + 'flows.json'); drawMasters(); }
function drawMasters() {
  if (!MS || $('t-masters').hidden) return;
  $('ms-note').textContent = 'public record and our own tests on real option prices · updated ' + (MS.updated || '');
  $('ms-market').innerHTML = `<div class="big">91%</div><div><b style="font-size:15px">${MS.market.headline}</b><div style="font-size:12.5px;color:#cbd6ea;margin-top:4px">${MS.market.facts.join(' ')}</div></div>`;
  const RT = MS.retail, FR = (FLW && FLW.results) || {};
  $('ms-retail').innerHTML = RT ? `<h3 class="co-h">${RT.headline}</h3><div class="ms-note2">${RT.note}</div><div class="ms-rgrid">` + RT.plays.map((p) => { const r = FR[p.key] || {}, a = FR[p.alt] || {};
    return `<div class="mr"><div class="mr-h"><span class="bd ${p.badge}">${p.verdict}</span><b>${p.name}</b></div><div class="mr-k"><div><small>Profit factor</small><b class="${(r.profit_factor || 0) >= 1 ? 'up' : 'down'}">${r.profit_factor ?? '—'}</b></div><div><small>Won</small><b>${r.win_rate ?? '—'}%</b></div><div><small>Net, ${r.trades ?? '—'} trades</small><b class="${(r.net_rs || 0) >= 0 ? 'up' : 'down'}">${r.net_rs != null ? sg(r.net_rs) : '—'}</b></div><div><small>Avg win / loss</small><b>${r.avg_win_rs != null ? inr(r.avg_win_rs) + ' / ' + inr(r.avg_loss_rs) : '—'}</b></div></div>` +
      `<p>${p.why}</p>${a.trades ? `<p class="mr-alt">Variant (${p.alt.split('|').slice(1).join(', ').replace('~100', 'premium under Rs 100').replace('atm', 'at the money').replace('09:45c', '09:45 confirmed')}): profit factor ${a.profit_factor}, ${sg(a.net_rs)}.</p>` : ''}</div>`; }).join('') + '</div><h3 class="co-h">The styles the big names are known for</h3>' : '';
  const R = (MR && MR.results) || {}, T = MS.tests || {}, mx = Math.max(1, ...Object.values(R).map((x) => Math.abs(x.net_rs || 0)));
  $('ms-tests').innerHTML = '<div style="font-size:12px;color:var(--mut)">Each style tested on ' + ((MR && MR.period) || 'real NIFTY option prices') + ', 1 lot, after all costs:</div>' + Object.entries(T).map(([k, t]) => { const r = R[k] || {}, w = Math.abs(r.net_rs || 0) / mx * 50, pos = (r.net_rs || 0) >= 0;
    return `<div class="mt"><span>${t.name}</span><div class="bar"><i style="left:${pos ? 50 : 50 - w}%;width:${w}%;background:${pos ? '#2de3a5' : '#ff5f75'}"></i></div><b class="${pos ? 'up' : 'down'}">${r.net_rs != null ? sg(r.net_rs) : '—'}<br><span style="font-size:10.5px;color:var(--mut)">PF ${r.profit_factor ?? '—'} · ${r.win_rate ?? '—'}% won</span></b></div>`; }).join('');
  $('ms-grid').innerHTML = MS.traders.map((t) => { const r = R[t.tested] || {}, tn = (T[t.tested] || {}).name || '';
    return `<div class="mc"><h4>${t.name}</h4><div style="font-size:11.5px;color:var(--mut)">${t.type}</div><span class="bd ${t.badge}">${t.verdict}</span><p><b>Claimed:</b> ${t.claimed}</p><p><b>Record:</b> ${t.record}</p><p><b>Style:</b> ${t.style}</p><p><b>Profit came from:</b> ${t.drivers_profit}</p><p><b>Losses came from:</b> ${t.drivers_loss}</p>` +
      (r.trades ? `<p><b>Style tested:</b> ${tn}: PF ${r.profit_factor}, ${r.win_rate}% won, ${sg(r.net_rs)} over ${r.trades} trades.</p>` : '') + `<div class="src">${(t.sources || []).map((u) => { let h = 'source'; try { h = new URL(u).hostname.replace(/^www\./, ''); } catch (e) {} return `<a href="${u}" target="_blank" rel="noopener">${h}</a>`; }).join('')}</div></div>`; }).join('');
  $('ms-lessons').innerHTML = MS.lessons.map((l) => `<div class="ml"><span>${l.kind === 'good' ? '✅' : '⛔'}</span><div><b>${l.from}:</b> ${l.lesson}<div class="rl">Our rule: ${l.rule}</div></div></div>`).join('');
}

/* ---------------- Autonomous lab: strategies replayed on NIFTY ---------------- */
const LAB = { D: null, i: 0, timer: 0, specs: [], loading: false, raf: 0, anim: null };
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
function labRotate() { clearInterval(LAB.timer); LAB.timer = setInterval(() => { if ($('t-bt').hidden) { clearInterval(LAB.timer); return; } LAB.i = (LAB.i + 1) % LAB.specs.length; labDraw(); }, 12000); }
function labPlain(sp) {
  /* the strategy in plain words: what makes it buy or sell, and how it gets out */
  const e = sp.entry || {}, x = sp.exits || {}, tf = sp.tf || 60, f = sp.family;
  const T = { ema_cross: [`Moving-average crossover, ${tf}-minute candles`, `BUY when the ${e.fast}-candle average (yellow line) crosses above the ${e.slow}-candle average (purple line); SELL short when it crosses below.`],
    st_flip: [`Supertrend (${e.n}, ${e.m}), ${tf}-minute candles`, 'BUY when the Supertrend line (purple) flips below the price; SELL short when it flips above.'],
    macd_cross: [`MACD crossover, ${tf}-minute candles`, 'BUY when MACD (the 12 vs 26 average gap) crosses above its signal line; SELL short when it crosses below.'],
    rsi_revert: [`RSI ${e.n} bounce, ${tf}-minute candles`, `BUY when RSI climbs back above ${e.lo} (oversold); SELL short when it falls back below ${100 - e.lo}.`],
    rsi_momo: [`RSI ${e.n} momentum, ${tf}-minute candles`, `BUY when RSI rises above ${50 + e.t}; SELL short when it falls below ${50 - e.t}.`],
    vwap_cross: [`VWAP cross, ${tf}-minute candles`, 'BUY when NIFTY closes above the day\'s average traded price (VWAP); SELL short when it closes below.'],
    bb_break: [`Bollinger breakout, ${tf}-minute candles`, `BUY on a close above the upper band (${e.k} standard deviations); SELL short below the lower band.`],
    orb: [`Opening-range breakout (${e.m} min)`, `BUY when NIFTY breaks above the first ${e.m} minutes' high; SELL short below its low.`],
    pdhl: ['Yesterday\'s high/low breakout', 'BUY above yesterday\'s high; SELL short below yesterday\'s low.'],
    first5: ['First-5-minute breakout', 'BUY above the first 5 minutes\' high; SELL short below their low.'] }[f] || [sp.label || f, ''];
  const out = [x.stopAtr ? `stop ${x.stopAtr}× the average candle range from the entry` : '', x.trail ? `once ${x.trailAfter || 0}× in profit, the stop trails ${x.trail}× behind the best price` : '', 'or out on the opposite signal'].filter(Boolean).join('; ');
  return { title: T[0] + (sp.fade ? ' (faded)' : ''), rule: T[1] + ' Exit: ' + out + '.' };
}
function labDraw() {
  const x = LAB.specs[LAB.i]; if (!x || !LAB.D) return;
  [...$('lab-strip').children].forEach((b, i) => b.classList.toggle('on', i === LAB.i));
  let R; try { R = BT.runSwing(LAB.D, x.spec, {}); } catch (e) { $('lab2-note').textContent = 'replay failed: ' + e.message; return; }
  const B = LAB.D._bars[x.spec.tf || 60], N = B.n || B.c.length, from = B.days.length > 45 ? B.days[B.days.length - 45].a : 0;
  const ind = [];
  if (x.spec.family === 'ema_cross') { ind.push([BT.ema(B.c, x.spec.entry.fast), '#ffcf5a'], [BT.ema(B.c, x.spec.entry.slow), '#a78bfa']); }
  if (x.spec.family === 'st_flip') { ind.push([BT.supertrend(B, x.spec.entry.n, x.spec.entry.m, BT.atr(B, x.spec.entry.n)).line, '#a78bfa']); }
  const dayAt = new Array(N); B.days.forEach((d) => { for (let i = d.a; i < d.b; i++) dayAt[i] = d.day; });
  const S_ = R.stats || {}, P = labPlain(x.spec);
  $('lab2-note').textContent = `#${LAB.i + 1} of ${LAB.specs.length} · replaying the last 45 sessions`;
  LAB.anim = { x, R, B, N, from, ind, dayAt, S_, P, t0: performance.now() };
  if (!LAB.raf) LAB.raf = requestAnimationFrame(labFrame);
}
function tag(g, x, y, txt, fg, bg, placed, dir) { g.font = '600 11px Inter,sans-serif'; const w = g.measureText(txt).width + 10;
  if (placed) { for (let n = 0; n < 8 && placed.some((r) => Math.abs(r[0] - x) < (r[2] + w) / 2 + 2 && Math.abs(r[1] - y) < 19); n++) y += (dir || 1) * 19; placed.push([x, y, w]); }
  g.fillStyle = bg; g.beginPath(); g.roundRect ? g.roundRect(x - w / 2, y - 9, w, 17, 4) : g.rect(x - w / 2, y - 9, w, 17); g.fill(); g.fillStyle = fg; g.textAlign = 'center'; g.fillText(txt, x, y + 3.5); g.textAlign = 'left'; }
function labFrame(ts) {
  LAB.raf = 0; const a = LAB.anim; if (!a || $('t-bt').hidden || document.hidden) return;
  const { x, R, B, N, from, ind, dayAt, S_, P } = a, cv = $('lab-cv'), W = cv.clientWidth, H = cv.clientHeight, dpr = window.devicePixelRatio || 1;
  if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  const prog = Math.min(1, (ts - a.t0) / 8000), ic = Math.max(from + 1, Math.round(from + (N - 1 - from) * prog));
  const T = R.trades.filter((t) => t.i1 >= from && t.i0 <= ic), cl_ = B.c.slice(from, N); let lo = Math.min(...cl_), hi = Math.max(...cl_);
  R.trades.filter((t) => t.i1 >= from).forEach((t) => { if (t.stop0) { lo = Math.min(lo, t.stop0); hi = Math.max(hi, t.stop0); } });
  const narrow = W < 600, top = narrow ? 70 : 58, bot = 40, pad = (hi - lo) * 0.06; lo -= pad; hi += pad;
  const X = (i) => 8 + (W - 66) * (i - from) / Math.max(1, N - 1 - from), Y = (v) => H - bot - (v - lo) / (hi - lo) * (H - bot - top);
  g.strokeStyle = 'rgba(79,140,255,.07)'; for (let k = 0; k < 5; k++) { const yy = top + k * (H - bot - top) / 4; g.beginPath(); g.moveTo(0, yy); g.lineTo(W, yy); g.stroke(); }
  /* date ticks */
  g.fillStyle = '#6f84a8'; g.font = '10px JetBrains Mono,monospace'; let lastD = '', nT = 0; const every = narrow ? 12 : 6;
  for (let i = from; i < N; i++) { if (dayAt[i] !== lastD) { lastD = dayAt[i]; if (nT++ % every === 0) { const d = new Date(lastD + 'T00:00:00Z'); g.fillText(d.getUTCDate() + ' ' + 'JanFebMarAprMayJunJulAugSepOctNovDec'.substr(d.getUTCMonth() * 3, 3), X(i), H - bot + 16); g.fillStyle = 'rgba(79,140,255,.10)'; g.fillRect(X(i), top, 1, H - bot - top); g.fillStyle = '#6f84a8'; } } }
  /* trade periods shaded */
  T.forEach((t) => { const i0 = Math.max(from, t.i0), i1 = Math.min(ic, t.i1), done = t.i1 <= ic; g.fillStyle = !done ? 'rgba(255,207,90,.06)' : t.net > 0 ? 'rgba(45,227,165,.07)' : 'rgba(255,95,117,.07)'; g.fillRect(X(i0), top, Math.max(1, X(i1) - X(i0)), H - bot - top); });
  /* price and the strategy's own lines */
  ind.forEach(([arr, c]) => { g.strokeStyle = c; g.globalAlpha = 0.85; g.lineWidth = 1.2; g.beginPath(); for (let i = from; i <= ic; i++) { i === from ? g.moveTo(X(i), Y(arr[i])) : g.lineTo(X(i), Y(arr[i])); } g.stroke(); g.globalAlpha = 1; });
  g.strokeStyle = '#4f8cff'; g.lineWidth = 1.6; g.beginPath(); for (let i = from; i <= ic; i++) { i === from ? g.moveTo(X(i), Y(B.c[i])) : g.lineTo(X(i), Y(B.c[i])); } g.stroke();
  /* each trade: entry tag, stop line, result tag */
  let won = 0, pts = 0, rs = 0, k = 0; const placed = [];
  T.forEach((t) => {
    const i0 = Math.max(from, t.i0), done = t.i1 <= ic, i1 = done ? t.i1 : ic, s = t.side, up = s > 0, col = !done ? '#ffd27a' : t.net > 0 ? '#2de3a5' : '#ff5f75';
    if (t.stop0) { g.setLineDash([4, 4]); g.strokeStyle = 'rgba(255,95,117,.75)'; g.lineWidth = 1; g.beginPath(); g.moveTo(X(i0), Y(t.stop0)); g.lineTo(X(i1), Y(t.stop0)); g.stroke(); g.setLineDash([]); if (!narrow) { g.fillStyle = 'rgba(255,143,163,.9)'; g.font = '10px Inter,sans-serif'; g.fillText('stop ' + fnum(t.stop0), X(i0) + 3, Y(t.stop0) + (up ? 12 : -4)); } }
    const ex = X(i0), ey = Y(t.entry); g.fillStyle = up ? '#2de3a5' : '#ff5f75'; g.beginPath(); if (up) { g.moveTo(ex, ey - 7); g.lineTo(ex - 6, ey + 4); g.lineTo(ex + 6, ey + 4); } else { g.moveTo(ex, ey + 7); g.lineTo(ex - 6, ey - 4); g.lineTo(ex + 6, ey - 4); } g.fill();
    tag(g, ex, ey + (up ? 20 : -20), (up ? 'BUY ' : 'SELL ') + fnum(t.entry), '#06101f', up ? '#2de3a5' : '#ff8fa3', placed, up ? 1 : -1);
    if (done) {
      const px = X(t.i1), py = Y(t.exit); g.strokeStyle = col; g.lineWidth = 1.5; g.setLineDash([2, 3]); g.beginPath(); g.moveTo(ex, ey); g.lineTo(px, py); g.stroke(); g.setLineDash([]);
      g.fillStyle = col; g.beginPath(); g.arc(px, py, 4.5, 0, 2 * Math.PI); g.fill();
      const dn = (k++ % 2) ? 1 : -1; tag(g, Math.min(W - 70, Math.max(40, px)), py + dn * 22, `OUT ${t.pts >= 0 ? '+' : '−'}${fnum(Math.abs(t.pts))} pts ${t.net > 0 ? '✓' : '✗'}`, '#06101f', col, placed, dn);
      if (t.net > 0) won++; pts += t.pts; rs += t.net;
    } else { tag(g, Math.min(W - 70, X(ic)), Y(B.c[ic]) - 22, `OPEN ${s * (B.c[ic] - t.entry) >= 0 ? '+' : '−'}${fnum(Math.abs(B.c[ic] - t.entry))} pts`, '#06101f', '#ffd27a'); }
  });
  /* replay cursor */
  if (prog < 1) { g.strokeStyle = 'rgba(255,255,255,.35)'; g.beginPath(); g.moveTo(X(ic), top); g.lineTo(X(ic), H - bot); g.stroke(); g.fillStyle = '#e8eef9'; g.font = '11px JetBrains Mono,monospace'; g.fillText('replaying ' + (dayAt[ic] || ''), Math.min(W - 160, X(ic) + 6), top + 12); }
  g.fillStyle = '#8ea3c4'; g.font = '11px JetBrains Mono,monospace'; [hi - pad, (hi + lo) / 2, lo + pad].forEach((v) => g.fillText(fnum(v), W - 54, Y(v) + 4));
  /* plain-words header and the scoreboard, on the chart itself */
  g.fillStyle = '#e8eef9'; g.font = `700 ${narrow ? 12.5 : 14}px Inter,sans-serif`; g.fillText(`#${LAB.i + 1}  ${P.title}`, 10, 20);
  g.fillStyle = '#a9b8d3'; g.font = `${narrow ? 10.5 : 11.5}px Inter,sans-serif`; wrap(g, P.rule, 10, 37, W - 20, narrow ? 13 : 15, narrow ? 3 : 2);
  const done = T.filter((t) => t.i1 <= ic).length, pf = S_.profitFactor == null ? '—' : S_.profitFactor === Infinity ? '∞' : S_.profitFactor.toFixed(2);
  g.fillStyle = 'rgba(6,12,25,.85)'; g.fillRect(0, H - 20, W, 20); g.font = '600 11px Inter,sans-serif'; g.fillStyle = rs >= 0 ? '#5ff0b9' : '#ff8fa3';
  g.fillText(`Last 45 sessions: ${done} trades, ${won} won, ${pts >= 0 ? '+' : '−'}${fnum(Math.abs(pts))} NIFTY points (${sg(Math.round(rs))} on 1 futures lot after costs)`, 10, H - 6);
  if (!narrow) { g.fillStyle = '#8ea3c4'; g.textAlign = 'right'; g.fillText(`Since 2022: ${S_.trades} trades · ${S_.winRate == null ? '—' : S_.winRate.toFixed(0)}% won · profit factor ${pf}`, W - 10, H - 6); g.textAlign = 'left'; }
  if (prog < 1 || ts - a.t0 < 8600) LAB.raf = requestAnimationFrame(labFrame);
}
function wrap(g, txt, x, y, w, lh, max) { const ws = String(txt).split(' '); let line = '', n = 0; for (let i = 0; i < ws.length; i++) { const t = line ? line + ' ' + ws[i] : ws[i]; if (g.measureText(t).width > w && line) { if (++n >= max) { g.fillText(line + '…', x, y); return; } g.fillText(line, x, y); y += lh; line = ws[i]; } else line = t; } g.fillText(line, x, y); }

/* ---------------- Backtest tab: the compact list of strategies the lab built (buying only) ---------------- */
let SLall = false, SLside = {}, SLopen = null;
function slSide() {
  if (!LAB.D || !LAB.specs.length) return;
  LAB.specs.forEach((x) => { if (SLside[x.label]) return; try { const T = BT.runSwing(LAB.D, x.spec, {}).trades, f = (s) => { const a = T.filter((t) => t.side === s); return { n: a.length, w: a.length ? Math.round(100 * a.filter((t) => t.net > 0).length / a.length) : null }; }; SLside[x.label] = { up: f(1), dn: f(-1) }; } catch (e) {} });
}
function slDraw() {
  const box = $('sl'); if (!box || $('t-bt').hidden) return;
  const O = (S.rs || {}).options || {}, rows = (O.rows || []).filter((r) => r.stats && r.stats.trades);
  if (!rows.length) { box.innerHTML = '<div class="empty">Waiting for the lab\'s results</div>'; return; }
  slSide();
  const pass = (r) => (r.stats.profitFactor || 0) >= 1.2 && r.stats.trades >= 30, list = rows.filter((r) => SLall || pass(r)).sort((a, b) => (b.stats.profitFactor || 0) - (a.stats.profitFactor || 0));
  $('sl-note').textContent = `${rows.length} tested on real NIFTY option prices · ${O.period || ''} · 2 lots`;
  $('sl-ctl').innerHTML = `<button class="${SLall ? '' : 'on'}" data-a="0">Top 10 of ${rows.filter(pass).length} passing (profit factor 1.2+, 30+ trades)</button><button class="${SLall ? 'on' : ''}" data-a="1">All ${rows.length}</button><span class="mut">Filter stages: backtest (PF 1.2+, 30+ trades) → profitable every year → not carried by its 5 best trades → hedged or non-directional structure (the only kind allowed live) → losing-streak cap (sized live from 1,000 simulated sequences).</span>`;
  $('sl-ctl').querySelectorAll('button').forEach((b) => (b.onclick = () => { SLall = b.dataset.a === '1'; slDraw(); }));
  const shown = SLall ? list : list.slice(0, 10);
  box.innerHTML = '<div class="sl-h"><span>Strategy</span><span>Won when bullish (calls) · bearish (puts)</span><span>Won</span><span>Trades</span><span>Profit factor</span><span>Net</span><span>Capital</span></div>' + shown.map((r, i) => {
    const st = r.stats, sd = SLside[r.signal], name = r.signal.split(' · ')[0], open = SLopen === r.id;
    const yrs = Object.values(r.byYear || {}), stg = [['backtest', (st.profitFactor || 0) >= 1.2 && st.trades >= 30], ['every year', yrs.length > 0 && yrs.every((v) => (v.net || 0) > 0)], ['not 5 lucky trades', (st.withoutTop5 || 0) > 0], ['hedged / non-directional', /hedge/i.test(r.structure)]];
    const liveOk = stg.every((x) => x[1]), chips = stg.map(([n, ok]) => `<i class="${ok ? 'ok' : 'no'}">${ok ? '✓' : '✗'} ${n}</i>`).join('') + (liveOk ? '<i class="live">LIVE-ELIGIBLE</i>' : '<i class="pap">paper only</i>');
    const side = sd ? `<b class="up">▲ ${sd.up.w ?? '—'}%</b><small> of ${sd.up.n}</small> · <b class="down">▼ ${sd.dn.w ?? '—'}%</b><small> of ${sd.dn.n}</small>` : '<small class="mut">open the tools below once to load</small>';
    let det = '';
    if (open) {
      const y = r.byYear || {};
      det = `<div class="sl-d"><div class="sl-g">${[['Signal', r.signal], ['Structure', r.structure], ['Exits', r.exits], ['Kind', r.kind], ['Average per trade', inr(st.avg)], ['Best trade', inr(st.best)], ['Worst trade', inr(st.worst)], ['Deepest drawdown', inr(st.maxDrawdown)], ['Average capital used', inr(st.avgOutlay)], ['Most capital used', inr(st.maxOutlay)], ['Charges paid', inr(st.charges)], ['Longest losing run', st.longestLosingRun + ' trades'], ['Months up', `${st.monthsUp} of ${st.months}`], ['Without the 5 best trades', inr(st.withoutTop5)]].map(([a, b]) => `<div><small>${a}</small><b>${b}</b></div>`).join('')}</div>` +
        `<div class="sl-y">${Object.entries(y).map(([k, v]) => `<span>${k}: <b class="${(v.net || 0) >= 0 ? 'up' : 'down'}">${sg(Math.round(v.net || 0))}</b> · PF ${v.profitFactor} · ${v.trades} trades</span>`).join('')}</div>` +
        `${(st.withoutTop5 || 0) < 0 ? '<div class="n50-warn">⚠ Without its 5 best trades this strategy loses money: it lives on a few big wins.</div>' : ''}<button class="btn" data-replay="${r.signal}">Replay on the chart</button></div>`;
    }
    return `<div class="sl-r${open ? ' open' : ''}" data-id="${r.id.replace(/"/g, '&quot;')}"><span><b>${i + 1}. ${name}</b><small>${r.structure} · ${r.exits} · ${(r.signal.split(' · ')[1] || '').replace('trailing', 'trail')}</small><em class="stg">${chips}</em></span><span>${side}</span><span class="num">${st.winRate}%</span><span class="num">${st.trades}</span><span class="num ${(st.profitFactor || 0) >= 1 ? 'up' : 'down'}">${st.profitFactor}</span><span class="num ${st.net >= 0 ? 'up' : 'down'}">${sg(Math.round(st.net))}</span><span class="num">${inr(st.avgOutlay)}</span></div>${det}`;
  }).join('');
  box.querySelectorAll('.sl-r').forEach((el) => (el.onclick = () => { SLopen = SLopen === el.dataset.id ? null : el.dataset.id; slDraw(); }));
  box.querySelectorAll('[data-replay]').forEach((b) => (b.onclick = (ev) => { ev.stopPropagation(); const d = $('bt-more'); d.open = true; const k = LAB.specs.findIndex((x) => x.label === b.dataset.replay); if (k >= 0) LAB.i = k; setTimeout(() => { labStart(); $('lab-card').scrollIntoView({ block: 'start' }); }, 100); }));
}
setInterval(() => { if (!$('t-bt').hidden) { const had = Object.keys(SLside).length; slSide(); if (Object.keys(SLside).length !== had || /Waiting/.test($('sl').textContent)) slDraw(); } }, 3000);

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
  drawAT();
}

/* ---------------- Your INDmoney audit trail (backend/audit_trail.py): day groups that open and close, filters, each day's P&L ---------------- */
const AUD = { day: '', side: '', q: '', open: new Set(), init: false };
const WK = 'Sun Mon Tue Wed Thu Fri Sat'.split(' ');
const dlab = (d) => { const x = new Date(d + 'T00:00:00'); return `${WK[x.getDay()]} ${x.getDate()} ${MON[x.getMonth()]}${d.slice(0, 4) !== today().slice(0, 4) ? ' ' + d.slice(0, 4) : ''}`; };
function atRowOk(r, settled) {
  if (AUD.q && !String(r.name || '').toLowerCase().includes(AUD.q.toLowerCase())) return false;
  if (AUD.side === 'BUY' || AUD.side === 'SELL') return !settled && r.side === AUD.side;
  if (AUD.side === 'closed') return r.pnl_rs != null;
  if (AUD.side === 'expired') return settled;
  return true;
}
function atCtl(A) {
  const box = $('at-ctl'); if (!box) return;
  const days = (A.days || []).map((d) => d.day), cur = box.dataset.days;
  if (cur === days.join(',')) return;                                          // keep the controls (and what you typed) between refreshes
  box.dataset.days = days.join(',');
  const sel = (id, opts, val, on) => { const s = E('select', ''); s.id = id; opts.forEach(([v, t]) => { const o = E('option', '', t); o.value = v; s.append(o); }); s.value = val; s.onchange = () => on(s.value); return s; };
  const lab = (t, el) => { const l = E('label', ''); l.append(document.createTextNode(t), el); return l; };
  const q = E('input', ''); q.placeholder = 'strike, CE or PE'; q.value = AUD.q; q.oninput = () => { AUD.q = q.value; drawAT(); };
  const b = (t, f) => { const x = E('button', 'btn ghost', t); x.type = 'button'; x.onclick = f; return x; };
  box.replaceChildren(lab('Day', sel('at-day', [['', 'All days']].concat(days.map((d) => [d, dlab(d)])), AUD.day, (v) => { AUD.day = v; if (v) AUD.open.add(v); drawAT(); })),
    lab('Show', sel('at-side', [['', 'Every order'], ['closed', 'Sales that booked P&L'], ['BUY', 'Buys'], ['SELL', 'Sells'], ['expired', 'Expired options']], AUD.side, (v) => { AUD.side = v; drawAT(); })),
    lab('Contract', q), b('Open all', () => { days.forEach((d) => AUD.open.add(d)); drawAT(); }), b('Close all', () => { AUD.open.clear(); drawAT(); }));
}
function drawAT() {
  const A = S.at, box = $('at-days'); if (!box || $('t-audit').hidden) return;
  if (!A || !(A.days || []).length) { $('rt-note').textContent = A ? 'no INDmoney orders recorded yet' : 'appears once INDmoney is connected'; box.replaceChildren(E('div', 'empty', 'No INDmoney trades recorded yet')); return; }
  atCtl(A);
  if (!AUD.init) { AUD.init = true; AUD.open.add(A.days[0].day); }
  $('rt-note').textContent = `${A.orders} orders since ${dlab(A.since)} · updated ${String(A.at || '').slice(11, 16)} IST`;
  const days = A.days.filter((d) => !AUD.day || d.day === AUD.day);
  /* totals for what the filters show */
  let gross = 0, chg = 0, won = 0, lost = 0, n = 0;
  const shown = days.map((d) => {
    const o = d.orders.filter((r) => atRowOk(r, false)), s = d.settled.filter((r) => atRowOk(r, true));
    o.forEach((r) => { gross += r.pnl_rs || 0; chg += r.charges_rs || 0; n++; if (r.pnl_rs != null) (r.pnl_rs > 0 ? won++ : lost++); });
    s.forEach((r) => { gross += r.pnl_rs || 0; chg += r.charges_rs || 0; n++; if (r.pnl_rs != null) (r.pnl_rs > 0 ? won++ : lost++); });
    return { d, o, s };
  }).filter((x) => x.o.length || x.s.length);
  const net = gross - chg, T = A.totals || {};
  $('at-k').replaceChildren(kv2(AUD.day ? `Net P&L · ${dlab(AUD.day)}` : 'Net P&L · all recorded days', sg(Math.round(net)), `booked ${sg(Math.round(gross))} · charges ${inr(Math.round(chg))} (estimated)`, cl(net)),
    kv2('Closed trades', `${won} won · ${lost} lost`, `${n} rows shown`), kv2('Days', `${T.green_days || 0} green · ${T.red_days || 0} red`, `of ${T.days || 0} days with orders`),
    kv2('Open now', sg(Math.round(T.open_pnl_rs || 0)), `${(A.open || []).length} position${(A.open || []).length === 1 ? '' : 's'} · at the latest price`, cl(T.open_pnl_rs || 0)));
  /* each day's net P&L: tap a bar to see only that day */
  const all = A.days.slice().reverse(), mx = Math.max(1, ...all.map((d) => Math.abs(d.net_rs)));
  $('at-bars').replaceChildren(...all.map((d) => { const c = E('button', 'atb' + (AUD.day === d.day ? ' on' : '')), i = E('i', d.net_rs >= 0 ? 'up' : 'down'); c.type = 'button'; i.style.height = Math.max(3, Math.round(Math.abs(d.net_rs) / mx * 46)) + 'px'; c.title = `${dlab(d.day)}: net ${sg(Math.round(d.net_rs))}`; c.append(E('b', d.net_rs >= 0 ? 'up' : 'down', sg(Math.round(d.net_rs))), i, E('small', '', dlab(d.day).slice(4))); c.onclick = () => { AUD.day = AUD.day === d.day ? '' : d.day; if (AUD.day) AUD.open.add(d.day); const s = $('at-day'); if (s) s.value = AUD.day; drawAT(); }; return c; }));
  /* open positions */
  const op = A.open || [];
  $('at-open').replaceChildren(...(op.length ? [E('div', 'at-h', 'Still open'), ...op.map((p) => { const r = E('div', 'at-op'); r.append(E('b', '', p.name), E('span', '', `${p.qty > 0 ? 'bought' : 'sold'} ${Math.abs(p.qty)} @ ${fnum(p.avg, 2)} · now ${p.ltp == null ? '—' : fnum(p.ltp, 2)}`), E('span', cl(p.open_pnl_rs || 0), p.open_pnl_rs == null ? '—' : sg(Math.round(p.open_pnl_rs)))); return r; })] : []));
  /* the days */
  const bt = A.broker_today;
  box.replaceChildren(...(shown.length ? shown.map(({ d, o, s }) => {
    const det = E('details', 'at-day'); det.open = AUD.open.has(d.day) || !!AUD.day; det.addEventListener('toggle', () => { if (det.open) AUD.open.add(d.day); else AUD.open.delete(d.day); });
    const sm = E('summary', ''); sm.append(E('span', 'dl', dlab(d.day)), E('span', 'dn', `${d.orders.length} order${d.orders.length === 1 ? '' : 's'}${d.settled.length ? ` · ${d.settled.length} expired` : ''} · ${d.closed} closed (${d.won} won, ${d.lost} lost)`), E('b', cl(d.net_rs), sg(Math.round(d.net_rs))), E('small', '', `booked ${sg(Math.round(d.gross_rs))} · charges ${inr(Math.round(d.charges_rs))}`));
    det.append(sm);
    const tb = E('table', 'at-t'), th = E('tr', '');
    ['Time', 'Contract', 'Side', 'Qty', 'Price', 'Value', 'P&L booked', 'Charges'].forEach((h, i) => th.append(E('th', i >= 3 ? 'r' : '', h)));
    const tbody = E('tbody', ''); const thead = E('thead', ''); thead.append(th); tb.append(thead, tbody);
    o.forEach((r) => { const tr = E('tr', ''); tr.append(E('td', 'num', String(r.time || '').slice(0, 5)), E('td', '', r.name), E('td', r.side === 'BUY' ? 'up' : 'down', r.side), E('td', 'r num', fnum(r.qty)), E('td', 'r num', fnum(r.price, 2)), E('td', 'r num', inr(r.value_rs)), E('td', 'r num ' + (r.pnl_rs == null ? '' : cl(r.pnl_rs)), r.pnl_rs == null ? '—' : sg(Math.round(r.pnl_rs))), E('td', 'r num mut', fnum(r.charges_rs, 2))); tbody.append(tr);
      const why = [(r.against || []).length ? 'matched with buys of ' + r.against.join(', ') : '', r.note].filter(Boolean).join(' · '); if (why) { const t2 = E('tr', 'at-n'), c = E('td', '', why); c.colSpan = 8; t2.append(c); tbody.append(t2); } });
    s.forEach((r) => { const tr = E('tr', 'at-x'); tr.append(E('td', 'num', '15:30'), E('td', '', r.name), E('td', 'mut', 'EXPIRED'), E('td', 'r num', fnum(r.qty)), E('td', 'r num', r.settle_px == null ? '—' : fnum(r.settle_px, 2)), E('td', 'r num', r.settle_px == null ? '—' : inr(Math.round(r.settle_px * r.qty))), E('td', 'r num ' + (r.pnl_rs == null ? '' : cl(r.pnl_rs)), r.pnl_rs == null ? '—' : sg(Math.round(r.pnl_rs))), E('td', 'r num mut', fnum(r.charges_rs || 0, 2))); tbody.append(tr);
      const t2 = E('tr', 'at-n'), c = E('td', '', `bought at ${fnum(r.avg, 2)} on average · ${r.note}`); c.colSpan = 8; t2.append(c); tbody.append(t2); });
    const w = E('div', 'tw'); w.append(tb); det.append(w);
    if (bt && bt.day === d.day && bt.realized_rs != null) det.append(E('div', 'at-chk', `INDmoney's own figure for today: booked ${sg(Math.round(bt.realized_rs))}${bt.charges_rs ? ` · charges ${inr(Math.round(bt.charges_rs))}` : ''}. The trail shows booked ${sg(Math.round(d.gross_rs))}${Math.abs(bt.realized_rs - d.gross_rs) > 1 ? ': they differ, so an order may be missing from the record' : ': they match'}.`));
    return det;
  }) : [E('div', 'empty', 'Nothing matches these filters')]));
  /* every contract */
  $('at-cons').replaceChildren(...(A.contracts || []).filter((c) => !AUD.q || c.name.toLowerCase().includes(AUD.q.toLowerCase())).map((c) => { const r = E('div', 'at-op'); r.append(E('b', '', c.name), E('span', 'mut', `${c.status.toLowerCase()} · bought ${c.bought}${c.avg_buy ? ' @ ' + fnum(c.avg_buy, 2) : ''} · sold ${c.sold}${c.avg_sell ? ' @ ' + fnum(c.avg_sell, 2) : ''}${c.open_qty ? ` · ${c.open_qty} still open` : ''}`), E('span', cl(c.net_rs), sg(Math.round(c.net_rs)) + ' net')); return r; }));
  $('at-notes').textContent = (A.notes || []).join(' ');
}

/* ---------------- tabs ---------------- */
const NEW = ['pro', 'n50', 'eye', 'oc', 'world', 'masters', 'live'], _setTab = setTab;
window.setTab = setTab = function (t) {
  _setTab(t);
  NEW.forEach((k) => { const el = $('t-' + k); if (el) el.hidden = k !== t; });
  document.querySelectorAll('#nav button').forEach((b) => b.classList.toggle('on', b.dataset.t === t));
  if (t === 'over') { drawOv(); alDraw(); eaDraw(); decDraw(); }
  if (t === 'co') { hbStart(); lcLoad2(); tcLoad(); }
  if (t === 'fno') { xdLoad(); wyLoad(); setTimeout(xpDraw, 1500); gwDraw(); bmLoad(); n50Load(); mcDraw(); setTimeout(() => proDraw(true), 80); }
  if (t === 'oc') { Promise.resolve(fnoLoad(true)).then(() => { ivDraw(); wmDraw(); }); ivLoad(); oiLoad(); }
  if (t === 'n50') { n50Load(); setTimeout(n50Draw, 50); }
  if (t === 'eye') { if (window.EYE) EYE.show(); }
  if (t === 'world') { drawWorld(); }
  if (t === 'masters') { msLoad(); }
  if (t === 'bt') { xdLoad(); setTimeout(() => { labStart(); slDraw(); }, 300); const dm = $('bt-more'); if (dm && !dm._w) { dm._w = 1; dm.addEventListener('toggle', () => { if (dm.open) labStart(); }); } }
  if (t === 'audit') { drawAudit2(); }
  if (t === 'live') { drawLive(); }
  if (location.hash !== '#' + t) history.replaceState(null, '', '#' + t);
};
document.querySelectorAll('#nav button').forEach((b) => (b.onclick = () => setTab(b.dataset.t)));
const TABS = ['co', 'pro', 'over', 'fno', 'n50', 'eye', 'oc', 'world', 'bt', 'audit', 'live'], route = () => { const h = (location.hash || '').slice(1); setTab(TABS.includes(h) ? h : 'co'); };
route(); window.addEventListener('hashchange', route);
const _mv = typeof mvLoad === 'function' ? mvLoad : null;
setInterval(() => { if (!$('t-world').hidden) drawWorld(); if (!$('t-fno').hidden) gwDraw(); if (!$('t-over').hidden) drawMoves(); }, 10000);

/* ---------------- Price alerts: NIFTY levels, option premiums, new day highs and lows (backend/price_alerts.py) ----------------
   Every button sends a "CEO ALERT ..." instruction the same way as Approve (this device's key, or GitHub). The desk answers within about
   20 seconds and checks prices every few seconds in market hours. Alerts only: nothing is ever ordered. */
let PAL = null, PAU = null;
async function paLoad() { const d = await get('alerts'); if (d) PAL = d; paDraw(); }
setInterval(() => { if (!$('t-fno').hidden) paLoad(); }, 15000); setTimeout(paLoad, 1600);
function paSend(cmd, body) { ceoSend('CEO ALERT ' + cmd, body || 'Price alert from the dashboard.'); [25000, 45000, 70000].forEach((t) => setTimeout(paLoad, t)); }
function paNum(x) { const v = parseFloat(String(x).replace(/,/g, '')); return isFinite(v) && v > 0 ? v : null; }
function paForm() {
  const box = $('pa'); if (!box || PAU) return PAU;
  const sel = (opts) => { const s = E('select'); opts.forEach(([v, t]) => { const o = E('option', '', t); o.value = v; s.appendChild(o); }); return s; };
  const num = (ph) => { const i = E('input'); i.type = 'number'; i.inputMode = 'decimal'; i.placeholder = ph; return i; };
  const btn = (t, ghost) => { const b = E('button', 'btn' + (ghost ? ' ghost' : ''), t); b.type = 'button'; return b; };
  const U = { op: sel([['ABOVE', 'Above'], ['BELOW', 'Below'], ['CROSS', 'Crosses either way']]), lv: num('NIFTY level'), rep: E('input'), note: E('input', 'nt'), set: btn('Set NIFTY alert'),
    chips: E('div', 'pa-ch'), k: E('select'), kind: sel([['CE', 'Call (CE)'], ['PE', 'Put (PE)']]), oop: sel([['ABOVE', 'Premium above'], ['BELOW', 'Premium below']]), olv: num('Premium ₹'),
    oset: btn('Set premium alert'), watch: btn('Alert its new day high / low', true), oinfo: E('span', 'd'), sw: E('div', 'pa-sw'), list: E('div', 'pa-l'), hl: E('div'), log: E('div', 'pa-log'), msg: E('div', 'q') };
  U.rep.type = 'checkbox'; U.note.placeholder = 'note (optional)'; U.note.maxLength = 30;
  const rl = E('label'); rl.append(U.rep, document.createTextNode('every time'));
  const b1 = E('div', 'pa-b'); b1.append(E('h4', '', 'NIFTY price level'), (() => { const r = E('div', 'pa-r'); r.append(U.op, U.lv, rl); return r; })(),
    (() => { const r = E('div', 'pa-r'); r.append(U.note, U.set); return r; })(), U.chips);
  const b2 = E('div', 'pa-b'); b2.append(E('h4', '', 'NIFTY option · nearest weekly expiry'), (() => { const r = E('div', 'pa-r'); r.append(U.k, U.kind, U.oinfo); return r; })(),
    (() => { const r = E('div', 'pa-r'); r.append(U.oop, U.olv, U.oset); return r; })(), (() => { const r = E('div', 'pa-r'); r.append(U.watch); return r; })());
  const g = E('div', 'pa-g'); g.append(b1, b2);
  U.msg.className = 'mut'; U.msg.style.cssText = 'font-size:12px;margin-top:4px;min-height:16px';
  box.replaceChildren(g, U.msg, U.sw, E('div', 'pa-h', 'Your alerts'), U.list, E('div', 'pa-h', 'Day high and low · what the desk is watching'), U.hl, E('div', 'pa-h', "Today's alerts"), U.log,
    E('div', 'mut', 'Alerts reach your phone through ntfy within about 20 seconds; the desk checks prices every few seconds in market hours (09:15–15:30). New day highs and lows start at 09:30, at most 5 a side a day, 10 minutes apart. Alerts only: nothing is ever ordered.'));
  box.lastChild.style.cssText = 'font-size:11.5px;margin-top:10px;line-height:1.5';
  const say = (t, bad) => { U.msg.textContent = t; U.msg.style.color = bad ? 'var(--red)' : 'var(--mut)'; };
  U.set.onclick = () => {
    const v = paNum(U.lv.value), sp = spot();
    if (!v) { say('Type the NIFTY level first.', true); U.lv.focus(); return; }
    if (sp && (v < sp * 0.7 || v > sp * 1.3)) { say(`${fnum(v)} is far from NIFTY (${fnum(sp)}). Check the number.`, true); return; }
    const nt = U.note.value.replace(/[^A-Za-z0-9 .\-]/g, '').replace(/\b(repeat|\d{4}-\d{2}-\d{2})\b/gi, '').trim().slice(0, 30);
    paSend(`NIFTY ${U.op.value} ${Math.round(v * 100) / 100}${U.rep.checked ? ' REPEAT' : ''}${nt ? ' ' + nt : ''}`);
    if (!ceoKey()) { say('Connect this device once (or use GitHub this time) and the alert is sent.'); return; }
    say(`Sending: NIFTY ${U.op.value.toLowerCase()} ${fnum(v)}${U.rep.checked ? ', every time' : ', once'}. The desk confirms in about 20 seconds.`);
    U.lv.value = ''; U.note.value = ''; U.rep.checked = false;
  };
  const optOf = () => { const k = +U.k.value; return k && OC && OC.expiry ? { k, kind: U.kind.value, exp: OC.expiry } : null; };
  U.oset.onclick = () => {
    const o = optOf(), v = paNum(U.olv.value);
    if (!o) { say('The option chain is not loaded yet.', true); return; }
    if (!v) { say('Type the premium first.', true); U.olv.focus(); return; }
    paSend(`${o.k} ${o.kind} ${U.oop.value} ${v} ${o.exp}`);
    if (!ceoKey()) { say('Connect this device once (or use GitHub this time) and the alert is sent.'); return; }
    say(`Sending: NIFTY ${o.k} ${o.kind} premium ${U.oop.value.toLowerCase()} ₹${fnum(v, 2)}.`); U.olv.value = '';
  };
  U.watch.onclick = () => { const o = optOf(); if (!o) { say('The option chain is not loaded yet.', true); return; } paSend(`WATCH ${o.k} ${o.kind} ${o.exp}`); say(`Sending: watch NIFTY ${o.k} ${o.kind}'s day high and low.`); };
  const ltp = () => { const o = optOf(), r = o && epmRow(o.k), q = r && r[o.kind.toLowerCase()]; U.oinfo.textContent = q && q.ltp != null ? `last ₹${fnum(q.ltp, 2)} · expires ${new Date(OC.expiry + 'T00:00:00').toLocaleDateString('en-IN', { day: '2-digit', month: 'short' })}` : ''; };
  U.k.onchange = ltp; U.kind.onchange = ltp; U._ltp = ltp;
  return (PAU = U);
}
function paDraw() {
  const U = paForm(); if (!U) return;
  const P = PAL || {}, td = today(), live = P.day === td, sp = spot(), T = live ? P.track || {} : {}, n = T.NIFTY || {};
  $('pa-note').textContent = P.at ? `checked ${String(P.at).slice(11, 16)} IST${live ? '' : ' (last session)'} · alerts only, never an order` : 'set an alert; the desk starts checking at the next session';
  // quick levels for NIFTY
  const ch = [];
  if (n.hi) ch.push(['Day high', n.hi]); if (n.lo) ch.push(['Day low', n.lo]); if (n.prev) ch.push(['Prev close', n.prev]);
  if (sp) { const r = Math.round(sp / 100) * 100; [r - 200, r - 100, r, r + 100, r + 200].forEach((x) => ch.push(['', x])); }
  const sig = ch.map((x) => x[0] + Math.round(x[1])).join('|');
  if (U.chips._sig !== sig) {
    U.chips._sig = sig;
    U.chips.replaceChildren(...ch.map(([t, v]) => { const b = E('button', '', (t ? t + ' ' : '') + fnum(v, 0)); b.type = 'button'; b.onclick = () => { U.lv.value = Math.round(v * 100) / 100; if (sp) U.op.value = v >= sp ? 'ABOVE' : 'BELOW'; U.lv.focus(); }; return b; }));
  }
  // strikes from the live chain
  const ks = OC && OC.rows ? OC.rows.map((r) => +r.k) : [], ksig = ks.join(',') + (OC && OC.expiry);
  if (U.k._sig !== ksig && ks.length) {
    const keep = +U.k.value; U.k._sig = ksig;
    U.k.replaceChildren(...ks.map((k) => { const o = E('option', '', fnum(k) + (OC.atm && +OC.atm === k ? ' (ATM)' : '')); o.value = k; return o; }));
    U.k.value = ks.includes(keep) ? keep : (OC.atm || ks[Math.floor(ks.length / 2)]);
  }
  if (U._ltp) U._ltp();
  // day high / low switches
  const S_ = P.settings || { nifty: true, options: true, atm: false };
  const sw = [['nifty', 'NIFTY new day high / low'], ['options', 'Your options: positions and watch list'], ['atm', 'Opening ATM call and put']];
  const wsig = sw.map(([k]) => k + !!S_[k]).join();
  if (U.sw._sig !== wsig) {
    U.sw._sig = wsig;
    U.sw.replaceChildren(...sw.map(([k, t]) => { const on = !!S_[k], b = E('button', on ? 'on' : '', (on ? '● ' : '○ ') + t + (on ? ': on' : ': off')); b.type = 'button'; b.title = 'Tap to turn ' + (on ? 'off' : 'on');
      b.onclick = () => paSend(`DAYHL ${k.toUpperCase()} ${on ? 'OFF' : 'ON'}`); return b; }));
  }
  // your alerts
  const now = (a) => a.key === 'NIFTY' ? sp : ((P.last || {})[a.key]);
  const lv = (P.levels || []).filter((a) => a.status === 'active'), wl = P.watch || [];
  const way = { above: 'at or above', below: 'at or below', cross: 'crosses' };
  const rows = lv.map((a) => { const d = E('div', 'pa-i'), px = now(a), dist = px ? a.level - px : null;
    d.append(E('span', 'id', a.id), E('span', '', `${a.name} ${way[a.op]} ${fnum(a.level, a.key === 'NIFTY' ? 0 : 2)}`), E('span', 'd', (a.repeat ? 'every time' : 'once') + (a.fired_n ? ` · fired ${a.fired_n}×` : '') + (a.armed === false ? ' · arms when price is back on the other side' : '') + (dist != null ? ` · ${dist > 0 ? '+' : ''}${fnum(dist, a.key === 'NIFTY' ? 0 : 2)} away` : '') + (a.note ? ` · ${a.note}` : '')));
    const x = E('button', 'btn ghost x', 'Cancel'); x.type = 'button'; x.onclick = () => paSend('CANCEL ' + a.id); d.appendChild(x); return d; })
    .concat(wl.map((w) => { const d = E('div', 'pa-i'); d.append(E('span', 'id', w.id), E('span', '', `Watching ${w.name}`), E('span', 'd', 'new day highs and lows'));
      const x = E('button', 'btn ghost x', 'Remove'); x.type = 'button'; x.onclick = () => paSend('CANCEL ' + w.id); d.appendChild(x); return d; }));
  const fired = (P.levels || []).filter((a) => a.status === 'fired' && live);
  fired.forEach((a) => { const d = E('div', 'pa-i'); d.style.opacity = '.6'; d.append(E('span', 'id', a.id), E('span', '', `${a.name} ${way[a.op]} ${fnum(a.level, a.key === 'NIFTY' ? 0 : 2)}`), E('span', 'd', `fired ${String(a.fired_at || '').slice(11)} at ${fnum(a.fired_px, a.key === 'NIFTY' ? 0 : 2)} · done`)); rows.push(d); });
  U.list.replaceChildren(...(rows.length ? rows : [E('div', 'empty', 'No price alerts yet. Set one above: it reaches your phone when NIFTY gets there.')]));
  if (rows.length > 1) { const x = E('button', 'btn ghost', 'Cancel all'); x.type = 'button'; x.style.cssText = 'margin-top:6px;padding:2px 10px;font-size:11.5px'; x.onclick = () => paSend('CANCEL ALL'); U.list.appendChild(x); }
  // what is tracked today
  const tk = Object.entries(T);
  if (tk.length) {
    const t = E('table', 'wyt'); t.style.cssText = 'width:100%;font-size:12px';
    const hd = E('tr'); ['', 'Low', 'High', 'Last', 'Alerts'].forEach((h, i) => { const th = E('th', i ? 'r' : '', h); hd.appendChild(th); }); t.appendChild(hd);
    const src = { position: 'your position', watch: 'watch list', atm: 'opening ATM', index: '' };
    tk.sort((a, b) => (a[0] === 'NIFTY' ? -1 : b[0] === 'NIFTY' ? 1 : a[1].name.localeCompare(b[1].name))).forEach(([k, x]) => {
      const tr = E('tr'), dp = k === 'NIFTY' ? 0 : 2, nm = E('td'); nm.append(document.createTextNode(k === 'NIFTY' ? 'NIFTY' : String(x.name).replace(/^NIFTY /, '')));
      if (src[x.src]) { const m = E('div', 'mut', src[x.src]); m.style.fontSize = '11px'; nm.append(m); }
      const pt = (v, t_, c) => { const td_ = E('td', 'r num ' + c); td_.style.whiteSpace = 'nowrap'; td_.append(document.createTextNode(fnum(v, dp))); const m = E('div', 'mut', t_ || '—'); m.style.fontSize = '11px'; td_.append(m); return td_; };
      tr.append(nm, pt(x.lo, x.lo_t, 'down'), pt(x.hi, x.hi_t, 'up'), E('td', 'r num', fnum(x.last, dp)), E('td', 'r num', `${x.nh || 0}↑ ${x.nl || 0}↓`)); t.appendChild(tr);
    });
    const w = E('div'); w.style.overflowX = 'auto'; w.append(t); U.hl.replaceChildren(w);
  } else U.hl.replaceChildren(E('div', 'empty', live ? 'Starts at the first price of the session.' : 'Tracking starts at 09:15 on the next trading day: NIFTY, the NIFTY options you hold in INDmoney and your watch list.'));
  const lg = live ? P.log || [] : [];
  U.log.replaceChildren(...(lg.length ? lg.slice(0, 20).map((x) => { const d = E('div'); d.append(E('b', '', x.at), document.createTextNode(x.title)); d.title = x.body; return d; }) : [E('div', 'empty', 'None yet today.')]));
}
})();

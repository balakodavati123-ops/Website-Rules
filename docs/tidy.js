/* Minimal text: every long explanation on the dashboard (how a card works, what was tested, the small print) is folded away behind a small
   ⓘ on its card. Tap it to read them, tap again to hide. Works on cards that redraw themselves: a MutationObserver re-applies it. */
(() => {
  if (typeof document === 'undefined') return;
  const NOTES = 'p.rc, .ob-foot, .ob-note, .fl-foot, .fl-rec, .tt-foot, .tt-fact, .tt-rec, .tt-ai, .pf-foot, .pf-honest, .nt', HOSTS = '.fl, .ob, .tt, .pf, .card';
  const st = document.createElement('style');
  st.textContent = `.nt-off{display:none!important}
.ib{font:600 11px var(--mono,monospace);color:#7f90ad;background:rgba(13,26,51,.7);border:1px solid #24375c;border-radius:999px;width:22px;height:22px;padding:0;
 cursor:pointer;display:inline-flex;align-items:center;justify-content:center;flex:none;margin-left:8px;vertical-align:middle;line-height:1}
.ib:hover{color:#dbe4f5;border-color:#4f8cff}.ib.on{color:#fff;background:#13305f;border-color:#4f8cff}
h2>.ib{float:right;margin-top:-2px}.nh-abs{position:relative}.nh-abs>.ib{position:absolute;top:8px;right:8px;margin:0;z-index:2}`;
  document.head.appendChild(st);
  let queued = false;
  function button(host) {
    if (host._ib && host.contains(host._ib)) return;
    const b = document.createElement('button'); b.type = 'button'; b.className = 'ib' + (host.classList.contains('notes-on') ? ' on' : ''); b.textContent = 'i';
    b.title = 'Show or hide the explanations'; b.setAttribute('aria-label', b.title);
    b.onclick = (e) => { e.stopPropagation(); host.classList.toggle('notes-on'); b.classList.toggle('on', host.classList.contains('notes-on')); apply(); };
    const h2 = host.querySelector(':scope > h2'), first = host.firstElementChild;
    if (h2) h2.append(b);
    else if (first && getComputedStyle(first).display.includes('flex')) first.append(b);
    else { host.classList.add('nh-abs'); host.append(b); }
    host._ib = b;
  }
  function apply() {
    queued = false;
    document.querySelectorAll(NOTES).forEach((n) => {
      if (n.closest('details')) return;
      const host = n.parentElement && n.parentElement.closest(HOSTS); if (!host) return;
      const on = host.classList.contains('notes-on');
      if (n.classList.contains('nt-off') === on) n.classList.toggle('nt-off', !on);
      button(host);
    });
  }
  const later = () => { if (!queued) { queued = true; requestAnimationFrame(apply); } };
  new MutationObserver(later).observe(document.body, { childList: true, subtree: true });
  apply();
})();

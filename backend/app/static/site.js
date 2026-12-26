// What the public pages do besides showing: one file for all of them. loopvib.com runs only files of its own address, so a script inside a page would stay dead there.
// Every part looks for its own elements and does nothing on a page without them. (vibeloop4, 26 Dec; the parts were vibeloop9's inline scripts.)
(() => {
  const one = (s, r = document) => r.querySelector(s), all = (s, r = document) => [...r.querySelectorAll(s)], sees = 'IntersectionObserver' in window;
  const root = location.pathname.startsWith('/_site') ? '/_site' : '';      // the API's own address keeps the prefix, the public ones don't
  const post = (to, body) => fetch(to, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), keepalive: true }).catch(() => null);

  // video cards: how long each one is, and a silent look under the mouse
  const long = s => { s = Math.round(s); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = String(s % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`; };
  const lengths = sees && new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return; lengths.unobserve(e.target); const v = document.createElement('video'); v.preload = 'metadata'; v.muted = true; v.src = e.target.dataset.v;
    v.onloadedmetadata = () => { if (isFinite(v.duration) && v.duration > 0) { const b = document.createElement('span'); b.className = 'vs-len'; b.textContent = long(v.duration); e.target.appendChild(b); } v.removeAttribute('src'); v.load(); };
  }), { rootMargin: '200px' });
  const hover = matchMedia('(hover:hover)').matches && !matchMedia('(prefers-reduced-motion:reduce)').matches;
  const cards = () => all('.vs-thumb[data-v]:not([data-on])').forEach(t => {
    t.dataset.on = '1'; if (lengths) lengths.observe(t); if (!hover) return; let p = null;
    t.addEventListener('mouseenter', () => { p = document.createElement('video'); p.className = 'vs-prev'; p.muted = true; p.playsInline = true; p.src = t.dataset.v; p.play().catch(() => {}); t.appendChild(p); });
    t.addEventListener('mouseleave', () => { if (p) p.remove(); p = null; });
  });
  cards();

  // the next screenful as the page is scrolled
  const more = one('.vs-more'), grid = one('.vs-grid');
  if (more && grid && sees) { let n = 1, busy = false; const io = new IntersectionObserver(async e => {
    if (!e[0].isIntersecting || busy) return; busy = true; const u = new URL(location.href); u.searchParams.set('part', '1'); u.searchParams.set('page', String(n));
    const r = await fetch(u).catch(() => null), h = r && r.ok ? await r.text() : ''; if (!h.trim()) { io.disconnect(); return; }
    const box = document.createElement('template'), had = new Set(all('a[href]', grid).map(a => a.getAttribute('href'))); box.innerHTML = h;
    all('a.vs-card[href]', box.content).forEach(a => { if (had.has(a.getAttribute('href'))) a.remove(); });      // new videos came in meanwhile and moved the list on
    grid.append(box.content); cards(); n += 1; busy = false; io.unobserve(more); io.observe(more);      // still in sight after a short part: ask again
  }, { rootMargin: '600px' }); io.observe(more); }

  // short videos, one for each screen: the one in sight plays, a tap turns its sound on or off
  const flicks = all('.fl-one');
  if (flicks.length && sees) { const io = new IntersectionObserver(es => es.forEach(e => { const v = one('video', e.target); if (!v) return; if (e.isIntersecting) v.play().catch(() => {}); else v.pause(); }), { threshold: 0.6 }); flicks.forEach(a => io.observe(a)); }
  all('.fl-one video').forEach(v => v.addEventListener('click', () => { v.muted = !v.muted; }));

  // one video: chapters and transcript jump in it, a wide view, a link from this moment, a report
  const v = one('.vs-watch video');
  all('[data-at]').forEach(b => b.addEventListener('click', () => { if (!v) return; v.currentTime = Number(b.dataset.at) || 0; v.play().catch(() => {}); }));
  one('#vs-wide')?.addEventListener('click', () => one('.vs-one')?.classList.toggle('wide'));
  one('#vs-clip')?.addEventListener('click', async () => { const u = new URL(location.href), say = one('#vs-clipok'); u.searchParams.set('t', String(Math.floor(v ? v.currentTime : 0))); try { await navigator.clipboard.writeText(u.toString()); say.textContent = ' Link copied'; } catch { say.textContent = ` ${u}`; } });
  one('form[data-rep]')?.addEventListener('submit', async e => { e.preventDefault(); const why = prompt('What is wrong with this video?'); if (!why) return; const r = await post(location.pathname.replace('/p/', '/report/'), { reason: why });
    one('span', e.target).textContent = r && r.ok ? ' Thank you. Our team will look at it.' : r && r.status === 429 ? ' One report an hour from this connection.' : ' Could not send. Try again later.'; });
  all('.vs-state select').forEach(s => s.addEventListener('change', () => s.form.submit()));

  // a member's own site: the form that writes to its owner. What was typed stays when it could not be sent.
  one('form.sf')?.addEventListener('submit', async e => { e.preventDefault(); const f = e.target, b = one('button', f); b.disabled = true; const r = await post(`${location.pathname.replace(/\/$/, '')}/form`, Object.fromEntries(new FormData(f))); b.disabled = false;
    if (r && r.ok) f.innerHTML = '<p role="status">Sent. Thank you.</p>'; else one('[role=status]', f).textContent = 'Not sent. Try again later.'; });

  // an ad: counted when half of it was in sight for a second, and when it is tapped
  const ad = one('.vs-ad[data-t]');
  if (ad) { const said = k => post(`${root}/ad`, { slot: ad.dataset.slot, id: ad.dataset.id, type: k, token: ad.dataset.t }); let wait = 0;
    if (sees) { const io = new IntersectionObserver(e => { clearTimeout(wait); if (e[0].isIntersecting) wait = setTimeout(() => { io.disconnect(); said('impression'); }, 1000); }, { threshold: 0.5 }); io.observe(ad); } else said('impression');
    one('[data-ev]', ad)?.addEventListener('click', () => said('click')); }
})();

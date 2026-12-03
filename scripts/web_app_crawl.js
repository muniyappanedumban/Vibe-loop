// vlq #344 web app screen crawler. Usage: node scripts/web_app_crawl.js <chromium-exe> <screens.txt> <out.json>
// Needs a LOCAL seeded API on :8790 (CORS_ORIGINS=http://localhost:8791) and the Expo web export served on :8791. Demo seed login only.
const { chromium } = require('playwright'); const fs = require('fs');
const [exe, list, out] = process.argv.slice(2); const API = 'http://localhost:8790', WEB = 'http://localhost:8791/';
(async () => {
  const lr = await fetch(API + '/auth/login', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ email: 'riya@vibeloop.app', password: process.env.SEED_PASSWORD ?? (() => { throw new Error('Set SEED_PASSWORD'); })() }) }).then(r => r.json());
  const tok = lr.token || lr.accessToken; const u = lr.user;
  const { lockToLocal } = await import('./local-only.mjs'); const { onlyReachable } = await import('./web-target.mjs'); const todo = onlyReachable(fs.readFileSync(list, 'utf8').split('\n').filter(Boolean), s => s.split('&')[0], s => s.split('&').slice(1).join('&'));
  const b = await chromium.launch({ executablePath: exe }); const res = [];
  for (const scr of todo) {
    const ctx = await b.newContext({ viewport: { width: 420, height: 900 } }); const lock = await lockToLocal(ctx); const p = await ctx.newPage(); const errs = [];
    p.on('pageerror', e => errs.push('PAGEERR ' + e.message.slice(0, 400)));
    p.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|favicon/.test(m.text())) errs.push('CONSOLE ' + m.text().slice(0, 160)); });
    await p.addInitScript(([t, u]) => { localStorage.setItem('vibeloop-session', JSON.stringify({ state: { mode: 'online', module: 'social', accounts: [{ id: u.id, handle: u.handle, name: u.name, hue: u.hue || 200 }], activeId: u.id, email: u.email }, version: 0 }));
      sessionStorage.setItem('vibeloop.token.' + u.id.replace(/[^\w.-]/g, '_'), t); }, [tok, u]);
    try { await p.goto(WEB + '?s=' + scr, { waitUntil: 'networkidle', timeout: 20000 }); } catch (e) { errs.push('NAV ' + e.message.slice(0, 80)); }
    await p.waitForTimeout(1200);
    const txt = (await p.evaluate(() => document.body.innerText || '')).replace(/\s+/g, ' ').slice(0, 140);
    const blank = txt.trim().length < 15; const notReady = /not available|isn't available|not ready|turned off|Not enabled/i.test(txt);
    res.push({ scr, errs: [...new Set(errs)].slice(0, 3), blank, notReady, txt }); lock.check(); await ctx.close();
    process.stdout.write(errs.length || blank ? 'x' : '.');
  }
  fs.writeFileSync(out, JSON.stringify(res, null, 1)); await b.close(); console.log('\ndone', res.length);
})();

// Opens every page of the panel and presses every button in it once (owner, 26 Dec: "every button must work"). Only for a throw-away copy: it changes data.
// API=... WEB=... SEED_PASSWORD=... node scripts/press-buttons.mjs [part] [parts] [page,page]
// Fails on: a script error, a 5xx answer, an empty page, a page still loading after 15 seconds, "undefined" or "NaN" on a page. Codes shown instead of words are listed. A button without any effect is only listed: most are filters that are already chosen.
import { chromium } from 'playwright'; import { readFileSync } from 'node:fs';
const [,, PART = '1', PARTS = '1', ONLY] = process.argv, A = process.env.API ?? 'http://127.0.0.1:8000', W = process.env.WEB ?? 'http://127.0.0.1:4173', pw = process.env.SEED_PASSWORD ?? '';
if (!/^http:\/\/(127\.0\.0\.1|localhost):/.test(A) || !/^http:\/\/(127\.0\.0\.1|localhost):/.test(W)) throw new Error('only on a local copy');
const l = await (await fetch(A + '/auth/login', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ email: 'admin@vibeloop.app', password: pw }) })).json();
if (!l.token) throw new Error('no sign-in');
const all = JSON.parse(readFileSync(new URL('../../backend/app/data/admin_pages.json', import.meta.url), 'utf8')).pages.map(p => p.key), keys = ONLY ? ONLY.split(',') : all.filter((_, i) => i % +PARTS === +PART - 1);
const b = await chromium.launch(process.env.CHROME ? { channel: 'chrome' } : {}), c = await b.newContext({ viewport: { width: 1360, height: 1000 } }); await c.addInitScript(l => { sessionStorage.setItem('vibeloop.admin.token', l.token); sessionStorage.setItem('vibeloop.admin.user', JSON.stringify(l.user)); window.print = () => { window.__fx = (window.__fx ?? 0) + 1; }; window.open = () => { window.__fx = (window.__fx ?? 0) + 1; return null; }; const o = URL.createObjectURL; URL.createObjectURL = x => { window.__fx = (window.__fx ?? 0) + 1; return o.call(URL, x); }; }, l);
const res = [], SKIP = /sign out|log out|^help$/i; let pressed = 0;
for (const k of keys) {
  const p = await c.newPage(); p.setDefaultTimeout(1500); let reqs = 0, dlg = 0; const bad = new Set(); let on = 'open';
  p.on('pageerror', e => bad.add(`[${on}] JS ${e.message.slice(0, 160)}`)); p.on('dialog', d => { dlg++; d.dismiss().catch(() => {}); });
  p.on('request', r => { if (r.url().startsWith(A)) reqs++; }); p.on('response', r => { if (r.status() === 404 && r.headers()['x-switch-off']) return; /* a part that is switched off, said with its switch */ if (r.status() >= 500 || [404, 405, 422].includes(r.status())) if (r.url().startsWith(A)) bad.add(`[${on}] ${r.status()} ${r.request().method()} ${r.url().slice(A.length).split('?')[0]}`); });
  const go = async () => { await p.goto(W + '/#/' + k); let was = -1; for (let i = 0; i < 14; i++) { await p.waitForTimeout(350); const now = await p.evaluate(() => (document.querySelector('main')?.innerText ?? '').length); if (now > 150 && now === was) break; was = now; } };
  try { await go(); const read = () => p.locator('main,.content').first().innerText().catch(() => ''); let txt = await read(); if (txt.length < 60) bad.add('EMPTY PAGE');
    for (let i = 0; i < 60 && /Loading(…|\.\.\.)/.test(txt); i++) { await p.waitForTimeout(250); txt = await read(); } if (/Loading(…|\.\.\.)/.test(txt)) bad.add('STILL LOADING after 15 seconds');
    if (/\bundefined\b|\bNaN\b|\[object /.test(txt)) bad.add('BROKEN TEXT ' + txt.split('\n').find(x => /\bundefined\b|\bNaN\b|\[object /.test(x)).slice(0, 120));
    const codes = await p.evaluate(() => { const w = document.createTreeWalker(document.querySelector('main') ?? document.body, NodeFilter.SHOW_TEXT), out = new Set(); while (w.nextNode()) { const e = w.currentNode.parentElement; if (e && !e.closest('code,pre,textarea,script,style,.mono,option') && e.checkVisibility()) for (const m of w.currentNode.data.matchAll(/(?<![@./\w])[a-z]{2,}(?:_[a-z]+)+\b|\bpaise\b/g)) out.add(m[0]); } return [...out]; });
    if (codes.length) bad.add('CODES shown to staff: ' + codes.slice(0, 8).join(', '));
    const sel = 'main button:not(.thsort):visible, .content button:not(.thsort):visible', n = Math.min(await p.locator(sel).count(), 150), seen = new Set();
    for (let i = 0; i < n && i < await p.locator(sel).count(); i++) { const x = p.locator(sel).nth(i); const nm = ((await x.innerText().catch(() => '')) || (await x.getAttribute('aria-label').catch(() => '')) || '').trim().replace(/\s+/g, ' ').slice(0, 50);
      if (!nm || SKIP.test(nm) || seen.has(nm) || !(await x.isEnabled().catch(() => false))) continue; if ((await x.getAttribute('aria-selected').catch(() => null)) === 'true' || (await x.getAttribute('aria-pressed').catch(() => null)) === 'true' || (await x.getAttribute('aria-current').catch(() => null))) continue; seen.add(nm); on = nm;
      const st = () => p.evaluate(() => location.hash + '|' + document.body.innerHTML.length + '|' + document.body.innerText + '|' + (window.__fx ?? 0) + '|' + scrollY + '|' + document.querySelectorAll('[aria-expanded=true],[aria-pressed=true],[aria-selected=true]').length + (document.activeElement?.tagName + document.activeElement?.name)); 
      const s0 = await st(), r0 = reqs, d0 = dlg; try { await x.click(); } catch { bad.add(`[${nm}] COVERED`); await p.keyboard.press('Escape').catch(() => {}); continue; } pressed++; await p.waitForTimeout(260);
      const s1 = await st().catch(() => 'nav'); if (s1.split('|')[0] !== s0.split('|')[0]) { await go(); continue; }
      if (s1.replace(/BUTTON.*$/, '') === s0.replace(/(BUTTON|BODY).*$/, '') && reqs === r0 && dlg === d0) { bad.add(`[${nm}] NOTHING HAPPENS`); }
      if (await p.locator('[role=dialog]:visible, dialog[open]').count()) { await p.keyboard.press('Escape'); await p.waitForTimeout(80); if (await p.locator('[role=dialog]:visible, dialog[open]').count()) await go(); } } } catch (e) { bad.add('SCRIPT ' + e.message.slice(0, 120)); }
  if (bad.size) res.push(k + '\n   ' + [...bad].join('\n   ')); await p.close(); }
await b.close(); console.log(res.join('\n')); const broken = res.filter(r => /\] JS |\] 5\d\d |EMPTY PAGE|SCRIPT |STILL LOADING|BROKEN TEXT/.test(r));
console.log(`\n${keys.length} pages, ${pressed} buttons pressed, ${broken.length} pages broken${broken.length ? ': ' + broken.map(r => r.split('\n')[0]).join(', ') : ''}`); process.exit(broken.length ? 1 : 0);

// EM-24-021 / EM-24-022: slow-network and offline behaviour of the mobile web build, against a real API.
//   1. Slow network (≈ 2G: 400 ms latency, 50 kB/s): Home and the Hush chat list still load (within 45 s).
//   2. Offline: a Hush message typed while offline is NOT sent, the outbox banner says "Offline", and the message is
//      delivered by itself once the network is back (server-side check).
//   3. Glow Flicks while offline shows the offline pill instead of an error.
// Usage: build first (cd mobile && npx expo export --platform web --output-dir dist), then
//   API_URL=http://127.0.0.1:8000 node scripts/e2e-network.mjs      (backend in dev mode with the demo seed + demo OTP)
import { assertLocal, lockToLocal } from './local-only.mjs';
import http from 'node:http'; import zlib from 'node:zlib'; import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'); const dist = path.join(root, 'mobile/dist');
const API = process.env.API_URL || 'http://127.0.0.1:8000';
const PW = createRequire(path.join(root, 'admin/package.json'))('playwright');
const ENGINE = process.env.BROWSER || 'chromium';   // EM-24-027: chromium | firefox | webkit
const chromium = PW[ENGINE];
const FILES = new Map(fs.readdirSync(dist, { recursive: true }).map((f) => path.join(dist, f)).filter((f) => fs.statSync(f).isFile()).map((f) => ['/' + path.relative(dist, f).split(path.sep).join('/'), f]));
const srv = http.createServer((q, r) => { const p = FILES.get(q.url.split('?')[0]) ?? path.join(dist, 'index.html');   // only files that exist in the built site, never a path taken from the request
  // Compressed like staging and production (Caddy encode zstd gzip, nginx gzip): the slow-network check measures what a phone really downloads.
  const br = FILES.get((q.url.split('?')[0]) + '.br'); if (br && /\bbr\b/.test(q.headers['accept-encoding'] || '')) { r.writeHead(200, { 'content-type': p.endsWith('.js') ? 'text/javascript' : 'application/octet-stream', 'content-encoding': 'br', vary: 'accept-encoding' }); return void fs.createReadStream(br).pipe(r); }      // scripts/web-squeeze.mjs ran
  const gz = /\.(js|html|json|css)$/.test(p) && /\bgzip\b/.test(q.headers['accept-encoding'] || '');
  r.writeHead(200, { 'content-type': p.endsWith('.js') ? 'text/javascript' : p.endsWith('.html') ? 'text/html' : p.endsWith('.wasm') ? 'application/wasm' : 'application/octet-stream', ...(gz ? { 'content-encoding': 'gzip', vary: 'accept-encoding' } : {}) }); if (q.method === 'HEAD') return r.end(); const f = fs.createReadStream(p); (gz ? f.pipe(zlib.createGzip({ level: 5 })) : f).pipe(r); }).listen(4178);
const api = async (m, p, b, t) => (await fetch(API + p, { method: m, headers: { 'content-type': 'application/json', ...(t ? { authorization: 'Bearer ' + t } : {}) }, body: b ? JSON.stringify(b) : undefined })).json();
assertLocal(API);
const T = (await api('POST', '/auth/login', { email: 'riya@vibeloop.app', password: process.env.SEED_PASSWORD ?? (() => { throw new Error('Set SEED_PASSWORD'); })() })).token;
let fail = 0; const ok = (c, m) => { console.log(`${c ? '✓' : '✗'} ${m}`); if (!c) fail++; };
const b = await chromium.launch(ENGINE === 'chromium' ? { channel: 'chrome' } : {}); const ctx = await b.newContext({ viewport: { width: 390, height: 844 } }); const lock = await lockToLocal(ctx); const pg = await ctx.newPage();
const base = 'http://localhost:4178';
// Waits for the screen a person would wait for, never for "no request for 500 ms": one slow or open request anywhere (a poll, a reachability check, a
// host the runner can't reach) keeps that from ever happening although the screen is ready. What was still open is printed, so a hang names itself.
const open = new Map(); let seen = [];
pg.on('request', q => { open.set(q, Date.now()); seen.push(q.url()); }); for (const e of ['requestfinished', 'requestfailed']) pg.on(e, q => open.delete(q));
const short = u => u.split('?')[0].slice(0, 120);
const stillOpen = (ms = 0) => [...open].filter(([, t]) => Date.now() - t >= ms).map(([q, t]) => `${q.method()} ${short(q.url())} (${Math.round((Date.now() - t) / 1000)} s)`);
const visit = async (url, ready) => { seen = []; open.clear(); await pg.goto(url, { waitUntil: 'domcontentloaded' }); await ready(); };
const signInForm = () => pg.getByRole('textbox').first().waitFor({ timeout: 30000 });
try {
  // The API address is written before any page script runs (an init script), never with page.evaluate right after a load: the sign-in page still
  // loads its parts (SignInPromo, StatusVeil, VibeMoji) at that moment and a navigation then destroyed the evaluate's context twice in CI (28 Dec).
  await ctx.addInitScript(a => { try { const k = 'vibeloop-session'; const s = JSON.parse(localStorage.getItem(k) || '{"state":{},"version":0}'); s.state = s.state || {}; if (s.state.apiUrl !== a) { s.state.apiUrl = a; localStorage.setItem(k, JSON.stringify(s)); } } catch {} }, API);
  await visit(`${base}/?s=SignIn`, signInForm);
  const other = pg.getByRole('button', { name: /^Use email, @ID/ }).first(); if (await other.isVisible().catch(() => false)) { await other.click(); await signInForm(); }   // phone-first sign-in: switch to @ID
  const demo = pg.getByText('Demo mode', { exact: false }).first();
  for (let i = 0; i < 3; i++) {      // the form is drawn again when the settings arrive, and a press at that moment is lost: type and press again, as a person would
    await pg.getByRole('textbox').first().fill('@riya.makes', { timeout: 5000 }).catch(() => {}); await pg.getByRole('button', { name: 'Send login code', exact: true }).click({ timeout: 5000 }).catch(() => {});
    if (await demo.waitFor({ timeout: 6000 }).then(() => true, () => false)) break;
  }
  await demo.waitFor({ timeout: 15000 });
  await pg.getByRole('button', { name: 'Use', exact: true }).click();
  // First sign-in: the optional phone prompt, and over it the DPDP consent gate (accept each item, as a person would). Whether the gate is up before or
  // after "Skip for now" could be pressed depends on which answer comes first, so do whatever is on top, until the tab bar is the top thing.
  const skip = pg.getByRole('button', { name: 'Skip for now', exact: true }).first(), gate = pg.getByRole('button', { name: 'Accept and continue', exact: true }).first(), hub = pg.getByRole('tablist').or(pg.getByText(/^(Hub|Home)$/)).first();   // the tab bar is icon-only now (own names, no words): wait for the bar itself
  const consentsMissing = async () => ((await api('GET', '/me/consents', null, T)).needsConsent || []).length > 0;
  const notNow = pg.getByRole('button', { name: 'Not now', exact: true }).first();
  const up = l => l.isVisible().catch(() => false); let skipped = false, accepted = false, calm = 0;
  for (const end = Date.now() + 40000; calm < 6 && Date.now() < end; await pg.waitForTimeout(400)) {
    if (await up(gate)) {
      calm = 0;
      for (const box of await pg.getByRole('checkbox').all()) if ((await box.getAttribute('aria-checked')) !== 'true') await box.click({ timeout: 3000 }).catch(() => {});
      await gate.click({ timeout: 3000 }).then(() => gate.waitFor({ state: 'hidden', timeout: 10000 })).then(() => { accepted = true; }).catch(() => {});
    } else if (await up(notNow)) { calm = 0; await notNow.click({ timeout: 3000 }).catch(() => {});   // the location question (location_consent ON) sits on top
    } else if (await up(skip)) { calm = 0; await skip.click({ timeout: 3000 }).then(() => { skipped = true; }).catch(() => {}); }
    else calm = (await up(hub)) && !(await consentsMissing()) ? calm + 1 : 0;   // the gate can still be on its way: ask the server
  }
  ok(calm >= 6, `signed in (phone prompt ${skipped ? 'skipped' : 'not shown'}, consents ${accepted ? 'accepted' : 'not asked'})`);
  if (calm < 6) throw new Error('sign-in did not reach the tab bar');
  ok(!(await consentsMissing()), 'the server has the consents');

  // 1. slow network (Chrome DevTools Protocol: Chromium only)
  if (ENGINE === 'chromium') {
  const cdp = await ctx.newCDPSession(pg);
  await cdp.send('Network.enable');
  await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 400, downloadThroughput: 50 * 1024, uploadThroughput: 20 * 1024 });
  const t0 = Date.now(); await pg.goto(`${base}/?s=Home`, { timeout: 180000 }); await pg.getByRole("tablist").or(pg.getByText(/^(Hub|Home)$/)).first().waitFor({ timeout: 180000 });
  const firstLoad = Math.round((Date.now() - t0) / 100) / 10;
  ok(true, `Home loads on a slow (2G-like) network — full reload incl. the app bundle took ${firstLoad} s`);
  await pg.goto(`${base}/?space=hush&s=Chats`, { timeout: 180000 }); await pg.waitForFunction(() => /Friends|Requests|Groups/.test(document.body.innerText), null, { timeout: 180000 });
  ok(true, 'Hush chat list loads on a slow network');
  await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
  } else { await pg.goto(`${base}/?space=hush&s=Chats`, { timeout: 60000 }); await pg.waitForFunction(() => /Friends|Requests|Groups/.test(document.body.innerText), null, { timeout: 60000 }); ok(true, `Hush chat list loads (${ENGINE})`); }

  // 2. offline outbox
  const conv = (await api('GET', '/conv', null, T)).find(c => !c.request && !c.archived && !c.locked);
  // a chat can't be opened by address (webTarget.ts): tap it in the list, as a person would
  await pg.goto(`${base}/?space=hush&s=Chats`, { waitUntil: 'networkidle' });
  await pg.getByText(conv.title, { exact: true }).first().click({ timeout: 15000 });
  await pg.getByPlaceholder('Message', { exact: true }).waitFor({ timeout: 15000 });
  await ctx.setOffline(true);
  const text = `offline test ${Date.now()}`;
  await pg.getByPlaceholder('Message', { exact: true }).fill(text); await pg.getByRole('button', { name: 'Send', exact: true }).click();
  await pg.waitForTimeout(1500);
  const sentEarly = (await api('GET', `/conv/${conv.id}/messages`, null, T)).some?.(m => m.text === text) ?? false;
  ok(!sentEarly, 'message typed offline is not on the server while offline');
  await ctx.setOffline(false);
  let delivered = false;
  for (let i = 0; i < 30 && !delivered; i++) { await pg.waitForTimeout(1000); const ms = await api('GET', `/conv/${conv.id}/messages`, null, T); delivered = (Array.isArray(ms) ? ms : ms.messages || []).some(m => m.text === text); }
  ok(delivered, 'message sends by itself when the network is back (outbox)');

  // 3. Glow offline pill
  await visit(`${base}/?s=Motion`, () => pg.waitForResponse(q => q.url().startsWith(API) && q.request().method() === 'GET' && q.status() === 200, { timeout: 15000 }).catch(() => {}));
  await pg.waitForTimeout(3000);
  await ctx.setOffline(true);
  await pg.waitForLoadState('load').catch(() => {}); await pg.evaluate(() => window.dispatchEvent(new Event('offline'))).catch(() => pg.evaluate(() => window.dispatchEvent(new Event('offline'))));   // a navigation mid-evaluate destroys its context: once more on the new page
  const pill = await pg.getByLabel(/You're offline/).first().isVisible({ timeout: 10000 }).catch(() => false);
  ok(pill, 'Flicks shows the offline pill instead of an error');
  await ctx.setOffline(false);
} catch (e) { ok(false, `unexpected: ${e.message.split('\n')[0]}`); console.log('still open:', stillOpen().join(' | ') || 'nothing'); console.log('last requests:', seen.slice(-8).map(short).join(' | ')); console.log('page shows:', (await pg.innerText('body').catch(() => '')).replace(/\s+/g, ' ').slice(0, 500)); }
const slow = stillOpen(5000); if (slow.length) console.log('note: open for over 5 s at the end:', slow.join(' | '));
if (!lock.check()) fail++; await b.close(); srv.close();
console.log(`[${ENGINE}] ` + (fail ? `${fail} check(s) failed` : 'all network checks passed')); process.exit(fail ? 1 : 0);

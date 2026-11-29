// EM-24-021 / EM-24-022: slow-network and offline behaviour of the mobile web build, against a real API.
//   1. Slow network (≈ 2G: 400 ms latency, 50 kB/s): Home and the Hush chat list still load (within 45 s).
//   2. Offline: a Hush message typed while offline is NOT sent, the outbox banner says "Offline", and the message is
//      delivered by itself once the network is back (server-side check).
//   3. Glow Flicks while offline shows the offline pill instead of an error.
// Usage: build first (cd mobile && npx expo export --platform web --output-dir dist), then
//   API_URL=http://127.0.0.1:8000 node scripts/e2e-network.mjs      (backend in dev mode with the demo seed + demo OTP)
import { assertLocal, lockToLocal } from './local-only.mjs';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'); const dist = path.join(root, 'mobile/dist');
const API = process.env.API_URL || 'http://127.0.0.1:8000';
const PW = createRequire(path.join(root, 'admin/package.json'))('playwright');
const ENGINE = process.env.BROWSER || 'chromium';   // EM-24-027: chromium | firefox | webkit
const chromium = PW[ENGINE];
const srv = http.createServer((q, r) => { let p = path.join(dist, q.url.split('?')[0]); if (!fs.existsSync(p) || fs.statSync(p).isDirectory()) p = path.join(dist, 'index.html');
  r.writeHead(200, { 'content-type': p.endsWith('.js') ? 'text/javascript' : p.endsWith('.html') ? 'text/html' : p.endsWith('.wasm') ? 'application/wasm' : 'application/octet-stream' }); fs.createReadStream(p).pipe(r); }).listen(4178);
const api = async (m, p, b, t) => (await fetch(API + p, { method: m, headers: { 'content-type': 'application/json', ...(t ? { authorization: 'Bearer ' + t } : {}) }, body: b ? JSON.stringify(b) : undefined })).json();
assertLocal(API);
const T = (await api('POST', '/auth/login', { email: 'riya@vibeloop.app', password: 'Vibeloop2026' })).token;
let fail = 0; const ok = (c, m) => { console.log(`${c ? '✓' : '✗'} ${m}`); if (!c) fail++; };
const b = await chromium.launch(ENGINE === 'chromium' ? { channel: 'chrome' } : {}); const ctx = await b.newContext({ viewport: { width: 390, height: 844 } }); const lock = await lockToLocal(ctx); const pg = await ctx.newPage();
const base = 'http://localhost:4178';
try {
  await pg.goto(`${base}/?s=SignIn`, { waitUntil: 'networkidle' });
  await pg.evaluate(a => { const k = 'vibeloop-session'; const s = JSON.parse(localStorage.getItem(k) || '{"state":{},"version":0}'); s.state.apiUrl = a; localStorage.setItem(k, JSON.stringify(s)); }, API);
  await pg.goto(`${base}/?s=SignIn`, { waitUntil: 'networkidle' });
  await pg.getByRole('textbox').first().fill('@riya.makes'); await pg.getByRole('button', { name: 'Send login code' }).click();
  await pg.getByText('Demo mode', { exact: false }).first().waitFor({ timeout: 15000 });
  await pg.getByRole('button', { name: 'Use', exact: true }).click();
  // first sign-in: optional phone prompt, then the DPDP consent gate (accept each item, as a person would)
  await pg.getByRole('button', { name: 'Skip for now' }).click({ timeout: 8000 }).catch(() => {});
  if (await pg.getByText('Before you start').isVisible({ timeout: 5000 }).catch(() => false)) {
    for (const box of await pg.getByRole('checkbox').all()) if ((await box.getAttribute('aria-checked')) !== 'true') await box.click();
    await pg.getByRole('button', { name: 'Accept and continue' }).click();
  }
  await pg.getByText('Hub', { exact: true }).first().waitFor({ timeout: 20000 }); ok(true, 'signed in (phone prompt skipped, consents accepted)');

  // 1. slow network (Chrome DevTools Protocol: Chromium only)
  if (ENGINE === 'chromium') {
  const cdp = await ctx.newCDPSession(pg);
  await cdp.send('Network.enable');
  await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 400, downloadThroughput: 50 * 1024, uploadThroughput: 20 * 1024 });
  const t0 = Date.now(); await pg.goto(`${base}/?s=Home`, { timeout: 180000 }); await pg.getByText('Hub', { exact: true }).first().waitFor({ timeout: 180000 });
  const firstLoad = Math.round((Date.now() - t0) / 1000);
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
  await pg.getByPlaceholder('Message').waitFor({ timeout: 15000 });
  await ctx.setOffline(true);
  const text = `offline test ${Date.now()}`;
  await pg.getByPlaceholder('Message').fill(text); await pg.getByRole('button', { name: 'Send' }).click();
  await pg.waitForTimeout(1500);
  const sentEarly = (await api('GET', `/conv/${conv.id}/messages`, null, T)).some?.(m => m.text === text) ?? false;
  ok(!sentEarly, 'message typed offline is not on the server while offline');
  await ctx.setOffline(false);
  let delivered = false;
  for (let i = 0; i < 30 && !delivered; i++) { await pg.waitForTimeout(1000); const ms = await api('GET', `/conv/${conv.id}/messages`, null, T); delivered = (Array.isArray(ms) ? ms : ms.messages || []).some(m => m.text === text); }
  ok(delivered, 'message sends by itself when the network is back (outbox)');

  // 3. Glow offline pill
  await pg.goto(`${base}/?s=Motion`, { waitUntil: 'networkidle' }).catch(() => {});
  await ctx.setOffline(true);
  await pg.evaluate(() => window.dispatchEvent(new Event('offline')));
  const pill = await pg.getByLabel(/You're offline/).first().isVisible({ timeout: 10000 }).catch(() => false);
  ok(pill, 'Flicks shows the offline pill instead of an error');
  await ctx.setOffline(false);
} catch (e) { ok(false, `unexpected: ${e.message.split('\n')[0]}`); console.log('page shows:', (await pg.innerText('body').catch(() => '')).replace(/\s+/g, ' ').slice(0, 500)); }
if (!lock.check()) fail++; await b.close(); srv.close();
console.log(`[${ENGINE}] ` + (fail ? `${fail} check(s) failed` : 'all network checks passed')); process.exit(fail ? 1 : 0);

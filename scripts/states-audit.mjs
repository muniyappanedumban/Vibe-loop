// EM-25-008/009/010 loading / empty / error states, checked on the real web build (not by reading code).
// Signs in, then opens every screen in mobile/src/navigation/routes.ts twice:
//   error mode  - every API call after sign-in answers 503 (server down)
//   slow mode   - every API call is held 4 s (loading)
// A screen FAILS when, in error mode, it crashes (uncaught page error), shows nothing, or shows raw junk
// ("undefined", "NaN", "[object Object]", a stack trace); or, in slow mode, shows nothing at all while it waits.
// Build first: cd mobile && EXPO_PUBLIC_API_URL=<api> npx expo export --platform web --output-dir dist
//   API_URL=http://127.0.0.1:8793 node scripts/states-audit.mjs [report.json]     (SCREENS=Home,Chats to limit)
import { assertLocal, lockToLocal } from './local-only.mjs';
import { onlyReachable } from './web-target.mjs';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'); const dist = path.join(root, 'mobile/dist');
const API = process.env.API_URL || 'http://127.0.0.1:8000'; assertLocal(API);
const { chromium } = createRequire(path.join(root, 'landing/package.json'))('playwright');
const srv = http.createServer((q, r) => { let p = path.join(dist, q.url.split('?')[0]); if (!fs.existsSync(p) || fs.statSync(p).isDirectory()) p = path.join(dist, 'index.html');
  r.writeHead(200, { 'content-type': p.endsWith('.js') ? 'text/javascript' : p.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); fs.createReadStream(p).pipe(r); }).listen(4191);
const base = 'http://localhost:4191';
const all = [...fs.readFileSync(path.join(root, 'mobile/src/navigation/routes.ts'), 'utf8').matchAll(/name: '([A-Za-z0-9]+)'(?:, folder: '[^']*')?(?:, query: '([^']*)')?/g)].map(m => ({ name: m[1], query: m[2] || '' }));
const only = process.env.SCREENS ? new Set(process.env.SCREENS.split(',')) : null;
const screens = onlyReachable(all.filter(s => !only || only.has(s.name)).filter(s => !['Onboarding', 'SignIn'].includes(s.name)), s => s.name, s => s.query);
const HUSH = /^(Chat|Chats|Friends|Vibes|Towns|Town|Hush|Call|Group|Channel|Status|MyCode|Starred|Lock)/;
const JUNK = /\bundefined\b|\bNaN\b|\[object Object\]|Traceback|TypeError:|at [A-Za-z]+ \(/;
const b = await chromium.launch({ channel: 'chrome' }); const ctx = await b.newContext({ viewport: { width: 390, height: 844 } }); const lock = await lockToLocal(ctx); const pg = await ctx.newPage();
let mode = 'pass'; let errs = [];
pg.on('pageerror', e => errs.push(String(e.message).slice(0, 120)));
await pg.route(`${API}/**`, async route => {
  if (mode === 'error') return route.fulfill({ status: 503, contentType: 'application/json', body: '{"detail":"Service unavailable"}' });
  if (mode === 'slow') { await new Promise(r => setTimeout(r, 4000)); return route.continue().catch(() => {}); }
  return route.continue();
});
const out = {}; const fails = [];
try {
  await pg.goto(`${base}/?s=SignIn`, { waitUntil: 'networkidle' });
  await pg.getByRole('textbox').first().fill('@riya.makes'); await pg.getByRole('button', { name: 'Send login code' }).click();
  await pg.getByText('Demo mode', { exact: false }).first().waitFor({ timeout: 15000 }); await pg.getByRole('button', { name: 'Use', exact: true }).click();
  await pg.getByRole('button', { name: 'Skip for now' }).click({ timeout: 8000 }).catch(() => {});
  if (await pg.getByText('Before you start').isVisible({ timeout: 5000 }).catch(() => false)) {
    for (const box of await pg.getByRole('checkbox').all()) if ((await box.getAttribute('aria-checked')) !== 'true') await box.click();
    await pg.getByRole('button', { name: 'Accept and continue' }).click();
  }
  await pg.getByText('Hub', { exact: true }).first().waitFor({ timeout: 20000 });
  const text = async () => (await pg.evaluate(() => document.body.innerText || '')).trim();
  for (const s of screens) {
    const url = `${base}/?space=${HUSH.test(s.name) ? 'hush' : 'glow'}&s=${s.name}${s.query ? '&' + s.query : ''}`; const r = {};
    for (const m of ['error', 'slow']) {
      mode = m; errs = [];
      await pg.goto(url, { waitUntil: 'domcontentloaded', timeout: 20000 }).catch(() => {});
      await pg.waitForTimeout(m === 'slow' ? 1200 : 2500);
      const t = await text();
      const signedOut = /Send login code/.test(t);
      const problem = signedOut ? 'signed out (session lost on error)' : errs.length ? `crash: ${errs[0]}` : t.length < 3 ? 'blank' : (m === 'error' && JUNK.test(t)) ? `junk: ${t.match(JUNK)[0]}` : null;
      if (m === 'error' && process.env.SHOW) console.log(`--- ${s.name} [error]: ${t.replace(/\s+/g, ' ').slice(0, 160)}`);
      r[m] = problem || 'ok'; if (problem) fails.push(`${s.name} [${m}] ${problem}`);
    }
    mode = 'pass'; out[s.name] = r;
  }
} finally { if (!lock.check()) { await b.close(); process.exit(2); } await b.close(); srv.close(); }
const n = Object.keys(out).length;
console.log(`checked ${n} screens x 2 modes; ${fails.length} problems; ${Object.values(out).filter(r => r.error === 'ok' && r.slow === 'ok').length} screens fine in both`);
for (const f of fails) console.log('  ' + f);
if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify({ screens: out, fails }, null, 1));
process.exit(fails.length ? 1 : 0);

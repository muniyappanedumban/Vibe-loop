// EM-24-024 / EM-25-011: accessibility audit of the app's web build with axe-core (WCAG 2.2 A/AA rules).
// Signs in through the real screens, opens every screen in mobile/src/navigation/routes.ts (or SCREENS=Home,Chats,...)
// in Glow or Hush, runs axe, and prints violations grouped by rule with the screens affected. Writes a JSON report.
// Build first: cd mobile && EXPO_PUBLIC_API_URL=<api> npx expo export --platform web --output-dir dist
//   API_URL=http://127.0.0.1:8000 node scripts/a11y-app.mjs [report.json]
import { assertLocal, lockToLocal } from './local-only.mjs';
import { onlyReachable } from './web-target.mjs';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'); const dist = path.join(root, 'mobile/dist');
const API = process.env.API_URL || 'http://127.0.0.1:8000'; assertLocal(API);
const req = createRequire(path.join(root, 'landing/package.json'));
const { chromium } = req('playwright'); const { default: AxeBuilder } = req('@axe-core/playwright');
const srv = http.createServer((q, r) => { let p = path.join(dist, q.url.split('?')[0]); if (!fs.existsSync(p) || fs.statSync(p).isDirectory()) p = path.join(dist, 'index.html');
  r.writeHead(200, { 'content-type': p.endsWith('.js') ? 'text/javascript' : p.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); fs.createReadStream(p).pipe(r); }).listen(4190);
const base = 'http://localhost:4190';
const all = [...fs.readFileSync(path.join(root, 'mobile/src/navigation/routes.ts'), 'utf8').matchAll(/name: '([A-Za-z0-9]+)'(?:, folder: '[^']*')?(?:, query: '([^']*)')?/g)].map(m => ({ name: m[1], query: m[2] || '' }));
const only = process.env.SCREENS ? new Set(process.env.SCREENS.split(',')) : null;
const screens = onlyReachable(all.filter(s => !only || only.has(s.name)).filter(s => !['Onboarding', 'SignIn'].includes(s.name)), s => s.name, s => s.query);
const HUSH = /^(Chat|Chats|Friends|Vibes|Towns|Town|Hush|Call|Group|Channel|Status|MyCode|Starred|Lock)/;
const b = await chromium.launch({ channel: 'chrome' }); const ctx = await b.newContext({ viewport: { width: 390, height: 844 } }); const lock = await lockToLocal(ctx); const pg = await ctx.newPage();
const byRule = {}; const perScreen = {}; let scanned = 0;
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
  for (const s of screens) {
    const space = HUSH.test(s.name) ? 'hush' : 'glow';
    try {
      await pg.goto(`${base}/?space=${space}&s=${s.name}${s.query ? '&' + s.query : ''}`, { waitUntil: 'networkidle', timeout: 20000 });
      await pg.waitForTimeout(400);
      const r = await new AxeBuilder({ page: pg }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
      scanned++; perScreen[s.name] = r.violations.map(v => v.id);
      for (const v of r.violations) for (const n of v.nodes.slice(0, 3)) n.html += ' ⟶ text: ' + await pg.evaluate(sel => (document.querySelector(sel)?.textContent || '').slice(0, 80), n.target[0]).catch(() => '?');
      for (const v of r.violations) { const e = byRule[v.id] ??= { impact: v.impact, help: v.help, screens: new Set(), nodes: 0 }; e.screens.add(s.name); e.nodes += v.nodes.length; (e.samples ??= []).length < 40 && e.samples.push(...v.nodes.slice(0, 3).map(n => ({ screen: s.name, html: n.html.slice(0, Number(process.env.HTML_LEN || 200)), why: (n.failureSummary || '').split('\n').slice(1, 2).join('').trim().slice(0, 140) }))); }
    } catch (e) { perScreen[s.name] = [`could not open: ${e.message.split('\n')[0].slice(0, 80)}`]; }
  }
} finally { if (!lock.check()) { await b.close(); process.exit(2); } await b.close(); srv.close(); }
const rules = Object.entries(byRule).sort((a, c) => c[1].screens.size - a[1].screens.size);
console.log(`scanned ${scanned}/${screens.length} screens; ${rules.length} distinct WCAG rules violated; ${Object.values(perScreen).filter(v => !v.length).length} screens with no violations`);
for (const [id, e] of rules) console.log(`${e.impact?.padEnd(8)} ${id.padEnd(28)} ${String(e.screens.size).padStart(3)} screens ${String(e.nodes).padStart(5)} elements — ${e.help}`);
if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify({ scanned, rules: Object.fromEntries(rules.map(([k, e]) => [k, { ...e, screens: [...e.screens] }])), perScreen }, null, 1));

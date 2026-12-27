// EM-24-024 / EM-25-011: accessibility audit of the app's web build with axe-core (WCAG 2.2 A/AA rules).
// Signs in through the real screens, opens every screen in mobile/src/navigation/routes.ts (or SCREENS=Home,Chats,...)
// in Glow or Hush, runs axe, and prints violations grouped by rule with the screens affected. Writes a JSON report.
// Build first: cd mobile && EXPO_PUBLIC_API_URL=<api> npx expo export --platform web --output-dir dist
//   API_URL=http://127.0.0.1:8000 node scripts/a11y-app.mjs [report.json]     (WIDTH=320 TEXT=xl: narrow phone, large text)
import { assertLocal, lockToLocal } from './local-only.mjs';
import { onlyReachable } from './web-target.mjs';
import { pastTheEdge, goByTapping, phone, signInWeb, signOutWeb, tappedPages, wearText } from './web-sign-in.mjs';
import { distFile } from './dist-file.mjs';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'); const dist = path.join(root, 'mobile/dist');
const API = process.env.API_URL || 'http://127.0.0.1:8000'; assertLocal(API);
const req = createRequire(path.join(root, 'landing/package.json'));
const { chromium } = req('playwright'); const { default: AxeBuilder } = req('@axe-core/playwright');
const srv = http.createServer((q, r) => { const p = distFile(dist, q.url);
  r.writeHead(200, { 'content-type': p.endsWith('.js') ? 'text/javascript' : p.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); fs.createReadStream(p).pipe(r); }).listen(4190);
const base = 'http://localhost:4190';
const all = [...fs.readFileSync(path.join(root, 'mobile/src/navigation/routes.ts'), 'utf8').matchAll(/name: '([A-Za-z0-9]+)'(?:, folder: '[^']*')?(?:, query: '([^']*)')?/g)].map(m => ({ name: m[1], query: m[2] || '' }));
const only = process.env.SCREENS ? new Set(process.env.SCREENS.split(',')) : null;
const SAMPLES = Math.min(50, Number(process.env.SAMPLES || 3));      // elements kept per rule and screen (SAMPLES=50 to read every mark of one screen)
const tapped = tappedPages(only); const byTap = new Set(tapped.map(s => s.name));
const screens = onlyReachable(all.filter(s => !only || only.has(s.name)).filter(s => !byTap.has(s.name)).filter(s => !['Onboarding', 'SignIn'].includes(s.name)), s => s.name, s => s.query).concat(tapped);
const HUSH = /^(Chat|Chats|Friends|Vibes|Towns|Town|Hush|Call|Group|Channel|Status|MyCode|Starred|Lock)/;
const b = await chromium.launch({ channel: 'chrome' }); const ctx = await b.newContext({ viewport: phone }); await wearText(ctx); const lock = await lockToLocal(ctx); const pg = await ctx.newPage();
const wide = {}; const byRule = {}; const perScreen = {}; let scanned = 0;
try {
  await signInWeb(pg, base, API);
  for (const s of screens) {
    const space = HUSH.test(s.name) ? 'hush' : 'glow';
    try {
      if (s.taps) await goByTapping(pg, base, s.taps); else await pg.goto(`${base}/?space=${space}&s=${s.name}${s.query ? '&' + s.query : ''}`, { waitUntil: 'networkidle', timeout: 20000 });
      await pg.waitForTimeout(400);
      const r = await new AxeBuilder({ page: pg }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
      const past = await pastTheEdge(pg); if (past.length) wide[s.name] = past;
      scanned++; perScreen[s.name] = r.violations.map(v => v.id);
      for (const v of r.violations) for (const n of v.nodes.slice(0, SAMPLES)) n.html += ' ⟶ text: ' + await pg.evaluate(sel => (document.querySelector(sel)?.textContent || '').slice(0, 80), n.target[0]).catch(() => '?');
      for (const v of r.violations) { const e = byRule[v.id] ??= { impact: v.impact, help: v.help, screens: new Set(), nodes: 0 }; e.screens.add(s.name); e.nodes += v.nodes.length; (e.samples ??= []).length < 40 * SAMPLES && e.samples.push(...v.nodes.slice(0, SAMPLES).map(n => ({ screen: s.name, html: n.html.slice(0, Number(process.env.HTML_LEN || 200)), why: (n.failureSummary || '').split('\n').slice(1, 2).join('').trim().slice(0, 140) }))); }
    } catch (e) { perScreen[s.name] = [`could not open: ${e.message.split('\n')[0].slice(0, 80)}`]; }
  }
} finally { if (!lock.check()) { await b.close(); process.exit(2); } await signOutWeb(pg, API); await b.close(); srv.close(); }
const rules = Object.entries(byRule).sort((a, c) => c[1].screens.size - a[1].screens.size);
console.log(`scanned ${scanned}/${screens.length} screens; ${rules.length} distinct WCAG rules violated; ${Object.values(perScreen).filter(v => !v.length).length} screens with no violations`);
for (const [id, e] of rules) console.log(`${e.impact?.padEnd(8)} ${id.padEnd(28)} ${String(e.screens.size).padStart(3)} screens ${String(e.nodes).padStart(5)} elements — ${e.help}`);
for (const [n, l] of Object.entries(wide)) console.log(`past the edge at ${phone.width}: ${n}: ${l.join(' | ')}`);
if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify({ scanned, rules: Object.fromEntries(rules.map(([k, e]) => [k, { ...e, screens: [...e.screens] }])), perScreen, wide }, null, 1));

// Accessibility (axe WCAG 2.2 AA) of the signed-in Adworks screens, light and dark, with the API stubbed in the browser.
// A screen that did not render (no heading) counts as a failure, so a skeleton can't pass. Usage: node web/test/axe.e2e.mjs (dev server on :5393)
import { chromium } from 'playwright'; import AxeBuilder from '@axe-core/playwright';
const base = 'http://127.0.0.1:5393/ads'; const b = await chromium.launch(); let bad = 0, scans = 0;
for (const scheme of ['light', 'dark']) {
  const ctx = await b.newContext({ colorScheme: scheme }); const p = await ctx.newPage(); p.on('pageerror', e => { console.log('PAGEERR', scheme, String(e).slice(0, 160)); bad++; });
  await p.addInitScript(() => { if (location.protocol.startsWith('http')) sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'); });
  await p.route('http://localhost:8787/**', r => { const path = new URL(r.request().url()).pathname;
    const body = path === '/business/leads' ? { leads: [], retentionDays: 90 } : path === '/business/campaigns/templates' ? { templates: [] } : path === '/me' ? { handle: '@d', name: 'D' } : path === '/business/account' ? { id: 'a', businessName: 'Demo', status: 'verified', wallet: 100000, at: 0, policy: { minBudget: 1, minTopup: 1, cpmRate: 1, placements: [] } } : [];
    r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(body) }); });
  for (const route of ['/', '/campaigns', '/billing', '/leads', '/settings']) {
    await p.goto('about:blank'); await p.goto(base + '/#' + route, { waitUntil: 'networkidle' }); await p.waitForTimeout(300); if (!(await p.locator('main h1, main h2').count())) { console.log('NOT RENDERED', scheme, route); bad++; } scans++;
    const r = await new AxeBuilder({ page: p }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
    if (r.violations.length) { bad += r.violations.length; console.log(scheme, route, r.violations.map(v => v.id).join(' ')); } }
  await ctx.close(); }
await b.close(); console.log('scans', scans, 'violations', bad);

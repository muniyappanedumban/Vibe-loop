// Ads Manager Learn tab (R54 O): hidden while adworks.learn is off; shows help-centre guides as plain text when on. API stubbed in the browser.
// Usage: node web/test/learn.e2e.mjs <preview base>/ads   (needs playwright)
import { chromium } from 'playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, ''); let fail = 0;
const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
const b = await chromium.launch();
async function run(on) {
  const p = await b.newPage(); p.on('pageerror', e => { console.log('PAGE ERROR', String(e)); fail++; });
  await p.addInitScript(() => sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'));
  await p.route(/:8787\//, r => { const u = new URL(r.request().url()); const j = (x, s = 200) => r.fulfill({ status: s, contentType: 'application/json', body: JSON.stringify(x) });
    if (u.pathname === '/me') return j({ handle: '@d', name: 'D' });
    if (u.pathname === '/app-config') return j({ features: on ? { 'adworks.learn': true } : {} });
    if (u.pathname === '/business/account') return j({ id: 'a', businessName: 'Demo', status: 'verified', wallet: 0, at: 0, policy: { minBudget: 100, minTopup: 100, cpmRate: 1, placements: ['feed'] } });
    if (u.pathname === '/support/help/home') return j({ categories: [{ id: 'ads-learn', name: 'Ads Manager Learning Centre', articles: [{ slug: 'first-ad', title: 'Create your first ad', summary: 'Objective to schedule' }] }, { id: 'billing', name: 'Billing', articles: [{ slug: 'b', title: 'Invoices' }] }] });
    if (u.pathname === '/support/help/first-ad') return j({ title: 'Create your first ad', body: 'Pick an objective.\n\n- Audience\n- Budget\n\n<img src=x onerror=alert(1)>' });
    return j([]); });
  await p.goto(base + '/#/', { waitUntil: 'networkidle' });
  const nav = await p.locator('nav a', { hasText: 'Learn' }).count();
  if (!on) { ok(nav === 0, 'switch OFF: no Learn in the menu'); await p.goto(base + '/#/learn', { waitUntil: 'networkidle' }); ok(!(await p.getByRole('heading', { name: 'Learn' }).count()), 'switch OFF: /learn shows the dashboard, not the guides'); }
  else {
    ok(nav === 1, 'switch ON: Learn in the menu'); await p.locator('nav a', { hasText: 'Learn' }).click();
    await p.locator('main h2', { hasText: 'Ads Manager Learning Centre' }).waitFor();      // the help-centre answer has arrived (no race)
    ok(await p.locator('main h2').allInnerTexts().then(h => h.join('|')) === 'Ads Manager Learning Centre' && !(await p.locator('main').getByText('Invoices').count()), 'only the Learn categories are listed');
    await p.getByRole('link', { name: 'Create your first ad' }).click(); await p.getByText('Pick an objective.').waitFor();
    ok(await p.locator('article li').count() === 2, 'lists render as lists');
    ok(await p.getByText('<img src=x onerror=alert(1)>').isVisible() && !(await p.locator('article img').count()), 'article HTML is shown as text, never run');
  }
  await p.close();
}
await run(false); await run(true); await b.close();
console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

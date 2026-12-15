// R71 Ads Manager AI section: hidden while adworks.ai is off; on, shows server suggestions with reasons, never applies them. API stubbed.
// Usage: node web/test/ai.e2e.mjs <preview base>/ads   (needs playwright)
import { chromium } from 'playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, ''); let fail = 0;
const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
const b = await chromium.launch();
async function run(on) {
  const p = await b.newPage(); p.on('pageerror', e => { console.log('PAGE ERROR', String(e)); fail++; }); const writes = [];
  await p.addInitScript(() => sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'));
  await p.route(/:8787\//, r => { const u = new URL(r.request().url()); const j = x => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(x) });
    if (r.request().method() !== 'GET') writes.push(u.pathname);
    if (u.pathname === '/me') return j({ handle: '@d', name: 'D' });
    if (u.pathname === '/app-config') return j({ features: on ? { 'adworks.ai': true } : {} });
    if (u.pathname === '/business/account') return j({ id: 'a', businessName: 'Demo', status: 'verified', wallet: 0, at: 0, policy: { minBudget: 100, minTopup: 100, cpmRate: 1, placements: ['feed'] } });
    if (u.pathname === '/business/campaigns') return j([{ id: 'c1', name: 'Morning brew', status: 'active', type: 'post', objective: 'reach', pricing: 'cpm', budget: 200000, spent: 1000, remaining: 199000, impressions: 10, clicks: 1, ctr: 0.1, startAt: 0, endAt: 1, targeting: {}, placements: ['feed'], at: 0 }]);
    if (u.pathname === '/business/campaigns/c1/suggestions') return j({ enabled: true, items: [
      { kind: 'budget', title: 'Raise the daily cap a little', explain: 'Spending stops by 2 pm most days.', value: '₹600 / day', confidence: 0.85, model: { name: 'budget', version: 3 } },
      { kind: 'health', title: 'Campaign health: good', explain: 'Clicks are steady this week.' },
      { kind: 'quality', title: '<b>bold</b>', explain: 'Text is shown as text.' }] });
    return j([]); });
  await p.goto(base + '/#/', { waitUntil: 'networkidle' });
  const nav = await p.locator('nav a', { hasText: 'Ad suggestions' }).count();
  if (!on) ok(nav === 0, 'switch OFF: no Ad suggestions in the menu');
  else {
    ok(nav === 1, 'switch ON: Ad suggestions in the menu'); await p.locator('nav a', { hasText: 'Ad suggestions' }).click();
    await p.getByText('Campaign health: good').waitFor();
    const titles = await p.locator('ul.ai h2').allInnerTexts();
    ok(titles[0] === 'Campaign health: good', 'health comes first');
    ok(await p.getByText('Spending stops by 2 pm most days.').isVisible() && await p.getByText('Fairly sure').isVisible(), 'each suggestion shows its reason and how sure it is');
    ok(await p.getByText('<b>bold</b>').isVisible(), 'server text is shown as text');
    ok(writes.length === 0, 'nothing is applied: no write requests');
  }
  await p.close();
}
await run(false); await run(true); await b.close();
console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

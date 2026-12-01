// Ads location picker (owner #53): find a place by name, add its state / PIN. API stubbed in the browser (no backend).
// Usage: node web/test/placeSearch.e2e.mjs <dev base>/ads   (needs playwright)
import { chromium } from 'playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, ''); let fail = 0;
const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1280, height: 900 } }); p.on('pageerror', e => { console.log('PAGE ERROR', String(e)); fail++; });
await p.addInitScript(() => sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'));
await p.route('http://localhost:8787/**', r => { const u = new URL(r.request().url()); const j = (x, s = 200) => r.fulfill({ status: s, contentType: 'application/json', body: JSON.stringify(x) });
  if (u.pathname === '/me') return j({ handle: '@d', name: 'D' });
  if (u.pathname === '/business/account') return j({ id: 'a', businessName: 'Demo', status: 'verified', wallet: 100000, at: 0, policy: { minBudget: 100, minTopup: 100, cpmRate: 1, placements: ['feed'] } });
  if (u.pathname === '/geo/states') return j([{ code: 'TN', name: 'Tamil Nadu' }, { code: 'KA', name: 'Karnataka' }]);
  if (u.pathname === '/places/search') return j({ items: [{ name: 'Brigade Road', address: 'Brigade Rd, Bengaluru, Karnataka 560025' }, { name: 'Somewhere', address: 'Unknown' }], provider: 'x' });
  if (u.pathname === '/business/campaigns/templates') return j({ templates: [] });
  return j([]); });
await p.goto(base + '/#/campaigns/new', { waitUntil: 'networkidle' });
await p.getByRole('tab', { name: /advanced/i }).click();      // Quick setup skips the Audience step
for (let i = 0; i < 2 && !(await p.getByText('Location, language, app version and hours').count()); i++) {
  const name = p.locator('input').first(); if (await name.inputValue() === '') await name.fill('Test campaign');
  await p.getByRole('button', { name: 'Next' }).click(); await p.waitForTimeout(300);
}
await p.getByText('Location, language, app version and hours').click();
await p.getByLabel('Place name').fill('Brigade'); await p.getByRole('button', { name: 'Search' }).click();
await p.getByText('Brigade Road').waitFor();
ok(await p.getByRole('button', { name: 'Add Karnataka' }).isVisible() && await p.getByRole('button', { name: 'Add PIN 560025' }).isVisible(), 'a found place offers its state and its PIN');
ok(await p.getByText('no state or PIN in this result').isVisible(), 'a place without them says so');
ok(!(await p.getByText('provider').count()), "the lookup's provider is never shown");
await p.getByRole('button', { name: 'Add Karnataka' }).click(); await p.getByRole('button', { name: 'Add PIN 560025' }).click();
ok(/KA/.test(await p.getByLabel('Only these states').inputValue()) && /560025/.test(await p.getByLabel('Only these PIN codes').inputValue()), 'adding fills the same state and PIN fields the server takes');
ok(!(await p.getByText(/radius|km|miles/i).count()), 'no radius control (not available server-side; owner item)');
await b.close(); console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

// Ads location picker (owner #53): find a place by name, add its state / PIN; radius / map area only when VibeLoop switched it on (R46).
// API stubbed in the browser (no backend). Runs twice: radius policy OFF (default) and ON.
// Usage: node web/test/placeSearch.e2e.mjs <dev base>/ads   (needs playwright)
import { chromium } from 'playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, ''); let fail = 0;
const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
async function run(radius) {
  console.log(radius ? '-- radius ON' : '-- radius OFF (default)');
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1280, height: 900 } }); p.on('pageerror', e => { console.log('PAGE ERROR', String(e)); fail++; });
await p.addInitScript(() => sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'));
await p.route('http://localhost:8787/**', r => { const u = new URL(r.request().url()); const j = (x, s = 200) => r.fulfill({ status: s, contentType: 'application/json', body: JSON.stringify(x) });
  if (u.pathname === '/me') return j({ handle: '@d', name: 'D' });
  if (u.pathname === '/business/account') return j({ id: 'a', businessName: 'Demo', status: 'verified', wallet: 100000, at: 0, policy: { minBudget: 100, minTopup: 100, cpmRate: 1, placements: ['feed'], ...(radius ? { radius: { enabled: true, minKm: 15, maxKm: 50 } } : {}) } });
  if (u.pathname === '/geo/states') return j([{ code: 'TN', name: 'Tamil Nadu' }, { code: 'KA', name: 'Karnataka' }]);
  if (u.pathname === '/places/search') return j({ items: [{ name: 'Brigade Road', address: 'Brigade Rd, Bengaluru, Karnataka 560025', lat: 12.97, lng: 77.6 }, { name: 'Somewhere', address: 'Unknown', lat: 13, lng: 77 }], provider: 'x' });
  if (u.pathname === '/business/campaigns/templates') return j({ templates: [] });
  return j([]); });
await p.goto(base + '/#/campaigns/new', { waitUntil: 'networkidle' });
await p.getByRole('tab', { name: /advanced/i }).click();      // Quick setup skips the Audience step
for (let i = 0; i < 2 && !(await p.getByText('Location, language, app version and hours').count()); i++) {
  const name = p.locator('input').first(); if (await name.inputValue() === '') await name.fill('Test campaign');
  await p.getByRole('button', { name: 'Next' }).click(); await p.waitForTimeout(300);
}
await p.getByText('Location, language, app version and hours').click();
await p.getByLabel('Search location').fill('Brigade');
await p.getByText('Brigade Road').waitFor();
if (!radius) ok(await p.getByRole('button', { name: 'Add Karnataka' }).isVisible() && await p.getByRole('button', { name: 'Add PIN 560025' }).isVisible(), 'a found place offers its state and its PIN');
if (!radius) ok(await p.getByText('no state or PIN in this result').isVisible(), 'a place without them says so');
ok(!(await p.getByText('provider').count()), "the lookup's provider is never shown");
if (!radius) {
await p.getByRole('button', { name: 'Add Karnataka' }).click(); await p.getByLabel('Search location').fill('Brigade'); await p.getByText('Brigade Road').waitFor(); await p.getByRole('button', { name: 'Add PIN 560025' }).click();
await p.getByText('Type codes instead').click();
ok(/KA/.test(await p.getByLabel('Only these states').inputValue()) && /560025/.test(await p.getByLabel('Only these PIN codes').inputValue()), 'adding fills the same state and PIN fields the server takes');
ok(!(await p.getByText('Area around a place (radius)').count()) && !(await p.getByText('Or a map area').count()) && !(await p.getByRole('button', { name: 'Around here' }).count()), 'radius OFF: no radius, map area or "Around here"');
} else {
ok(await p.getByText('Area around a place (radius)').isVisible() && await p.getByText('Or a map area (corner points)').isVisible(), 'radius ON: radius and map-area pickers shown');
await p.getByRole('button', { name: 'Around here' }).first().click();
const range = p.locator('input[type=range]').first(); ok(await range.getAttribute('min') === '15' && await range.getAttribute('max') === '50' && await range.inputValue() === '15', "the slider follows VibeLoop's km limits (15–50) and a place picked starts at 15, not 10");
}
await b.close();

}
await run(false); await run(true);
console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

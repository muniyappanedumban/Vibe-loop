// Campaign results by time window (R53, approved 2 Dec). Hidden on a server without windows; switches windows on one with them. API stubbed.
// Usage: node web/test/windows.e2e.mjs <preview base>/ads   (needs playwright)
import { chromium } from 'playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, ''); let fail = 0;
const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
const b = await chromium.launch();
const camp = { id: 'c1', name: 'Morning brew', status: 'active', spent: 64000, budget: 200000, remaining: 136000, impressions: 8120, reach: 5000, clicks: 214, ctr: 0.026, refunded: 0, targeting: { countries: ['IN'] }, placements: ['feed'], startAt: 0, endAt: 1, pricing: 'cpm', metricsNote: '', creative: {}, byDay: [], byPlacement: [] };
async function run(windows) {
  const p = await b.newPage(); p.on('pageerror', e => { console.log('PAGE ERROR', String(e)); fail++; }); const asked = [];
  await p.addInitScript(() => sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'));
  await p.route(/:8787\//, r => { const u = new URL(r.request().url()); const j = x => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(x) });
    if (u.pathname === '/me') return j({ handle: '@d', name: 'D' });
    if (u.pathname === '/business/account') return j({ id: 'a', businessName: 'Demo', status: 'verified', wallet: 0, at: 0, policy: { minBudget: 100, minTopup: 100, cpmRate: 1, placements: ['feed'] } });
    if (u.pathname === '/business/campaigns/c1/report') { const w = u.searchParams.get('window'); if (w) asked.push(w);
      if (!windows || !w) return j(camp);
      return j({ ...camp, window: w, reach: w === '1h' ? null : 12004, impressions: 22800, frequency: 1.9, clicks: 412, videoViews: 8000, cpm: 13300, cpc: 780 }); }
    return j([]); });
  await p.goto(base + '/#/campaigns/c1', { waitUntil: 'networkidle' });
  if (!windows) ok(!(await p.getByRole('group', { name: 'Time window' }).count()), 'old server: no window view');
  else {
    ok(await p.getByRole('button', { name: '7 days' }).getAttribute('aria-pressed') === 'true' && await p.getByText('₹133').isVisible(), 'new server: 7 days shown with CPM in rupees');
    await p.getByRole('button', { name: 'Last hour' }).click(); await p.getByText(/too few people/).waitFor();
    ok(asked.includes('1h'), 'switching asks the server for that window');
    ok(await p.getByText(/too few people/).isVisible(), 'hidden reach says why instead of a number');
  }
  await p.close();
}
await run(false); await run(true); await b.close();
console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

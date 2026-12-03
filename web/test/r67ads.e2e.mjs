// R67 part 4 web: campaign price estimate, per-person daily cap, and what each lead cost. API stubbed in the browser.
// Usage: node web/test/r67ads.e2e.mjs <preview base>/ads   (needs playwright)
import { chromium } from 'playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, ''); let fail = 0;
const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
const now = Date.parse('2026-12-02T09:00:00+05:30');
const camp = { id: 'c1', name: 'Brew', type: 'post', objective: 'reach', status: 'active', pricing: 'cpm', budget: 200000, spent: 1000, remaining: 199000, impressions: 10, reach: 10, clicks: 1, ctr: 0.1, startAt: now, endAt: now + 864e6, targeting: {}, placements: ['feed'], at: now, refunded: 0, metricsNote: '', creative: {}, byDay: [], byPlacement: [] };
const b = await chromium.launch(); const p = await b.newPage(); p.on('pageerror', e => { console.log('PAGE ERROR', String(e)); fail++; });
const quotes = [], bids = [];
await p.addInitScript(() => sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'));
await p.route(/:8787\//, r => { const u = new URL(r.request().url()), path = u.pathname, m = r.request().method(); const j = x => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(x) });
  if (path === '/me') return j({ handle: '@d', name: 'D' });
  if (path === '/business/account') return j({ id: 'a', businessName: 'Demo', status: 'verified', wallet: 500000, at: 0, policy: { minBudget: 50000, minTopup: 100, cpmRate: 2000, placements: ['feed'] } });
  if (path === '/business/campaigns/quote') { const q = JSON.parse(r.request().postData()); quotes.push(q); return j({ ok: q.budget >= 50000, problems: q.budget >= 50000 ? [] : ['The minimum budget is ₹500'], pricing: 'cpm', budget: q.budget, days: 10, perDay: q.budget / 10, rate: { cpm: 2000 }, estImpressions: { min: 15000, max: 25000 }, gst: { applied: true, rateBps: 1800, taxable: 0, tax: 7627 }, lines: [{ label: 'Price per 1,000 people shown', amount: 2000 }, { label: 'Most it can spend', amount: q.budget }, { label: 'GST included', amount: 7627 }], notes: ['The rate is fixed when VibeLoop staff approve the campaign; until then it can change.'] }); }
  if (path === '/business/campaigns/c1/report') return j(camp);
  if (path === '/business/campaigns/c1/bid') { if (m === 'PUT') bids.push(JSON.parse(r.request().postData())); return j({ bidType: 'cpm', maxBid: 2000, freqCapPerDay: bids.length ? bids.at(-1).freqCapPerDay : 3, pacing: 'even' }); }
  if (path === '/lead-forms') return j([{ id: 'f1', name: 'Home visits', purpose: 'Visit', template: 'local_service', version: 1, fields: ['name'], status: 'active', responses: 2, at: now }]);
  if (path === '/lead-forms/f1/funnel') return j({ views: 40, responses: 2, duplicates: 0, remaining: null, byPlacement: [] });
  if (path === '/lead-forms/f1/responses') return j([{ id: 'r1', version: 1, answers: { name: 'Asha' }, status: 'new', at: now, billing: { billed: true, amount: 2500, reason: 'valid lead' } }, { id: 'r2', version: 1, answers: { name: 'Ravi' }, status: 'invalid', at: now, billing: { billed: false, amount: 0, reason: 'refunded: staff found it invalid' } }]);
  if (path === '/business/campaigns/templates') return j({ templates: [] });
  return j([]); });
// 1) estimate in the wizard
await p.goto(base + '/#/campaigns/new', { waitUntil: 'networkidle' });
await p.getByRole('tab', { name: /advanced/i }).click().catch(() => {});
for (let i = 0; i < 3 && !(await p.getByLabel('Total budget (₹) *').count()); i++) { const x = p.locator('input').first(); if (await x.inputValue() === '') await x.fill('Brew'); await p.getByRole('button', { name: 'Next' }).click(); await p.waitForTimeout(150); }
await p.getByLabel('Total budget (₹) *').fill('300'); await p.getByLabel('Starts (IST)').fill('2026-12-05T09:00'); await p.getByLabel('Ends (IST)').fill('2026-12-15T09:00');
await p.getByText('The minimum budget is ₹500').waitFor(); ok(true, 'below the minimum: the server says why, before saving');
await p.getByLabel('Total budget (₹) *').fill('2000'); await p.getByText('15,000–25,000').waitFor();
ok(quotes.at(-1).budget === 200000 && quotes.at(-1).startAt === Date.parse('2026-12-05T09:00:00+05:30'), 'quote asked in paise with IST dates');
ok(await p.getByText('GST included').isVisible() && await p.getByText(/fixed when VibeLoop staff approve/).isVisible(), 'estimate shows GST inside and says it is an estimate');
// 2) per-person daily cap
await p.goto(base + '/#/campaigns/c1', { waitUntil: 'networkidle' });
const cap = p.getByLabel('Times one person can see it in a day'); await cap.waitFor(); ok(await cap.inputValue() === '3', 'shows the effective cap');
await cap.fill('60'); ok(await p.getByRole('button', { name: 'Save' }).isDisabled(), 'over 50 cannot be saved');
await cap.fill('5'); await p.getByRole('button', { name: 'Save' }).click(); await p.waitForTimeout(300);
ok(bids.at(-1)?.freqCapPerDay === 5 && bids.at(-1)?.maxBid === 2000, 'saves the cap and keeps the rest of the bid');
// 3) what each lead cost
await p.goto(base + '/#/forms', { waitUntil: 'networkidle' }); await p.getByRole('button', { name: 'Open' }).first().click();
await p.getByText('Asha').waitFor().catch(() => {});
ok(await p.getByText('₹25').isVisible().catch(() => false) && await p.getByText(/Not charged · refunded/).isVisible().catch(() => false), 'each lead says what it cost and why');
await b.close(); console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

// R132/R135/R138 Ads Manager screens in a real browser: Trustcheck + advertiser kind, Studio creatives, Trusted Business seal, outcome
// billing (duplicate charge flagged), Advertiser ID, grievance block. API stubbed with vibeloop8/vibeloop2's shapes; every switch ON, then OFF.
// Usage: [PW_CHANNEL=chrome] node web/test/r132.e2e.mjs http://127.0.0.1:5393/ads [screenshot dir]
import { chromium } from 'playwright'; import AxeBuilder from '@axe-core/playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5393/ads').replace(/\/$/, ''); const shots = process.argv[3]; let fail = 0, viol = 0, scans = 0;
const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
const now = Date.now();
const camp = { id: 'c0', name: 'Morning buns', type: 'post', objective: 'reach', status: 'active', pricing: 'cpm', budget: 200000, dailyCap: null, spent: 64000, remaining: 136000, impressions: 22800, reach: 12000, clicks: 412, ctr: 0.018, startAt: now, endAt: now + 864e6, targeting: { countries: ['IN'], interests: ['food'] }, placements: ['feed'], at: now, refunded: 0, metricsNote: '', creative: {}, byDay: [], byPlacement: [], reviewNote: null,
  outcomes: { leads: 3, installs: 0, downloads: 0, billed: 3000, refunded: 0 } };
const ev = (id, key, d) => ({ id, kind: 'lead', ref: 'l' + id, amount: 1000, status: 'billed', at: now - d * 864e5, dedupKey: key });
const FLAGS = Object.fromEntries(['adsManager', 'adworks.trustcheck', 'adworks.advertiserType', 'adworks.studioCreatives', 'adworks.trustedSeal', 'adsOutcomeBilling', 'short_id'].map(k => [k, true]));
const b = await chromium.launch({ channel: process.env.PW_CHANNEL || undefined });
async function page({ on = true, width = 1280, scheme = 'light', token = true } = {}) {
  const ctx = await b.newContext({ colorScheme: scheme, reducedMotion: 'reduce', viewport: { width, height: 900 } }); const p = await ctx.newPage(); const calls = [];
  p.on('pageerror', e => { console.log('PAGEERR', String(e).slice(0, 200)); fail++; });
  if (token) await p.addInitScript(() => { if (location.protocol.startsWith('http')) sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'); });
  await p.route(/:8787\//, r => { const u = new URL(r.request().url()), path = u.pathname, m = r.request().method(); const j = (x, s = 200) => r.fulfill({ status: s, contentType: 'application/json', body: JSON.stringify(x) });
    calls.push([m, path, r.request().postData()]);
    if (path === '/app-config') return j({ features: on ? FLAGS : { adsManager: true }, limits: { outcomeDisputeDays: 7 } });
    if (path === '/me') return j({ handle: '@d', name: 'D', shortId: 'K7M2Q' });
    if (path === '/business/account') return j({ id: 'a', businessName: 'Lakshmi Bakery', status: 'verified', wallet: 250000, at: 0, trustedBusiness: true, trustcheckSlab: 'local', advertiserKind: 'business', policy: { minBudget: 100, minTopup: 100, cpmRate: 1, placements: ['feed'] } });
    if (path === '/speakup/grievance-officer') return j({ configured: false, ackHours: 24, resolveDays: 15, contacts: [] });
    if (path === '/trust/seals/catalogue') return j({ seals: [], lengths: [1], prices: { 'trust.trustcheck.local': 19900 }, notice: 'v1', noticeText: 'We use these documents only for this check.' });
    if (path === '/me/trust/docs') return j([{ id: 'd1', kind: 'pan', status: 'accepted' }]);
    if (path === '/trust/needs') return j({ purpose: 'ads_manager', items: [{ item: 'gstin', level: 'needed', have: false }] });   // a server that wrongly says Needed
    if (path === '/me/trust/checks') return j(m === 'POST' ? { id: 'k1', kind: 'trusted_business', slab: 'local', status: 'in_review', at: now } : []);
    if (path === '/business/studio-creatives') return j({ items: [{ id: 's1', title: 'Morning buns 15 s', madeWith: 'AutoCut', status: 'ready', ai: true }] });
    if (path === '/business/campaigns') return j([camp]);
    if (path === '/business/campaigns/c0/report') return j(camp);
    if (path === '/business/campaigns/c0/bid') return j({ bidType: 'cpl', maxBid: 1000, bidMin: { cpl: 500 } });
    if (path === '/business/campaigns/c0/billing-events') return j({ items: [ev('1', 'lead:x', 1), ev('2', 'lead:x', 1), ev('3', 'lead:y', 20)], next: null });
    if (path === '/business/creatives') return j({ items: [], next: null });
    return j([]); });
  return { p, ctx, calls };
}
const go = async (p, route) => { await p.goto('about:blank'); await p.goto(base + '/#' + route, { waitUntil: 'networkidle' }); await p.waitForTimeout(250); };
const wide = async (p, what) => ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `${what}: no sideways scroll`);
const shot = async (p, n) => { if (shots) await p.screenshot({ path: `${shots}/${n}.png`, fullPage: true }); };
const axe = async (p, what) => { scans++; const r = await new AxeBuilder({ page: p }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze(); viol += r.violations.length;
  if (r.violations.length) console.log('AXE', what, r.violations.map(v => `${v.id}: ${v.nodes.slice(0, 3).map(n => n.target.join(' ')).join(', ')}`).join(' | ')); };

for (const [scheme, width] of [['light', 1280], ['dark', 390]]) { const t = `${scheme}-${width}`; const { p, ctx, calls } = await page({ scheme, width });
  await go(p, '/trustcheck'); await shot(p, `trustcheck-${t}`); await wide(p, `trustcheck ${t}`); await axe(p, `trustcheck ${t}`);
  ok(/199/.test(await p.locator('[role=radio]', { hasText: 'Local' }).first().innerText()), 'Trustcheck: price comes from the price list (₹199)');
  ok(await p.getByText('Price not published yet').count() === 2, 'a slab with no published price shows no amount');
  ok(/Optional/.test(await p.locator('tr', { hasText: 'GSTIN' }).innerText()), 'GSTIN stays Optional even when the server says Needed');
  const box = await p.locator('[data-mscreen=Trustcheck] input[type=checkbox]').boundingBox(), lab = await p.locator('[data-mscreen=Trustcheck] label.check').boundingBox();
  ok(box && lab && box.width <= 30 && box.x - lab.x < 10, 'consent box sits at the start of its line');
  if (width > 900) { await p.locator('[data-mscreen=Trustcheck] input[type=checkbox]').check(); await p.getByRole('button', { name: /start trustcheck/i }).click(); await p.waitForTimeout(300);
    const c = calls.find(x => x[0] === 'POST' && x[1] === '/me/trust/checks'); const body = c && JSON.parse(c[2]); ok(body && body.consent === true && body.noticeVersion === 'v1' && body.slab === 'local' && body.docs[0] === 'd1', 'Start sends consent, notice version, slab and the vault document'); }
  await go(p, '/library'); await shot(p, `library-${t}`); await wide(p, `library ${t}`); await axe(p, `library ${t}`);
  ok(await p.locator('.ai-label').count() === 1, 'Studio creative carries "Made with AI"');
  await go(p, '/campaigns/c0'); await shot(p, `campaign-${t}`); await wide(p, `campaign ${t}`); await axe(p, `campaign ${t}`);
  ok(await p.getByText('Possible duplicate charge', { exact: true }).count() === 1, 'the second charge with one key is shown and flagged');
  ok(await p.getByRole('button', { name: /dispute/i }).count() === 2, 'two charges can be disputed; the 20-day-old one cannot');
  await go(p, '/profile'); await shot(p, `profile-${t}`); await wide(p, `profile ${t}`); await axe(p, `profile ${t}`);
  ok(await p.locator('[data-advertiser-id]', { hasText: 'K7M2Q' }).count() === 1, 'Advertiser ID on the profile');
  await go(p, '/support'); await shot(p, `support-${t}`); await wide(p, `support ${t}`); await axe(p, `support ${t}`);
  ok(/Have a complaint/.test(await p.locator('section[data-grievance]').innerText()), 'Help & support has the full grievance block');
  ok(await p.locator('footer[data-grievance]').count() === 1, 'and the footer has the short one'); await ctx.close(); }
{ const { p, ctx, calls } = await page({ on: false }); await go(p, '/profile'); ok(await p.locator('[data-advertiser-id], .seal').count() === 0, 'switches OFF: no Advertiser ID, no seal');
  await go(p, '/campaigns/c0'); ok(await p.getByText('Billed outcomes').count() === 0, 'switches OFF: no outcome billing');
  await go(p, '/library'); ok(!calls.some(c => /trust\/|studio-creatives|billing-events|\/bid$/.test(c[1]) && !/campaigns\/c0\/bid$/.test(c[1])), 'switches OFF: none of the new routes is called'); await ctx.close(); }
{ const { p, ctx } = await page({ token: false }); await go(p, '/'); await shot(p, 'signin'); await axe(p, 'signin'); ok(await p.locator('footer[data-grievance]').count() === 1 && await p.locator('footer[data-grievance] a[href="#/support"]').count() === 0, 'signed out: the grievance block is there, without a link that needs a sign-in'); await ctx.close(); }
await b.close(); ok(viol === 0, `axe: ${viol} violations in ${scans} scans`); console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

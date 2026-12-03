// R113 batch 4: lead stages (vibeloop5 23d605a16), creatives library paging and version history diffs (vibeloop8 bb793dc78).
// API stubbed in the browser with the servers' exact shapes, plus an older server (404 / no stage). axe (WCAG 2.2 AA) on the new states.
// Usage: node web/test/r113b4.e2e.mjs http://127.0.0.1:5393/ads [screenshot dir]
import { chromium } from 'playwright'; import AxeBuilder from '@axe-core/playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, ''); const shots = process.argv[3]; let fail = 0, scans = 0, viol = 0;
const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
const now = Date.parse('2026-12-02T09:00:00+05:30');
const camp = { id: 'c0', name: 'Diwali offer', type: 'post', objective: 'reach', status: 'active', pricing: 'cpm', budget: 200000, dailyCap: null, spent: 64000, remaining: 136000, impressions: 22800, reach: 12000, clicks: 412, ctr: 0.018, startAt: now, endAt: now + 864e6, targeting: { countries: ['IN'], interests: ['food'] }, placements: ['feed'], at: now, refunded: 0, metricsNote: '', creative: {}, byDay: [], byPlacement: [], reviewNote: null };
const acc = { id: 'a', businessName: 'Demo', status: 'verified', wallet: 250000, at: 0, policy: { minBudget: 100, minTopup: 100, cpmRate: 1, placements: ['feed'] } };
const cr = i => ({ id: 'cr' + i, format: 'image', title: 'Creative ' + i, body: 'Fresh filter coffee', cta: 'Learn more', url: 'https://example.com', status: 'approved', media: [] });
const b = await chromium.launch();
// opts: old = an older server (no stage, 404 on versions/creatives); role = /org myRole (null = no /org on this server); patch = PATCH status
async function page({ old = false, role = 'owner', patch = 200, scheme = 'light' } = {}) {
  const ctx = await b.newContext({ colorScheme: scheme, viewport: { width: 1280, height: 900 } }); const p = await ctx.newPage(); const calls = []; const errs = [];
  p.on('pageerror', e => { console.log('PAGEERR', String(e).slice(0, 160)); fail++; }); p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await p.addInitScript(() => { if (location.protocol.startsWith('http')) sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'); });
  await p.route(/:8787\//, async r => { const u = new URL(r.request().url()), path = u.pathname, m = r.request().method(); const j = (x, s = 200) => r.fulfill({ status: s, contentType: 'application/json', body: JSON.stringify(x) });
    calls.push([m, path + u.search, r.request().postData()]);
    if (path === '/app-config') return j({ features: {} });
    if (path === '/me') return j({ handle: '@d', name: 'D' });
    if (path === '/business/account') return j(acc);
    if (path === '/org') return role ? j({ orgId: 'o', name: 'Demo', businessStatus: 'verified', myRole: role, seats: 5, seatsUsed: 2, members: [], invites: [], verification: {} }) : j({ detail: 'Not Found' }, 404);
    if (path === '/business/campaigns') return j([camp]);
    if (path === '/business/campaigns/c0/report') return j(camp);
    if (path === '/business/campaigns/c0/creatives') return j([]);
    if (path === '/business/leads') return j({ leads: [{ id: 'l1', campaignId: 'c0', creativeId: 'cr1', fields: { name: 'Asha', phone: '+919876543210' }, at: now, ...(old ? {} : { stage: 'new' }) },
      { id: 'l2', campaignId: 'c0', creativeId: 'cr1', fields: { name: 'Ravi' }, at: now - 36e5, ...(old ? {} : { stage: 'won' }) }], retentionDays: 90 });
    if (path === '/business/leads/l1' && m === 'PATCH') { const st = JSON.parse(r.request().postData()).stage; return patch === 200 ? j({ id: 'l1', stage: st }) : j({ detail: 'no' }, patch); }
    if (old && (path === '/business/creatives' || path.endsWith('/versions'))) return j({ detail: 'Not Found' }, 404);
    if (path === '/business/creatives') { const before = u.searchParams.get('before');   // two pages: 2 creatives, then 1
      return j(before ? { items: [cr(3)], next: null } : { items: [cr(1), cr(2)], next: now - 1000 }); }
    if (path === '/business/campaigns/c0/versions') return j([
      { action: 'approved', note: '', by: 'VibeLoop review', at: now + 7200e3, snapshot: { ...camp, budget: 250000, status: 'approved', startAt: now + 864e5, targeting: { countries: ['IN'], interests: ['food', 'travel'] } } },
      { action: 'edited', note: 'Bigger budget', by: '@d', at: now + 3600e3, snapshot: { ...camp, budget: 250000, startAt: now + 864e5, targeting: { countries: ['IN'], interests: ['food', 'travel'] } } },
      { action: 'created', note: '', by: '@d', at: now, snapshot: camp }]);
    return j([]); });
  return { p, ctx, calls, errs };
}
const axe = async (p, what) => { scans++; const r = await new AxeBuilder({ page: p }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze(); viol += r.violations.length;
  if (r.violations.length) console.log('AXE', what, r.violations.map(v => `${v.id}: ${v.nodes.slice(0, 2).map(n => n.target.join(' ')).join(', ')}`).join(' | ')); };
const go = async (p, route) => { await p.goto('about:blank'); await p.goto(base + '/#' + route, { waitUntil: 'networkidle' }); await p.waitForTimeout(250); };
const shot = async (p, n) => { if (shots) await p.screenshot({ path: `${shots}/${n}.png`, fullPage: true }); };

// 1. Leads: owner changes a stage (shown only after the server saved it); 403 / 404 / 422 inline; members read-only; older server no column
{ const { p, ctx, calls } = await page(); await go(p, '/leads');
  ok(await p.locator('th', { hasText: 'Stage' }).count() === 1 && await p.locator('tbody .pill.stage').count() === 2, 'leads: Stage column with a pill per row');
  ok((await p.locator('tbody .pill.stage').allTextContents()).join(',') === 'New,Won', 'pills show the server stages');
  const sel = p.getByLabel(/Change stage of lead/).first(); await sel.selectOption('contacted'); await p.waitForTimeout(200);
  const pc = calls.find(c => c[0] === 'PATCH'); ok(pc && pc[1] === '/business/leads/l1' && JSON.parse(pc[2]).stage === 'contacted', 'PATCH /business/leads/l1 {stage}');
  ok(await p.locator('tbody .pill.stage').first().textContent() === 'Contacted', 'pill moves to the saved stage');
  await shot(p, '01-leads-owner-stage'); await axe(p, 'leads owner'); await ctx.close(); }
for (const [code, re] of [[403, /Only the business owner/], [404, /isn’t in your business account/], [422, /isn’t one VibeLoop accepts/]]) {
  const { p, ctx } = await page({ patch: code }); await go(p, '/leads');
  await p.getByLabel(/Change stage of lead/).first().selectOption('lost'); await p.waitForTimeout(200);
  ok(re.test(await p.locator('tbody [role="alert"]').first().textContent() ?? '') && await p.locator('tbody .pill.stage').first().textContent() === 'New', `PATCH ${code}: message inline, pill unchanged`);
  if (code === 403) { await shot(p, '02-leads-stage-403'); await axe(p, 'leads 403'); } await ctx.close(); }
{ const { p, ctx } = await page({ role: 'member' }); await go(p, '/leads');
  ok(await p.locator('tbody .pill.stage').count() === 2 && await p.locator('tbody select').count() === 0, 'team member: pills read-only, no picker');
  await shot(p, '03-leads-member-readonly'); await axe(p, 'leads member'); await ctx.close(); }
{ const { p, ctx } = await page({ role: null }); await go(p, '/leads');
  ok(await p.locator('tbody select').count() === 2, 'no /org on the server (single owner account): picker shown'); await ctx.close(); }
{ const { p, ctx, errs } = await page({ old: true }); await go(p, '/leads');
  ok(await p.locator('th', { hasText: 'Stage' }).count() === 0 && await p.locator('tbody .pill.stage').count() === 0, 'older server (no stage): no stage column');
  await go(p, '/library'); ok(/Your creatives are in each campaign/.test(await p.locator('[data-mscreen="Library"]').textContent()) && await p.locator('.cards').count() === 0 && await p.locator('[role="alert"]').count() === 0, 'older server: library 404 → a short note, no error');
  await go(p, '/campaigns/c0'); ok(await p.locator('h2', { hasText: 'History' }).count() === 0 && await p.locator('[role="alert"]').count() === 0, 'older server: versions 404 → history hidden, no error');
  ok(!errs.some(e => !/404|Failed to load resource/.test(e)), 'older server: no console errors beyond the 404s');
  await ctx.close(); }

// 2. Library: cards from GET /business/creatives, "Load more" sends before=next, stops when next is null
{ const { p, ctx, calls } = await page(); await go(p, '/library');
  ok(await p.locator('.cards > .card .creative__preview').count() === 2, 'library: first page shows 2 creative previews');
  ok(calls.some(c => c[1] === '/business/creatives?limit=60'), 'first page asks with a limit and no cursor');
  await p.getByRole('button', { name: 'Load more' }).click(); await p.waitForTimeout(250);
  ok(calls.some(c => c[1] === `/business/creatives?limit=60&before=${now - 1000}`), 'Load more passes next as before');
  ok(await p.locator('.cards > .card').count() === 3 && await p.getByRole('button', { name: 'Load more' }).count() === 0, 'second page appended; no Load more once next is null');
  await shot(p, '04-library-paged'); await axe(p, 'library'); await ctx.close(); }

// 3. Versions: newest first, by as given, changed fields only with before → after
for (const scheme of ['light', 'dark']) { const { p, ctx } = await page({ scheme }); await go(p, '/campaigns/c0');
  const rows = p.locator('[data-mscreen="Versions"] tbody tr'); const t = await rows.allTextContents();
  ok(t.length === 3 && t[0].startsWith('approved') && t[2].startsWith('created'), 'versions newest first');
  ok(t[0].includes('VibeLoop review') && t[1].includes('@d'), '"by" shown as given');
  ok(/Status.*active.*approved/.test(t[0]) && !/Budget/.test(t[0]), 'approval step: only status changed');
  ok(/Budget.*₹2,000.00.*₹2,500.00/.test(t[1]) && /Targeting · interests.*food.*food, travel/.test(t[1]) && /Start at.*2 Dec 2026.*IST.*3 Dec 2026.*IST/.test(t[1]), 'edit step: money in ₹, nested targeting, dates in IST');
  ok(/First version/.test(t[2]), 'oldest step: nothing to compare');
  await rows.first().scrollIntoViewIfNeeded(); await shot(p, `05-versions-diff-${scheme}`); await axe(p, `versions ${scheme}`); await ctx.close(); }

await b.close();
console.log(`axe scans ${scans}, violations ${viol}`);
console.log(fail || viol ? `${fail} FAILED, ${viol} axe violations` : 'all passed'); process.exit(fail || viol ? 1 : 0);

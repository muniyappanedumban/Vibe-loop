// R72 audit: visits the Ads Manager screens (API stubbed) and checks, for each of the 326 motion keys, that its element really exists on
// its screen, that it animates when switched on, and that nothing animates under reduced motion or when switched off.
// Usage: node web/test/motions.audit.mjs <preview base>/ads <out.json>
import { chromium } from 'playwright'; import fs from 'node:fs';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, ''); const out = process.argv[3];
const sel = JSON.parse(fs.readFileSync(new URL('../src/motion/selectors.json', import.meta.url), 'utf8'));
const cat = JSON.parse(fs.readFileSync(new URL('../src/motion/catalogue.json', import.meta.url), 'utf8'));
const ALL = Object.fromEntries(cat.map(m => [m.cfgKey, true]));
const BUCKET = fs.readFileSync(new URL('../src/audience.ts', import.meta.url), 'utf8').match(/BUCKETS[^\[]*\[\s*'([^']+)'/)[1];
const now = Date.parse('2026-12-02T09:00:00+05:30');
const camp = (i, status = 'active') => ({ id: 'c' + i, name: 'Campaign ' + i, type: 'post', objective: 'reach', status, pricing: 'cpm', budget: 200000, spent: 64000, remaining: 136000, impressions: 22800, reach: 12000, clicks: 412, ctr: 0.018, startAt: now, endAt: now + 864e6, targeting: { countries: ['IN'], interests: ['food'] }, placements: ['feed'], at: now, refunded: 0, metricsNote: '', creative: {}, byDay: [{ day: '2026-12-01', impressions: 10, clicks: 1, spend: 100 }], byPlacement: [], reviewNote: null });
const acc = { id: 'a', businessName: 'Demo', status: 'verified', wallet: 250000, at: 0, walletHistory: [{ kind: 'topup', amount: 50000, at: now, orderId: 'o1' }], policy: { minBudget: 100, minTopup: 100, cpmRate: 1, placements: ['feed', 'explore'], radius: { enabled: true, minKm: 2, maxKm: 50 } } };
let slowLeads = false, onboard = false, stepup = false, radiusPick = false;   // R113 radiusPick: a second /campaigns/new visit that picks a radius centre (a radius hides the polygon picker)   // stepup: the billing read asks to confirm it's you (StepUpSheet)
async function stub(p, motion) {
  await p.route(/:8787\//, r => { const u = new URL(r.request().url()), path = u.pathname; const j = (x, s = 200) => r.fulfill({ status: s, contentType: 'application/json', body: JSON.stringify(x) });
    if (path === '/app-config') return j({ motion: { places: motion ? ALL : {}, areas: {} }, features: { 'adworks.learn': true, 'adworks.ai': true, 'adworks.trustcheck': true, 'adworks.advertiserType': true, 'adworks.studioCreatives': true, 'adworks.trustedSeal': true, adsOutcomeBilling: true, short_id: true } });   // R132/R135/R138 screens on too
    if (path === '/me') return j({ handle: '@d', name: 'D', shortId: 'K7M2Q' });
    if (path === '/business/account') return onboard ? j({ detail: 'No business account' }, 404) : j({ ...acc, trustedBusiness: true, trustcheckSlab: 'local', advertiserKind: 'political' });
    if (path === '/business/campaigns') return j([camp(0), camp(1, 'paused'), camp(2, 'draft')]);
    if (/^\/business\/campaigns\/c\d\/report$/.test(path)) { const w = u.searchParams.get('window'); const c = camp(+path.split('/')[3].slice(1), path.includes('c2') ? 'draft' : 'active'); return j(w ? { ...c, window: w, reach: 12000, impressions: 22800, clicks: 412, videoViews: 10, frequency: 1.9, cpm: 13300, cpc: 780 } : { ...c, outcomes: { leads: 2, installs: 0, downloads: 0, billed: 2000, refunded: 0 } }); }
    if (path === '/me/refund-requests') return j([{ id: 'rq1', ticket: 'T-1001', orderId: 'o1', orderAmount: 50000, orderKind: 'ad_topup', reason: 'duplicate_charge', status: 'approved', refund: { id: 'rf1', amount: 50000, status: 'processing', providerRef: null }, message: 'Approved: ₹500 will be returned to your original payment method.', at: now }]);   // R113: refund request steps (refund_requests.rj shape)
    if (path === '/business/invoices') return j({ invoices: [{ id: 'i1', number: 'VL/2026-27/A/000001', kind: 'invoice', gross: 118000, at: now, month: '2026-11', taxInvoice: true }] });
    if (path === '/business/invoices/i1') return j({ id: 'i1', number: 'VL/2026-27/A/000001', kind: 'invoice', taxInvoice: true, seller: { legalName: 'VibeLoop' }, buyer: { name: 'Demo' }, lines: [{ description: 'Ad spend', taxable: 100000, rateBps: 1800 }], cgst: 9000, sgst: 9000, igst: 0, gross: 118000, at: now });
    if (path === '/business/billing' && stepup) return j({ detail: { code: 'step_up_required', scope: 'money', methods: ['password'], message: 'Confirm it is you' } }, 401);
    if (path === '/business/billing') return j({ spendable: 250000, gstin: '', stateCode: 'TN', creditLimit: 500000, creditTermsDays: 30, topups: [] });
    if (path === '/speakup/mine') return j([{ id: 't1', ticket: 'VL-1', status: 'open', subject: 'Help', category: 'ads_billing', at: now, updatedAt: now }]);
    if (path === '/support/tickets/t1') return j({ id: 't1', ticket: 'VL-1', status: 'open', subject: 'Help', category: 'ads_billing', at: now, updatedAt: now, updates: [], conversation: [{ at: now, from: 'user', text: 'Hi there team' }] });
    if (path === '/support/help/home') return j({ categories: [{ id: 'ads-learn', name: 'Learn', articles: [{ slug: 'a1', title: 'A guide' }] }] });
    if (path === '/support/help/a1') return j({ title: 'A guide', body: 'Text.\n\n- one\n- two' });
    if (path === '/business/campaigns/templates') return j({ templates: [] });
    // R113: the real vibeloop8 (bb793dc78) shapes: versions newest first with full snapshots; creatives paged as {items, next}
    if (/\/versions$/.test(path)) { const c = camp(0); return j([{ action: 'edited', note: 'Bigger budget', by: '@d', at: now + 2, snapshot: { ...c, budget: 250000, targeting: { countries: ['IN'], interests: ['food', 'travel'] } } },
      { action: 'created', note: '', by: '@d', at: now, snapshot: c }]); }
    if (path === '/business/creatives') return j({ items: [{ id: 'cr1', format: 'image', title: 'Filter coffee', body: 'Fresh every morning', cta: 'Learn more', url: 'https://example.com', status: 'approved', media: [] }], next: null });
    if (path === '/lead-forms') return j([{ id: 'f1', name: 'Home visits', purpose: 'Book a visit', template: 'local_service', version: 1, fields: ['name', 'phone'], status: 'active', at: now, responses: 1 }]);
    if (path === '/lead-forms/f1/funnel') return j({ views: 40, responses: 1, duplicates: 0, remaining: null, byPlacement: [] });
    if (path === '/lead-forms/f1/responses') return j([{ id: 'r1', version: 1, at: now, status: 'new', answers: { name: 'Asha' }, billing: { billed: true, amount: 2500, reason: 'valid lead' } }]);
    if (path === '/business/account' && onboard) return j({ detail: 'No business account' }, 404);
    if (path === '/business/leads' && slowLeads) return new Promise(res => setTimeout(res, 1500)).then(() => j({ leads: [], retentionDays: 90 }));   // R113: the export's page read, held so its progress shows
    if (path === '/business/leads') return j({ leads: [{ id: 'l1', campaignId: 'c0', creativeId: 'cr1', fields: { name: 'Asha', phone: '+919876543210' }, at: now, stage: 'contacted' }], retentionDays: 90 });   // R113: stage (vibeloop5 23d605a16)
    // R132/R135: Trustcheck, Studio creatives, outcome billing, grievance (vibeloop8 / vibeloop2 shapes)
    if (path === '/trust/seals/catalogue') return j({ seals: [], lengths: [1], prices: {}, notice: 'v1', noticeText: 'Notice' });
    if (path === '/me/trust/docs') return j([{ id: 'd1', kind: 'pan', status: 'accepted' }]);
    if (path === '/trust/needs') return j({ purpose: 'ads_manager', items: [] });
    if (path === '/business/studio-creatives') return j({ items: [{ id: 's1', title: 'Buns', madeWith: 'AutoCut', status: 'ready', ai: true }] });
    if (/\/bid$/.test(path)) return j({ bidType: 'cpl', maxBid: 1000 });
    if (/\/billing-events$/.test(path)) return j({ items: ['1', '2'].map(id => ({ id, kind: 'lead', ref: 'l' + id, amount: 1000, status: 'billed', at: Date.now() - 864e5, dedupKey: 'lead:x' })), next: null });
    if (path === '/speakup/grievance-officer') return j({ configured: false, ackHours: 24, resolveDays: 15, contacts: [] });
    if (path === '/geo/states') return j([{ code: 'TN', name: 'Tamil Nadu' }]);
    if (path === '/org') return j({ orgId: 'o', name: 'Demo', businessStatus: 'verified', myRole: 'owner', seats: 5, seatsUsed: 1, departments: ['Sales'], members: [{ userId: 'u', handle: '@d', name: 'D', role: 'owner', department: null }], invites: [], verification: {} });
    if (path === '/me/sessions') return j({ items: [{ id: 's1', device: 'Chrome on Mac', ip: '10.0.0.1', createdAt: now, lastSeen: now, current: true }, { id: 's2', device: 'Glow app on Android', ip: '10.0.0.2', createdAt: now - 864e5, lastSeen: now - 36e5, current: false }] });   // R113: Settings' signed-in devices list
    if (path === '/places/search') return j({ items: [{ name: 'Dharmapuri bus stand', address: 'Dharmapuri, Tamil Nadu', lat: 12.1277, lng: 78.1579 }] });   // R113: a place to centre the radius on
    if (path === '/business/campaigns/estimate') return j({ estimate: 1000, atLeast: null, note: 'An estimate.', audience: { bucket: BUCKET, low: 1000, high: 5000 } });
    if (path === '/business/campaigns/quote') return j({ ok: true, problems: [], pricing: 'cpm', budget: 50000, days: 7, perDay: 7143, rate: { cpm: 2000 }, estImpressions: { min: 18000, max: 30000 }, lines: [{ label: 'Budget', amount: 50000 }], notes: [] });   // R113: the reach estimate (.estimate)
    return j([]); });
}
const ROUTES = ['/', '/campaigns', '/campaigns/new', '/campaigns/c0', '/campaigns/c0/edit', '/campaigns/c2/edit', '/campaigns/c2', '/campaigns/c0/duplicate', '/campaigns/c0/preview', '/library', '/leads', '/billing', '/billing/result?order=o1',
  '/invoices', '/invoices/i1', '/profile', '/settings', '/support', '/support/t1', '/learn', '/learn/a1', '/create', '/audiences', '/forms', '/analytics', '/installs', '/compose', '/team', '/trustcheck'];
const strip = s => s.replaceAll(':focus-visible', ':is(a[href], button, input, select, textarea)').replace(/:(hover|focus-within|focus-visible|focus|active|checked)\b/g, '').replace(/:not\(:disabled\)/g, '').replace(/^html\.mo-scrolled:has\([^)]*\]\)\s*/, '').replace(/\.copied\b/g, '.copy').replace(/:is\(\.field, label, form\)/, ':is(.field, label, form)').trim();   // shadow → the header; Copied → the copy button it comes from
const seen = {}, found = {}, still = {}; let animOn = 0, animReduce = 0, animOff = 0;
const b = await chromium.launch({ channel: process.env.PW_CHANNEL || undefined });
for (const [label, motion, rm] of [['on', true, 'no-preference'], ['reduce', true, 'reduce'], ['off', false, 'no-preference']]) {
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 }, reducedMotion: rm });
  const p = await ctx.newPage(); await stub(p, motion); await p.addInitScript(() => sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'));
  const errs = [];
  p.on('pageerror', e => errs.push(String(e).slice(0, 120)));
  const visit = async route => { try {
    const before = errs.length; await p.goto('about:blank'); await p.goto(base + '/#' + route.split('#')[0], { waitUntil: 'networkidle' }); await p.waitForTimeout(80);   // a fresh load per screen
    if (errs.length > before && label === 'on') console.log('PAGE ERROR on', route, errs[errs.length - 1]);
    if (route === '/campaigns/new') { await p.getByRole('tab', { name: /advanced/i }).click().catch(() => {}); const x = p.locator('input').first(); if (await x.inputValue() === '') await x.fill('M'); await p.getByRole('button', { name: 'Next' }).click().catch(() => {}); await p.getByText('Location, language, app version and hours').click().catch(() => {});
      // R113: open "Type codes instead" (a nested open <details>); on the radiusPick visit also pick a place for the radius (shows its range slider)
      if (radiusPick) { const rp = p.locator('[data-mscreen="RadiusPicker"]'); await rp.getByPlaceholder(/search a place/i).fill('Dharmapuri').catch(() => {}); await rp.getByRole('button', { name: 'Search', exact: true }).click().catch(() => {});
      await rp.getByRole('button', { name: 'Use', exact: true }).first().click({ timeout: 2000 }).catch(() => {}); }
      await p.getByText('Type codes instead').click().catch(() => {}); await p.waitForTimeout(80); }
    if (route.startsWith('/campaigns/new#')) { await p.goto('about:blank'); await p.goto(base + '/#/campaigns/new', { waitUntil: 'networkidle' }); await p.getByRole('button', { name: 'Next' }).click().catch(() => {});
      await p.locator('.estimate').waitFor({ timeout: 3000 }).catch(() => {});
      if (route.endsWith('#invalid')) { await p.getByLabel('Total budget (₹) *').fill('').catch(() => {}); await p.getByRole('button', { name: 'Next' }).click().catch(() => {}); await p.waitForTimeout(80); } }
    if (route === '/leads') { slowLeads = true; await p.getByRole('button', { name: 'Export CSV' }).click().catch(() => {}); await p.locator('.progress').waitFor({ timeout: 1000 }).catch(() => {}); }   // R113: export progress
    if (route === '/invoices') { await p.getByRole('button', { name: /^Details/ }).first().click().catch(() => {}); await p.locator('.inv-more').waitFor({ timeout: 1000 }).catch(() => {}); }   // R113: an invoice row opened
    if (route === '/forms') { await p.getByRole('button', { name: /new form|create/i }).first().click().catch(() => {}); await p.getByRole('button', { name: 'Open' }).first().click().catch(() => {}); await p.waitForTimeout(80); }
    if (route === '/campaigns/c2') { await p.getByRole('button', { name: /add creative|new creative/i }).first().click().catch(() => {}); await p.getByLabel('Headline').fill('Fresh filter coffee').catch(() => {}); await p.waitForTimeout(80); }   // R113: a headline shows the live preview
    if (route === '/campaigns') { await p.getByRole('tab', { name: 'paused' }).click().catch(() => {}); await p.getByLabel('Select all campaigns').check().catch(() => {}); await p.waitForTimeout(80); }   // R113: a selection shows the bulk bar   // R113: a status filter shows its chip
    if (route === '/campaigns/c2/edit') { await p.getByLabel('Campaign name').fill('Campaign 2 renamed').catch(() => {}); await p.waitForTimeout(80); }   // R113: an edit shows the unsaved-changes dot
    if (route === '/trustcheck') await p.locator('[data-mscreen="Trustcheck"] input[type=checkbox]').check({ timeout: 1500 }).catch(() => {});                                     // consent ticked
    if (route === '/campaigns/c0') { await p.locator('[data-mscreen="OutcomeBilling"]').getByRole('button', { name: /dispute/i }).first().click({ timeout: 1500 }).catch(() => {}); await p.waitForTimeout(80); }   // dispute form open
    if (route === '/campaigns/new') { await p.getByRole('button', { name: 'Estimate audience' }).click({ timeout: 1500 }).catch(() => {}); await p.locator('.gauge').waitFor({ timeout: 1500 }).catch(() => {}); }
    if (label === 'off') for (const x of await p.evaluate(() => document.getAnimations().map(a => `${a.animationName ?? 'transition ' + a.transitionProperty} on ${a.effect?.target?.className || a.effect?.target?.tagName}`))) still[x] = (still[x] || 0) + 1;
    const n = await p.evaluate(() => document.getAnimations().length); slowLeads = false;
    if (label === 'on') { animOn += n; const r = await p.evaluate(([sel, strip]) => { const f = new Function('s', 'return (' + strip + ')(s)'); const out = {};
        for (const [k, s, q] of sel) { if (!document.querySelector(`[data-mscreen="${s}"]`)) continue; out[k] = out[k] || { seen: true, found: false }; try { if (q && document.querySelector(f(q))) out[k].found = true; } catch { } } return out; }, [sel, strip.toString()]);
      for (const [k, v] of Object.entries(r)) { seen[k] = true; if (v.found) found[k] = true; } }
    else if (label === 'reduce') animReduce += n; else animOff += n;
  } catch (e) { console.log('VISIT FAIL', label, route, String(e).slice(0, 140)); } };
  for (const r of ROUTES) await visit(r);
  if (label === 'on') { onboard = true; await visit('/'); onboard = false; }
  if (label === 'on') { await visit('/campaigns/new#budget'); await visit('/campaigns/new#invalid'); }   // R113: Quick setup's budget step — the reach estimate; then an empty budget marks the field invalid
  if (label === 'on') { radiusPick = true; await visit('/campaigns/new'); radiusPick = false; }   // R113: the radius slider
  if (label === 'on') { stepup = true; await visit('/billing'); stepup = false; }   // R113: the step-up sheet is reached too   // no business account yet: the Onboard screen
  if (errs.length) console.log('PAGE ERRORS', label, [...new Set(errs)].slice(0, 6));
  await ctx.close();
}
{ const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } }); const p = await ctx.newPage(); await stub(p, true);       // signed out: SignIn, HushLanding
  for (const r of ['/', '/hush']) { await p.goto(base + '/#' + r, { waitUntil: 'networkidle' }); const r2 = await p.evaluate(([sel, strip]) => { const f = new Function('s', 'return (' + strip + ')(s)'); const o = {}; for (const [k, s, q] of sel) if (document.querySelector(`[data-mscreen="${s}"]`)) { try { o[k] = !!(q && document.querySelector(f(q))); } catch { o[k] = false; } } return o; }, [sel, strip.toString()]);
    for (const [k, v] of Object.entries(r2)) { seen[k] = true; if (v) found[k] = true; } }
  await ctx.close(); }
await b.close();
const rows = sel.map(([k, s]) => ({ key: k, screen: s, status: found[k] ? 'APPLIED (element present)' : seen[k] ? 'SCREEN REACHED, ELEMENT NOT PRESENT' : 'SCREEN NOT REACHED IN AUDIT' }));
const sum = rows.reduce((a, r) => (a[r.status] = (a[r.status] || 0) + 1, a), {});
fs.writeFileSync(out, JSON.stringify({ animationsSwitchedOn: animOn, animationsReducedMotion: animReduce, animationsSwitchedOff: animOff, summary: sum, rows }, null, 1));
console.log(JSON.stringify({ animOn, animReduce, animOff, sum })); if (animOff) console.log('still moving with motions off:', still);

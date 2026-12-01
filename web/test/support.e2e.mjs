// R67 web: Ads Manager off page, and support tickets on the existing desk. API stubbed in the browser.
// Usage: node web/test/support.e2e.mjs <preview base>/ads   (needs playwright)
import { chromium } from 'playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, ''); let fail = 0;
const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
const b = await chromium.launch();
const acc = { id: 'a', businessName: 'Demo', status: 'verified', wallet: 0, at: 0, policy: { minBudget: 100, minTopup: 100, cpmRate: 1, placements: ['feed'] } };
async function page(opts) {
  const p = await b.newPage(); p.on('pageerror', e => { console.log('PAGE ERROR', String(e)); fail++; }); const posted = [];
  await p.addInitScript(() => sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'));
  await p.route(/:8787\//, async r => { const u = new URL(r.request().url()); const j = (x, s = 200) => r.fulfill({ status: s, contentType: 'application/json', body: JSON.stringify(x) });
    if (u.pathname === '/me') return j({ handle: '@d', name: 'D' });
    if (u.pathname === '/app-config') return j({ features: opts.off ? { adsManager: false } : {} });
    if (u.pathname === '/business/account') return opts.forbidden ? j({ detail: 'This feature is switched off', feature: 'adsManager' }, 403) : opts.otherForbidden ? j({ detail: 'Not allowed' }, 403) : j(acc);
    if (u.pathname === '/speakup/mine') return j([{ id: 't1', ticket: 'VL-101', status: 'waiting', subject: 'Invoice GSTIN', category: 'ads_billing', at: 1, updatedAt: 2 }, { id: 't2', ticket: 'VL-9', status: 'open', category: 'abuse', at: 1, updatedAt: 1 }]);
    if (u.pathname === '/support/tickets' && r.request().method() === 'POST') { posted.push(JSON.parse(r.request().postData())); return j({ id: 't3', ticket: 'VL-102', status: 'open', subject: 'Wallet', category: 'ads_billing', at: 3, updatedAt: 3, updates: [{ at: 3, message: 'We got it.' }], conversation: [] }); }
    if (u.pathname === '/support/tickets/t3') return j({ id: 't3', ticket: 'VL-102', status: 'open', subject: 'Wallet', category: 'ads_billing', at: 3, updatedAt: 3, updates: [{ at: 3, message: 'We got it.' }], conversation: [] });
    return j([]); });
  return { p, posted };
}
{ const { p } = await page({ off: true }); await p.goto(base + '/#/campaigns', { waitUntil: 'networkidle' });
  ok(await p.getByRole('heading', { name: 'Ads Manager is turned off' }).isVisible(), 'admin switch off: one clean off page');
  ok(await p.getByText('Ad wallet:').isVisible(), 'off: the wallet balance still shows (account stays readable)');
  await p.goto(base + '/#/support', { waitUntil: 'networkidle' }); await p.getByText('VL-101').waitFor(); ok(true, 'off: support and tickets stay reachable'); await p.close(); }
{ const { p } = await page({ otherForbidden: true }); await p.goto(base + '/#/', { waitUntil: 'networkidle' });
  ok(!(await p.getByRole('heading', { name: 'Ads Manager is turned off' }).count()), 'a 403 for another reason is not shown as "turned off"'); await p.close(); }
{ const { p } = await page({ forbidden: true }); await p.goto(base + '/#/', { waitUntil: 'networkidle' });
  ok(await p.getByRole('heading', { name: 'Ads Manager is turned off' }).isVisible(), 'server 403 on the account: same off page'); await p.close(); }
{ const { p, posted } = await page({}); await p.goto(base + '/#/support', { waitUntil: 'networkidle' });
  await p.getByText('VL-101').waitFor();
  ok(!(await p.getByText('VL-9').count()), 'only Ads Manager tickets are listed, not other Speak Up reports');
  await p.getByLabel('Subject').fill('Hi'); await p.getByLabel('What happened').fill('short'); await p.getByRole('button', { name: 'Send to support' }).click();
  ok(await p.getByText(/at least 4 characters/).isVisible() && posted.length === 0, 'too-short ticket is stopped before sending');
  await p.getByLabel('Subject').fill('Wallet'); await p.getByLabel('What happened').fill('My top-up of 500 is not in the wallet yet'); await p.getByRole('button', { name: 'Send to support' }).click();
  await p.getByRole('heading', { name: /VL-102/ }).waitFor();
  ok(posted[0]?.module === 'glow' && posted[0]?.category === 'ads_billing', 'ticket sent to the existing desk as glow / ads_billing');
  ok(await p.getByText('We got it.').isVisible(), 'the ticket thread opens'); await p.close(); }
await b.close(); console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

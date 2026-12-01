// Adworks web routes for Glow and Hush (ONE LIST row 406), signed out, API stubbed in the browser (no backend, no database).
// Usage: node web/test/routes.e2e.mjs http://127.0.0.1:5393/ads   (needs the playwright package; exit 1 on a failure)
import { chromium } from 'playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, '');
let fail = 0; const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 390, height: 844 } });
const errors = []; p.on('pageerror', e => errors.push(String(e)));
await p.route('**/business/account', r => r.fulfill({ status: 401, contentType: 'application/json', body: '{"detail":"Sign in"}' }));
await p.goto(base + '/#/hush');
await p.getByRole('heading', { name: 'Reach people on Hush, respectfully' }).waitFor({ timeout: 5000 }).catch(() => {});
ok(await p.getByRole('heading', { name: 'Reach people on Hush, respectfully' }).isVisible(), '/#/hush opens the Hush business page, signed out');
ok(!(await p.locator('#auth-h').count()), 'the Hush page is not the sign-in card');
ok(await p.getByText('Ads never appear inside a conversation or a call').isVisible(), 'the Hush page says ads stay out of conversations and calls');
await p.getByRole('link', { name: 'Open Adworks' }).click({ timeout: 5000 }).catch(() => {});
await p.locator('#auth-h').waitFor({ timeout: 5000 }).catch(() => {});
ok(await p.locator('#auth-h').isVisible(), '"Open Adworks" leads to the Glow Adworks sign-in');
await p.goto(base + '/#/campaigns');
await p.locator('#auth-h').waitFor({ timeout: 5000 }).catch(() => {});
ok(await p.locator('#auth-h').isVisible(), 'a workspace page asks to sign in first when signed out');
const c2 = await b.newContext({ viewport: { width: 1440, height: 900 } }); const p3 = await c2.newPage();      // signed in (R26 advertiser type on the business profile)
await p3.addInitScript(() => sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'));
await p3.route('**/business/account', r => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ id: 'adv_1', advertiserType: 'professional', businessName: 'Demo Shop', legalName: '', email: '', phone: '', category: 'food', website: '', address: '', taxId: '', representative: '', status: 'verified', reviewNote: null, wallet: 0, at: 0 }) }));
await p3.route('**/me', r => r.fulfill({ status: 200, contentType: 'application/json', body: '{"handle":"@demo","name":"Demo"}' }));
await p3.route('**/business/brands**', r => r.fulfill({ status: 200, contentType: 'application/json', body: '[]' }));
await p3.goto(base + '/#/profile');
await p3.getByText('Professional account').waitFor({ timeout: 5000 }).catch(() => {});
ok(await p3.getByText('Professional account').isVisible(), 'the business profile shows the advertiser type the server derives (R26)');
ok(!errors.length, 'no page errors ' + errors.join(' | '));
await b.close(); console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

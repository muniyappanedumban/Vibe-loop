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
ok(!errors.length, 'no page errors ' + errors.join(' | '));
await b.close(); console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

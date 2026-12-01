// Adworks sign-in against the dev server with the API stubbed in the browser (no backend, no database).
// Usage: node web/test/signin.e2e.mjs http://127.0.0.1:5393/ads   (needs the playwright package; exit 1 on a failure)
import { chromium } from 'playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, '');
const seen = []; let fail = 0;
const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 390, height: 844 } });
await p.route('**/auth/otp/request', r => { seen.push(['request', r.request().postDataJSON()]); r.fulfill({ status: 200, contentType: 'application/json', body: '{"ok":true}' }); });
await p.route('**/auth/otp/verify', r => { const d = r.request().postDataJSON(); seen.push(['verify', d]);
  r.fulfill({ status: d.code === '123456' ? 200 : 400, contentType: 'application/json', body: d.code === '123456' ? '{"token":"tok-test"}' : '{"detail":"Invalid or expired code"}' }); });
await p.route('**/business/account', r => r.fulfill({ status: 404, contentType: 'application/json', body: '{"detail":"No business account yet"}' }));
await p.route('**/me', r => r.fulfill({ status: 200, contentType: 'application/json', body: '{"handle":"@riya","name":"Riya"}' }));
await p.goto(base + '/');
ok(await p.getByRole('button', { name: 'Send me a code' }).isVisible(), 'code sign-in is the default (accounts made with a code have no password)');
await p.getByLabel('Email, phone or @handle').fill('  riya@vibeloop.app ');
await p.getByRole('button', { name: 'Send me a code' }).click();
await p.getByLabel('6-digit code').waitFor();
ok(seen[0]?.[0] === 'request' && seen[0][1].identifier === 'riya@vibeloop.app', 'the code is asked for the trimmed identifier');
ok(await p.getByRole('button', { name: 'Verify' }).isDisabled(), 'Verify waits for six digits');
await p.getByLabel('6-digit code').fill('111111'); await p.getByRole('button', { name: 'Verify' }).click();
await p.getByText('Invalid or expired code').waitFor({ timeout: 5000 }).catch(() => {});
ok(await p.getByText('Invalid or expired code').isVisible(), "a wrong code shows the server's sentence and stays on the code step");
await p.getByLabel('6-digit code').fill('123456'); await p.getByRole('button', { name: 'Verify' }).click();
await p.waitForFunction(() => !document.querySelector('#auth-h'), null, { timeout: 5000 }).catch(() => {});
ok(!(await p.locator('#auth-h').count()), 'the right code signs in (the sign-in card is gone)');
ok(seen.filter(x => x[0] === 'verify').every(x => x[1].identifier === 'riya@vibeloop.app'), 'verify uses the same identifier as the request');
const p2 = await b.newPage({ viewport: { width: 390, height: 844 } }); await p2.goto(base + '/');      // a fresh, signed-out browser
await p2.getByRole('button', { name: 'Use a password instead' }).click();
ok(await p2.getByLabel('Password').isVisible(), 'the password path is still there for accounts that have one');
await b.close(); console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

// Usage: node web/test/refresh.e2e.mjs http://localhost:5394/ads   (needs the playwright package; exit 1 on a failure)
// Silent refresh in the real Adworks build, API stubbed in the browser: an expired token is swapped once for every parallel call.
import { chromium } from 'playwright';
const base = process.argv[2]; let fail = 0; const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
const b = await chromium.launch({ channel: process.env.PW_CHANNEL || undefined });
async function run(refreshOk) {
  const p = await b.newPage(); const seen = { refresh: 0, bodies: [], auths: [] };
  await p.addInitScript(() => { sessionStorage.setItem('vibeloop.adworks.token', 'old'); sessionStorage.setItem('vibeloop.adworks.token.refresh', 'rt-1'); });
  await p.route('**/auth/refresh', async r => { seen.refresh++; seen.bodies.push(r.request().postDataJSON()); await new Promise(x => setTimeout(x, 300));
    r.fulfill(refreshOk ? { status: 200, contentType: 'application/json', body: '{"token":"new","refreshToken":"rt-2"}' } : { status: 401, contentType: 'application/json', body: '{"detail":"Session ended"}' }); });
  await p.route(u => !/\/auth\//.test(u.pathname) && u.port === '8787', r => { const a = r.request().headers().authorization; seen.auths.push(a);
    if (a !== 'Bearer new') return r.fulfill({ status: 401, contentType: 'application/json', body: '{"detail":"Token expired"}' });
    const path = new URL(r.request().url()).pathname;
    r.fulfill({ status: 200, contentType: 'application/json', body: path === '/me' ? '{"handle":"@d","name":"D"}' : path === '/business/account' ? '{"id":"a","businessName":"Demo","status":"verified","wallet":0,"at":0}' : '[]' }); });
  await p.goto(base + '/#/'); await p.waitForTimeout(2500);
  const st = await p.evaluate(() => [sessionStorage.getItem('vibeloop.adworks.token'), sessionStorage.getItem('vibeloop.adworks.token.refresh')]);
  return { seen, st, signin: await p.locator('#auth-h').count() };
}
const a = await run(true);
ok(a.seen.refresh === 1, `parallel 401s on load share one refresh (${a.seen.refresh} refresh calls, ${a.seen.auths.length} API calls)`);
ok(a.seen.bodies[0]?.refreshToken === 'rt-1', 'the stored refresh token is sent');
ok(a.st[0] === 'new' && a.st[1] === 'rt-2', 'the new pair is stored');
ok(a.signin === 0, 'still signed in (the workspace shows, not the sign-in card)');
const c = await run(false);
ok(c.seen.refresh === 1, `a refused refresh is asked once (${c.seen.refresh})`);
ok(c.st[0] === null && c.st[1] === null && c.signin === 1, 'a refused refresh signs out: both tokens gone, sign-in shown');
// The token runs out while somebody fills in a form: what they wrote stays.
{
  const p = await b.newPage(); let good = 'one';
  await p.addInitScript(() => { if (!sessionStorage.getItem('vibeloop.adworks.token')) { sessionStorage.setItem('vibeloop.adworks.token', 'one'); sessionStorage.setItem('vibeloop.adworks.token.refresh', 'rt-1'); } });
  await p.route('**/auth/refresh', r => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ token: good, refreshToken: 'rt-2' }) }));
  await p.route(u => !/\/auth\//.test(u.pathname) && u.port === '8787', r => {
    const path = new URL(r.request().url()).pathname, json = (status, body) => r.fulfill({ status, contentType: 'application/json', body });
    if (r.request().headers().authorization !== 'Bearer ' + good) return json(401, '{"detail":"Token expired"}');
    if (r.request().method() === 'POST') return json(400, '{"detail":"Please try again"}');
    json(200, path === '/me' ? '{"handle":"@d","name":"D"}' : path === '/business/account' ? '{"id":"a","businessName":"Demo","status":"verified","wallet":0,"at":0}' : '[]'); });
  await p.goto(base + '/#/support'); const box = p.locator('textarea').first(); await box.waitFor();
  for (const i of await p.locator('form input:not([type=file]):not([type=checkbox])').all()) await i.fill('Invoice question');
  await box.fill('Half an hour of typing that must not be lost'); good = 'two';
  await box.locator('xpath=ancestor::form').locator('button:not([type=button])').last().click(); await p.waitForTimeout(1500);
  ok(await p.evaluate(() => sessionStorage.getItem('vibeloop.adworks.token')) === 'two', 'the token was renewed while the form was open');
  ok(await p.locator('textarea').first().inputValue() === 'Half an hour of typing that must not be lost', 'the half-filled form is still there');
}
// The session really ends (renewal refused) while somebody writes: after signing in again the text is offered (adworks.autosave ON).
{
  const p = await b.newPage(); let good = 'one';
  await p.addInitScript(() => { if (!sessionStorage.getItem('seen')) { sessionStorage.setItem('seen', '1'); sessionStorage.setItem('vibeloop.adworks.token', 'one'); sessionStorage.setItem('vibeloop.adworks.token.refresh', 'rt-1'); } });
  await p.route('**/auth/refresh', r => r.fulfill({ status: 401, contentType: 'application/json', body: '{"detail":"Session ended"}' }));
  await p.route(u => !/\/auth\//.test(u.pathname) && u.port === '8787', r => {
    const path = new URL(r.request().url()).pathname, json = (status, body) => r.fulfill({ status, contentType: 'application/json', body });
    if (path === '/app-config') return json(200, '{"features":{"adworks.autosave":true}}');
    if (r.request().headers().authorization !== 'Bearer ' + good) return json(401, '{"detail":"Token expired"}');
    json(200, path === '/me' ? '{"handle":"@d","name":"D"}' : path === '/business/account' ? '{"id":"a","businessName":"Demo","status":"verified","wallet":0,"at":0}' : '[]'); });
  await p.goto(base + '/#/support'); await p.locator('textarea').first().waitFor(); await p.waitForTimeout(500);
  await p.locator('form input:not([type=file]):not([type=checkbox])').first().fill('Invoice question');
  await p.locator('textarea').first().fill('This was written before the session ended'); good = 'three';
  await p.locator('textarea').first().locator('xpath=ancestor::form').locator('button:not([type=button])').last().click(); await p.locator('#auth-h').waitFor();
  await p.evaluate(() => sessionStorage.setItem('vibeloop.adworks.token', 'three')); await p.reload();
  await p.getByRole('button', { name: 'Continue it' }).click();
  ok(await p.locator('textarea').first().inputValue() === 'This was written before the session ended', 'after signing in again the unfinished text can be continued');
  // An old offer is showing, they write and send something else: what was sent is never offered.
  await p.reload(); await p.getByRole('button', { name: 'Continue it' }).waitFor();
  await p.locator('form input:not([type=file]):not([type=checkbox])').first().fill('Another question');
  await p.locator('textarea').first().fill('A new ticket that is sent at once');
  const kept = () => p.evaluate(() => Object.keys(localStorage).filter(k => k.startsWith('adworks.draft.')).map(k => localStorage.getItem(k)).join());
  ok((await kept()).includes('A new ticket'), 'new typing is kept while an old offer shows');
  await p.locator('textarea').first().locator('xpath=ancestor::form').locator('button:not([type=button])').last().click(); await p.waitForTimeout(1000);
  ok(!(await kept()).includes('A new ticket'), 'sent text is not kept');
}
await b.close(); console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

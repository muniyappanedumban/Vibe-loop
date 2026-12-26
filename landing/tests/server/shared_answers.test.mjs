// The answers that are the same for every visitor are asked once for all of them, made small, and stay while the API is away.
import test from 'node:test';
import assert from 'node:assert/strict';
import { SHARED, createApp, proxied, sharedAnswer, smallConfig, _resetHidden, _resetShared } from '../../server/index.mjs';

const CFG = { apiOrigin: 'http://api', dist: '/nonexistent', dataDir: '/nonexistent', allowedOrigins: [] };
const answer = (body, status = 200, type = 'application/json') => new Response(typeof body === 'string' ? body : JSON.stringify(body), { status, headers: { 'content-type': type } });
const withFetch = async (fake, run) => { const real = globalThis.fetch; _resetShared(); globalThis.fetch = (u, o) => (String(u).startsWith('http://api') ? fake(String(u), o) : real(u, o)); try { await run(real); } finally { globalThis.fetch = real; _resetShared(); _resetHidden(); } };

test('the app settings are cut down to the assistant and the switches that are on', () => {
  assert.deepEqual(JSON.parse(smallConfig(JSON.stringify({ assistant: { name: 'RAJI' }, features: { a: true, b: false, c: 'yes' }, motion: { x: 1 }, limits: {} }))), { assistant: { name: 'RAJI' }, features: { a: true } });
  assert.equal(smallConfig('<html>'), '<html>');
});
test('every shared address is one the website may ask for', () => { for (const p of SHARED) assert.ok(proxied('GET', p.split('?')[0]), p); });
test('many visitors, one question; after 15 seconds it is asked again', async () => {
  let n = 0; await withFetch(async () => { n++; await new Promise(r => setTimeout(r, 5)); return answer({ n }); }, async () => {
    const t = Date.now(); const all = await Promise.all(Array.from({ length: 20 }, () => sharedAnswer('/plain-names', CFG, t)));
    assert.equal(n, 1); assert.ok(all.every(a => a.text === '{"n":1}'));
    await sharedAnswer('/plain-names', CFG, Date.now() + 1_000); assert.equal(n, 1);
    assert.equal((await sharedAnswer('/plain-names', CFG, Date.now() + 16_000)).text, '{"n":2}');
  });
});
test('the API is away: the last good answer stays for ten minutes, nobody waits in line, and a page of another kind is never passed on', async () => {
  let mode = 'ok', n = 0; const fake = async () => { n++; if (mode === 'down') throw new Error('refused'); return mode === 'html' ? answer('<html>', 200, 'text/html') : mode === 'busy' ? answer({}, 503) : answer({ ok: 1 }); };
  await withFetch(fake, async () => {
    const t = Date.now(); assert.equal((await sharedAnswer('/legal/company', CFG, t)).text, '{"ok":1}');
    let at = t; for (const m of ['down', 'html', 'busy']) { mode = m; at += 20_000; assert.equal((await sharedAnswer('/legal/company', CFG, at)).text, '{"ok":1}', m); }
    const asked = n; await sharedAnswer('/legal/company', CFG, at + 1_000); assert.equal(n, asked);      // within the pause: not asked again
    assert.equal(await sharedAnswer('/legal/company', CFG, t + 11 * 60_000), null);
  });
});
test('a switched-off part (404) is passed on as it is; a signed-in request goes to the API itself', async () => {
  let n = 0; await withFetch(async () => { n++; return answer({ detail: 'Not found' }, 404); }, async real => {
    const srv = createApp(CFG); await new Promise(r => srv.listen(0, '127.0.0.1', r)); const base = `http://127.0.0.1:${srv.address().port}/api/vibeloop`;
    try {
      const r = await real(base + '/public/legal'); assert.equal(r.status, 404); assert.equal(r.headers.get('cache-control'), 'no-store'); assert.equal((await r.json()).detail, 'Not found');
      const asked = n; const mine = await real(base + '/public/legal', { headers: { authorization: 'Bearer x' } }); assert.equal(n, asked); assert.equal(mine.status, 502);      // passed on by the other road (no such host here)
    } finally { srv.close(); }
  });
});

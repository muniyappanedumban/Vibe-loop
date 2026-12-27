// The website hands a member's page on to the API: whole, with the few settings it knows, and what a visitor sends from it. A stand-in API writes down what reaches it.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { config, createApp } from '../../server/index.mjs';

const seen = [];
const api = createServer((req, res) => { let body = ''; req.on('data', d => { body += d; }); req.on('end', () => { seen.push({ at: `${req.method} ${req.url}`, body, type: req.headers['content-type'] }); res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'Set-Cookie': 'a=b' }); res.end('<h1>From the API</h1>'); }); });
const dist = mkdtempSync(join(tmpdir(), 'lv-member-')); writeFileSync(join(dist, 'index.html'), '<h1>Home</h1>'); writeFileSync(join(dist, '404.html'), '<h1>Not here</h1>');
const up = s => new Promise(ok => s.listen(0, '127.0.0.1', () => ok(`http://127.0.0.1:${s.address().port}`)));
const apiAt = await up(api); const site = createApp({ ...config(), dist, apiOrigin: apiAt }); const at = await up(site);
test.after(() => { api.close(); site.close(); });
const last = () => seen[seen.length - 1];

test('a page keeps its known settings, and only those', async () => {
  for (const [ask, got] of [['/search?q=riya%20makes&type=people&x=1', '/_site/search?q=riya+makes&type=people'], ['/@riya?tab=videos', '/_site/@riya?tab=videos'], ['/watch?part=1&page=2&lang=ta&state=TN', '/_site/watch?page=2&part=1&lang=ta&state=TN'],
    ['/p/cm_1?look=dark&t=75', '/_site/p/cm_1?look=dark&t=75'], ['/p/cm_1?t=12.5&end=20', '/_site/p/cm_1?end=20&t=12.5'], ['/watch?page=999&lang=<b>&state=tamil', '/_site/watch'], ['/og.png', '/_site/og.png'], ['/site.js?v=0a1b2c3d', '/_site/site.js']]) {
    const r = await fetch(at + ask); assert.equal(r.status, 200, ask); assert.equal(last().at, `GET ${got}`); assert.equal(r.headers.get('set-cookie'), null);
  }
});
test('a private picture opens with its signed address', async () => {
  await fetch(`${at}/media/f62e19cf2618.jpg?exp=1798240000&sig=0a1b2c&v=usr_1&w=640`); assert.equal(last().at, 'GET /media/f62e19cf2618.jpg?exp=1798240000&sig=0a1b2c&w=640');
});
test('its scripts may speak to this site, and no script may stand inside it', async () => {
  const csp = (await fetch(`${at}/p/cm_1`)).headers.get('content-security-policy'); assert.match(csp, /script-src 'self';/); assert.match(csp, /connect-src 'self';/); assert.match(csp, /manifest-src 'self';/);
});
test('what a visitor sends arrives whole; too much, or to a page that takes nothing, does not', async () => {
  const body = JSON.stringify({ slot: 'web_watch', id: 'cmp_1', type: 'impression', token: 'abc' });
  assert.equal((await fetch(`${at}/ad`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body })).status, 200); assert.deepEqual(last(), { at: 'POST /_site/ad', body, type: 'application/json' });
  await fetch(`${at}/invitation/Ab-9_zzzz/reply`, { method: 'POST', body: new URLSearchParams({ name: 'Anu', n: '2', yes: '1' }) }); assert.equal(last().at, 'POST /_site/invitation/Ab-9_zzzz/reply'); assert.equal(last().body, 'name=Anu&n=2&yes=1'); assert.match(last().type, /urlencoded/);
  await fetch(`${at}/invitation/Ab-9_zzzz/report`, { method: 'POST' }); assert.equal(last().at, 'POST /_site/invitation/Ab-9_zzzz/report');
  const n = seen.length; assert.equal((await fetch(`${at}/ad`, { method: 'POST', body: 'x'.repeat(9000) })).status, 413); assert.equal((await fetch(`${at}/p/cm_1`, { method: 'POST', body: 'x' })).status, 405); assert.equal(seen.length, n);
});
test('the two policies lead to this site\'s own pages', async () => {
  for (const p of ['privacy', 'terms']) {
    mkdirSync(join(dist, p)); writeFileSync(join(dist, p, 'index.html'), 'x'); const r = await fetch(`${at}/legal/${p}`, { redirect: 'manual' });
    assert.equal(r.status, 302); assert.equal(r.headers.get('location'), `/${p}`);
  }
});

test('an address nobody has gets the website\'s own "not found" page, not the API\'s machine answer; a file keeps the API\'s answer', async () => {
  const none = createServer((req, res) => { res.writeHead(404, { 'Content-Type': 'application/json' }); res.end('{"detail":"Not found"}'); }); const noneAt = await up(none);
  const s = createApp({ ...config(), dist, apiOrigin: noneAt }); const a = await up(s);
  try {
    for (const p of ['/s/abc', '/l/old-link', '/@nobody']) { const r = await fetch(a + p); assert.equal(r.status, 404, p); assert.match(r.headers.get('content-type'), /html/, p); assert.equal(await r.text(), '<h1>Not here</h1>', p); }
    for (const p of ['/og.png', '/.well-known/assetlinks.json', '/media/f62e19cf2618.jpg']) { const r = await fetch(a + p); assert.equal(r.status, 404, p); assert.match(r.headers.get('content-type'), /json/, p); await r.text(); }
  } finally { none.close(); s.close(); }
});
test('the tab picture is found under the name browsers ask for by themselves', async () => {
  writeFileSync(join(dist, 'favicon.png'), 'png'); const r = await fetch(`${at}/favicon.ico`); assert.equal(r.status, 200); assert.equal(await r.text(), 'png');
});

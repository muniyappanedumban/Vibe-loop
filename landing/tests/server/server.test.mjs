// Integration tests for the production server (node --test). Needs a build in dist/.
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createApp, oneSlash, validateContact, rateLimited, _resetHidden } from '../../server/index.mjs';

let server, base, dataDir;
before(async () => {
  dataDir = await mkdtemp(join(tmpdir(), 'vl-contact-'));
  server = createApp({ port: 0, host: '127.0.0.1', dist: new URL('../../dist', import.meta.url).pathname, dataDir, apiOrigin: '', webhook: '', allowedOrigins: [], trustProxy: false });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  base = `http://127.0.0.1:${server.address().port}`;
});
after(async () => { server.close(); await rm(dataDir, { recursive: true, force: true }); });

const post = (body, headers = {}) => fetch(base + '/api/contact', { method: 'POST', headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify(body) });
const good = { name: 'Asha', email: 'asha@example.in', topic: 'support', message: 'Hello, I need help with Hush.', company: '', page: '/contact' };

test('serves prerendered routes with security headers and CSP', async () => {
  const r = await fetch(base + '/features', { headers: { 'Accept-Encoding': 'br' } });
  assert.equal(r.status, 200);
  assert.match(r.headers.get('content-security-policy'), /script-src 'self' 'sha256-/);
  assert.equal(r.headers.get('x-frame-options'), 'DENY');
});
test('owner 19 Dec: with no answer from the admin yet, products behind a main switch are not shown', async () => {
  const { createServer } = await import('node:http');
  const up = createServer((q, r) => { r.writeHead(503); r.end(); }); await new Promise(r => up.listen(0, '127.0.0.1', r));
  const dir = await mkdtemp(join(tmpdir(), 'vl-closed-')); _resetHidden();
  const app = createApp({ port: 0, host: '127.0.0.1', dist: new URL('../../dist', import.meta.url).pathname, dataDir: dir, apiOrigin: `http://127.0.0.1:${up.address().port}`, webhook: '', allowedOrigins: [], trustProxy: false });
  await new Promise(r => app.listen(0, '127.0.0.1', r)); const b = `http://127.0.0.1:${app.address().port}`;
  try { for (const p of ['/features/hush', '/features/glow', '/features/raji', '/advertisers']) assert.equal((await fetch(b + p)).status, 404, p); }
  finally { app.close(); up.close(); _resetHidden(); await rm(dir, { recursive: true, force: true }); }
});
test('unknown paths return the 404 page with HTTP 404; traversal is blocked', async () => {
  assert.equal((await fetch(base + '/nope')).status, 404);
  assert.notEqual((await fetch(base + '/..%2f..%2fpackage.json')).status, 200);
});
test('trailing slash redirects to canonical URL', async () => {
  const r = await fetch(base + '/about/', { redirect: 'manual' });
  assert.equal(r.status, 301); assert.equal(r.headers.get('location'), '/about');
});
test('a trailing-slash redirect never leaves this site', async () => {
  for (const p of ['/%5Cevil.example/', '/%5C%5Cevil.example/', '/%2Fevil.example/', '/about%2F']) {
    const r = await fetch(base + p, { redirect: 'manual' });
    assert.equal(r.status, 301, p); assert.equal(new URL(r.headers.get('location'), 'https://vibeloop.example').host, 'vibeloop.example', p);
    assert.ok(!r.headers.get('location').endsWith('/') && !/%2f$/i.test(r.headers.get('location')), p);
  }
});
test('an address that starts with two slashes redirects nowhere', async () => {
  assert.equal((await fetch(base + '//evil.example/', { redirect: 'manual' })).headers.get('location'), null);
});
test('a trailing-slash redirect is quick on a very long address', () => {
  const t = performance.now();
  for (const x of ['/', '%2f']) assert.equal(oneSlash('/a' + x.repeat(50_000) + 'x/'), '/a' + x.repeat(50_000) + 'x');
  assert.ok(performance.now() - t < 200);
});
test('hashed assets are immutable; ETag gives 304', async () => {
  const html = await (await fetch(base + '/')).text();
  const asset = html.match(/\/assets\/[^"]+\.js/)[0];
  const r = await fetch(base + asset);
  assert.match(r.headers.get('cache-control'), /immutable/);
  const r2 = await fetch(base + asset, { headers: { 'If-None-Match': r.headers.get('etag') } });
  assert.equal(r2.status, 304);
});
test('contact: stores a valid message', async () => {
  const r = await post(good);
  assert.equal(r.status, 201);
  const lines = (await readFile(join(dataDir, 'contact-messages.jsonl'), 'utf8')).trim().split('\n');
  const rec = JSON.parse(lines.at(-1));
  assert.equal(rec.email, 'asha@example.in'); assert.ok(rec.id); assert.ok(!('ip' in rec));
});
test('contact: rejects invalid, honeypot, cross-origin and non-JSON', async () => {
  assert.equal((await post({ ...good, email: 'nope' })).status, 422);
  assert.equal((await post({ ...good, company: 'spam inc' })).status, 400);
  assert.equal((await post(good, { Origin: 'https://evil.example' })).status, 403);
  assert.equal((await fetch(base + '/api/contact', { method: 'POST', body: 'x' })).status, 415);
  assert.equal((await fetch(base + '/api/contact')).status, 405);
});
test('contact: unit validation and rate limiting', () => {
  assert.equal(validateContact(good).ok, true);
  assert.equal(validateContact({ ...good, topic: 'x' }).ok, false);
  for (let i = 0; i < 5; i++) assert.equal(rateLimited('1.2.3.4', 5, 1000, 1000 + i), false);
  assert.equal(rateLimited('1.2.3.4', 5, 1000, 1006), true);
});
test('vibeloop proxy reports not connected and only allows auth paths', async () => {
  assert.equal((await fetch(base + '/api/vibeloop/auth/login', { method: 'POST' })).status, 503);
  assert.equal((await fetch(base + '/healthz')).status, 200);
});
test('the website help box goes through the proxy, read-only, and nothing else of /public does', async () => {
  const { createServer } = await import('node:http');
  const seen = []; const up = createServer((q, r) => { seen.push(`${q.method} ${q.url}`); r.writeHead(200, { 'Content-Type': 'application/json' }); r.end('{"on":false}'); });
  await new Promise(r => up.listen(0, '127.0.0.1', r));
  const dir = await mkdtemp(join(tmpdir(), 'vl-help-'));
  const app = createApp({ port: 0, host: '127.0.0.1', dist: new URL('../../dist', import.meta.url).pathname, dataDir: dir, apiOrigin: `http://127.0.0.1:${up.address().port}`, webhook: '', allowedOrigins: [], trustProxy: false });
  await new Promise(r => app.listen(0, '127.0.0.1', r)); const b = `http://127.0.0.1:${app.address().port}/api/vibeloop`;
  try {
    assert.equal((await fetch(b + '/public/help/ask/status')).status, 200);
    assert.equal((await fetch(b + '/public/help/ask?q=forgot%20password')).status, 200);
    assert.equal((await fetch(b + '/public/help/asked')).status, 404);
    assert.equal((await fetch(b + '/public/help/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })).status, 404);
    assert.deepEqual(seen, ['GET /public/help/ask/status', 'GET /public/help/ask?q=forgot%20password']);
  } finally { app.close(); up.close(); await rm(dir, { recursive: true, force: true }); }
});

test('staff website settings reach the site through the proxy (GET /web-properties); nothing else new does', async () => {
  const { createServer } = await import('node:http');
  const seen = []; const up = createServer((q, r) => { seen.push(`${q.method} ${q.url}`); r.writeHead(200, { 'Content-Type': 'application/json' }); r.end('{}'); });
  await new Promise(r => up.listen(0, '127.0.0.1', r));
  const dir = await mkdtemp(join(tmpdir(), 'vl-wp-'));
  const app = createApp({ port: 0, host: '127.0.0.1', dist: new URL('../../dist', import.meta.url).pathname, dataDir: dir, apiOrigin: `http://127.0.0.1:${up.address().port}`, webhook: '', allowedOrigins: [], trustProxy: false });
  await new Promise(r => app.listen(0, '127.0.0.1', r)); const b = `http://127.0.0.1:${app.address().port}/api/vibeloop`;
  try {
    assert.equal((await fetch(b + '/web-properties')).status, 200);
    assert.equal((await fetch(b + '/web-properties', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })).status, 404);
    assert.equal((await fetch(b + '/admin/web-properties')).status, 404);
    assert.deepEqual(seen, ['GET /web-properties']);
  } finally { app.close(); up.close(); await rm(dir, { recursive: true, force: true }); }
});
test('security researchers find where to write, and the date has not passed', async () => {
  const r = await fetch(base + '/.well-known/security.txt'); const t = await r.text();
  assert.equal(r.status, 200); assert.match(r.headers.get('content-type'), /text\/plain/); assert.match(t, /^Contact: https:\/\/loopvib\.com\/contact$/m);
  assert.ok(new Date(/^Expires: (.+)$/m.exec(t)[1]) > new Date());
});

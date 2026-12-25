// Every address the website's pages ask the API for must be let through by the website's own server. Missing ones answered 404 on the live site, and nobody saw it (15 Dec 2026).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { memberPath, proxied, proxyTarget } from '../../server/index.mjs';

const SRC = new URL('../../src/', import.meta.url);
const files = readdirSync(SRC, { recursive: true }).map(String).filter(f => /\.tsx?$/.test(f) && !/\.test\./.test(f));
const asked = new Set();
for (const f of files) {
  const s = readFileSync(new URL(f.replaceAll('\\', '/'), SRC), 'utf8');
  for (const m of s.matchAll(/apiBaseUrl(?:\}| \+ ')(\/[a-z/-]+)/g)) asked.add(m[1]);
  for (const m of s.matchAll(/'(\/(?:auth|public\/help)\/[a-z/-]+)'/g)) asked.add(m[1]);
}
const ok = p => ['GET', 'POST'].some(m => proxied(m, p.endsWith('/') ? p + 'privacy' : p));

test('what the pages ask for is let through', () => {
  for (const p of ['/app-config', '/legal/company', '/pages/', '/public/site/visit', '/public/promos/web']) assert.ok(asked.has(p), `the search of src/ no longer finds ${p}`);
  assert.deepEqual([...asked].filter(p => !ok(p)), []);
  assert.ok(proxied('GET', '/plain-names') && proxied('GET', '/pages/terms'));
});
test('nothing else is, and each only by its own method', () => {
  for (const [m, p] of [['GET', '/me'], ['GET', '/admin/web-properties'], ['GET', '/pages/../me'], ['GET', '/pages/other'], ['POST', '/app-config'], ['GET', '/auth/login'], ['DELETE', '/app-config'], ['GET', '/public/site/visit']]) assert.equal(proxied(m, p), false, `${m} ${p}`);
  assert.equal(String(proxyTarget('/app-config?x=1', 'http://api:8000')), 'http://api:8000/app-config?x=1');
  assert.equal(proxyTarget('/me', 'http://api:8000'), null);
});
test('shared links, profiles, invites and the app-link files go to the member pages, nothing else', () => {
  for (const p of ['/pricing', '/blog', '/blog/a-first-post', '/p/cm_mxnuxtj10s6bbws', '/p/abc/captions.vtt', '/@riya.makes', '/qr/abcdefghij12', '/embed/p/abc', '/player.js', '/media/f62e19cf261856906c5a66a2.jpg', '/hls/f62e19cf2618/720.m3u8', '/hls/f62e19cf2618/720_001.ts', '/.well-known/assetlinks.json', '/.well-known/apple-app-site-association']) assert.ok(memberPath(p), p);
  for (const p of ['/pricing/x', '/blog/../me', '/blog/a/b', '/p/', '/p/a/b', '/p/../me', '/@', '/@a/b', '/qr/short', '/media/', '/media/../me', '/media/magic-edit/price', '/media/magic/filters', '/hls/a/../b.ts', '/.well-known/other', '/me', '/admin', '/_site/p/a', '/sitemap.xml']) assert.equal(memberPath(p), false, p);
});

test('the footer store links file passes through (GET only)', async () => {
  const m = await import('../../server/index.mjs');
  assert.equal(m.proxied('GET', '/_site/apps.json'), true);
  assert.equal(m.proxied('POST', '/_site/apps.json'), false);
});

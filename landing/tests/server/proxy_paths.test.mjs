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
  for (const m of s.matchAll(/apiBaseUrl(?:\}| \+ ')(\/[a-z/_.-]+)/g)) asked.add(m[1]);
  // lib/api.ts is read by the search below
  if (!f.endsWith('api.ts')) assert.doesNotMatch(s, /\b(?:const|let) base = [^;\n]*apiBaseUrl/, `${f}: write \${config.apiBaseUrl}/... where it is asked, so that this test can read the address (26 Dec: two parts of the home page were dead on the live site)`);
  for (const m of s.matchAll(/'(\/(?:auth|public\/help)\/[a-z/-]+)'/g)) asked.add(m[1]);
}
const ok = p => ['GET', 'POST'].some(m => proxied(m, p.endsWith('/') ? p + 'privacy' : p));

test('what the pages ask for is let through', () => {
  for (const p of ['/app-config', '/legal/company', '/pages/', '/public/site/visit', '/public/promos/web', '/ads/web/web_landing', '/ads/web/event']) assert.ok(asked.has(p), `the search of src/ no longer finds ${p}`);
  assert.deepEqual([...asked].filter(p => !ok(p)), []);
  assert.ok(proxied('GET', '/plain-names') && proxied('GET', '/pages/terms'));
});
test('nothing else is, and each only by its own method', () => {
  for (const [m, p] of [['GET', '/me'], ['GET', '/admin/web-properties'], ['GET', '/pages/../me'], ['GET', '/pages/other'], ['POST', '/app-config'], ['GET', '/auth/login'], ['DELETE', '/app-config'], ['GET', '/public/site/visit']]) assert.equal(proxied(m, p), false, `${m} ${p}`);
  assert.equal(String(proxyTarget('/app-config?x=1', 'http://api:8000')), 'http://api:8000/app-config?x=1');
  assert.equal(proxyTarget('/me', 'http://api:8000'), null);
});
test('shared links, profiles, invites and the app-link files go to the member pages, nothing else', () => {
  for (const p of ['/pricing', '/blog', '/blog/a-first-post', '/p/cm_mxnuxtj10s6bbws', '/p/abc/captions.vtt', '/@riya.makes', '/qr/abcdefghij12', '/embed/p/abc', '/player.js', '/site.js', '/og.png', '/sitemap-pages.xml', '/manifest.webmanifest', '/search', '/watch', '/c/Music', '/l/col_1', '/b/anna-cakes', '/b/adv_1/ad/cmp_1', '/s/anna-weds-ravi', '/invitation/Ab-9_zzzzzzzzzzzz', '/call/Ab-9_zzzzzzzzzzzz', '/open/p/cm_1', '/open/u/riya.makes', '/media/f62e19cf261856906c5a66a2.jpg', '/hls/f62e19cf2618/720.m3u8', '/hls/f62e19cf2618/720_001.ts', '/.well-known/assetlinks.json', '/.well-known/apple-app-site-association']) assert.ok(memberPath(p), p);
  for (const p of ['/pricing/x', '/blog/../me', '/blog/a/b', '/p/', '/p/a/b', '/p/../me', '/@', '/@a/b', '/qr/short', '/media/', '/media/../me', '/media/magic-edit/price', '/media/magic/filters', '/hls/a/../b.ts', '/.well-known/other', '/me', '/admin', '/_site/p/a', '/sitemap.xml', '/watch/x', '/c/', '/c/a/b', '/b/', '/b/a/ad/', '/s/', '/s/a/form', '/report/a', '/ad', '/open/x/a', '/open/p/../me', '/invitation/a/reply']) assert.equal(memberPath(p), false, p);
});
test('what a visitor may send from those pages, and nothing else', () => {
  for (const p of ['/ad', '/report/cm_1', '/invitation/Ab-9_zzzz/reply', '/invitation/Ab-9_zzzz/report', '/s/anna-weds-ravi/form']) assert.ok(memberPath(p, 'POST'), p);
  for (const p of ['/p/cm_1', '/@riya', '/search', '/media/f62e19cf2618.jpg', '/s/a', '/invitation/a', '/invitation/a/other', '/report/', '/report/a/b', '/me', '/_site/ad']) assert.equal(memberPath(p, 'POST'), false, p);
});

test('the footer store links file passes through (GET only)', async () => {
  const m = await import('../../server/index.mjs');
  assert.equal(m.proxied('GET', '/_site/apps.json'), true);
  assert.equal(m.proxied('POST', '/_site/apps.json'), false);
});
test('the festival picture passes, and only that: one file of one folder, by GET, with nothing after it', () => {
  const pic = '/live-engine/a1b2c3d4/fest/diwali.webp';
  assert.ok(proxied('GET', pic)); assert.equal(String(proxyTarget(pic, 'http://api:8000')), 'http://api:8000' + pic); assert.equal(proxied('POST', pic), false);
  for (const p of ['/live-engine', '/live-engine/../fest/a.webp', '/live-engine/a1b2c3d4/fest/../x.webp', '/live-engine/a1b2c3d4/p/x.bin', '/live-engine/a1b2c3d4/fest/x.js', '/live-engine/a1b2c3d4/fest/%2e%2e.webp', pic + '/x']) { assert.equal(proxied('GET', p), false, p); assert.equal(proxyTarget(p, 'http://api:8000'), null, p); }
  assert.equal(proxyTarget(pic + '?x=1', 'http://api:8000'), null);
});

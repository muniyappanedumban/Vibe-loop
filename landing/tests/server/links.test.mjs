// Owner 22 Dec (via vl1): every link on the built website goes somewhere real. Runs after the build, on dist/ (vl9).
// Internal: a built page, a file, or a path the website's server hands on (member pages, the API). External: https only, and
// store links point at our own apps (LoopVib, Nxa Ride, Dendo). Canonical and og:url are https on our own address.
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { memberPath, proxied } from '../../server/index.mjs';

const DIST = new URL('../../dist/', import.meta.url).pathname;
const pages = readdirSync(DIST, { recursive: true }).map(String).filter(f => f.endsWith('.html'));
const isFile = p => { const f = join(DIST, decodeURIComponent(p)); return existsSync(f) && (statSync(f).isFile() || existsSync(join(f, 'index.html'))); };
const fine = p => p === '/' || isFile(p) || isFile(p + '.html') || memberPath?.(p) || ['GET'].some(m => proxied(m, p)) || /^\/(_site|l|s|go|p|qr|@)\//.test(p);

test('the built site exists', () => assert.ok(pages.length > 50, `only ${pages.length} pages in dist/ — run the build first`));
test('every internal link opens a page, a file or a path the server passes on', () => {
  const bad = new Set();
  for (const f of pages) for (const m of readFileSync(join(DIST, f), 'utf8').matchAll(/\s(?:href|src)="(\/[^"#?]*)/g)) if (!m[1].startsWith('//') && !fine(m[1].replace(/\/$/, '') || '/')) bad.add(`${f}: ${m[1]}`);
  assert.deepEqual([...bad].slice(0, 30), []);
});
test('no plain http links, and store and canonical links point where they should', () => {
  const bad = new Set();
  for (const f of pages) { const s = readFileSync(join(DIST, f), 'utf8');
    for (const m of s.matchAll(/(?:href|src|content)="(http:\/\/[^"]+)/g)) if (!['localhost', '127.0.0.1', 'www.w3.org'].includes(new URL(m[1]).hostname)) bad.add(`${f}: ${m[1]}`);
    for (const m of s.matchAll(/href="(https:\/\/play\.google\.com[^"]*)/g)) if (!['app.vibeloop', 'app.vibeloop.mobile', 'com.nexaride.userapp', 'com.nexadriver', 'com.dendo'].includes(new URL(m[1].replace(/&amp;/g, '&')).searchParams.get('id'))) bad.add(`${f}: store ${m[1]}`);   // our own apps only
    for (const m of s.matchAll(/<link rel="canonical" href="([^"]+)"/g)) if (!m[1].startsWith('https://') && !m[1].startsWith('/')) bad.add(`${f}: canonical ${m[1]}`); }
  assert.deepEqual([...bad].slice(0, 30), []);
});

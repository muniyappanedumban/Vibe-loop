// Owner 21 Dec (next phase): in-app link sheet + website on posts, both OFF.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { openInApp, setLinkSheet, sheetUrlOk, staysInside } from '../src/lib/linkSheet';

test('sheet opens only when ON, mounted and https', () => {
  const seen: string[] = []; setLinkSheet(u => seen.push(u));
  assert.equal(openInApp('https://example.com/a', false), false);
  assert.equal(openInApp('http://example.com', true), false);
  assert.equal(openInApp('javascript:alert(1)', true), false);
  assert.equal(openInApp('https://example.com/a', true), true);
  assert.deepEqual(seen, ['https://example.com/a']);
  setLinkSheet(null); assert.equal(openInApp('https://example.com', true), false);
  assert.equal(sheetUrlOk('https://user@evil.com'), false);
});

test('only https stays inside the sheet', () => {
  for (const u of ['tel:1', 'intent://x', 'http://a.com', 'file:///x']) assert.equal(staysInside(u), false, u);
  assert.equal(staysInside('https://a.com'), true);
});

test('wired after the link check, switches gate it', () => {
  const safety = readFileSync(new URL('../src/lib/linkSafety.ts', import.meta.url), 'utf8');
  assert.match(safety, /openInApp\(c\.url, feature\('inAppBrowser'\)\)/);
  const sheet = readFileSync(new URL('../src/components/LinkSheet.tsx', import.meta.url), 'utf8');
  assert.match(sheet, /useSwitch\('inAppBrowser'\)/); assert.match(sheet, /incognito/); assert.match(sheet, /geolocationEnabled=\{false\}/);
  const kinds = readFileSync(new URL('../src/components/PostKinds.tsx', import.meta.url), 'utf8');
  assert.match(kinds, /useSwitch\('postLinks'\)/);
});

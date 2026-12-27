import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { advertiserId } from '../src/shortId.ts';

test('R138: Advertiser ID shows only when features.short_id is exactly true', () => {
  for (const f of [undefined, null, {}, { short_id: 'true' }, { short_id: 1 }, { short_id: false }]) assert.equal(advertiserId(f as never, 'K7M2Q'), null);
  assert.equal(advertiserId({ short_id: true }, 'K7M2Q'), 'K7M2Q');
});
test('R138: only a well-formed ID is shown (safe alphabet, 5 chars, a letter and a digit)', () => {
  assert.equal(advertiserId({ short_id: true }, ' k7m2q '), 'K7M2Q');
  for (const bad of ['K7M2O', 'K7M2I', 'ABCDE', '23456', 'K7M2', 'K7M2QQ', '', null, 42]) assert.equal(advertiserId({ short_id: true }, bad), null);
});
test('R138: profile and top bar use it', () => {
  const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
  assert.match(src('workspace.tsx'), /advertiserId\(cfg\.data\?\.features, me\.data\?\.shortId\)/);
  assert.match(src('pages.tsx'), /data-advertiser-id/);
});

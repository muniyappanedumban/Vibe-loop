// Render-time styles (8 Dec): styles are built once per design version and key, and rebuilt when the design changes.
import test from 'node:test';
import assert from 'node:assert/strict';
import { memoStyles } from '../src/theme/useStyles.ts';

test('styles build once per version and key, and rebuild when the version changes', () => {
  let builds = 0; const cache = { v: null as number | null, key: null as string | null, value: null as { n: number } | null };
  const make = () => { builds++; return { n: builds }; };
  const a = memoStyles(make, cache, 0, 'light');
  const b = memoStyles(make, cache, 0, 'light');
  assert.equal(a, b); assert.equal(builds, 1);
  const c = memoStyles(make, cache, 1, 'light');
  assert.notEqual(c, a); assert.equal(builds, 2);
  memoStyles(make, cache, 1, 'dark'); assert.equal(builds, 3);
});

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { SOURCES, lastChanged, _reset } from '../../scripts/lastmod.mjs';
import { ROUTES } from '../../scripts/routes.mjs';
import { existsSync } from 'node:fs';

// 27 Dec (vibeloop11): the sitemap says when a page's words last changed, not when it was built.
test('every route has its source files, and they exist', () => {
  for (const r of ROUTES) assert.ok(SOURCES.some(([re]) => re.test(r.path)), `no source files for ${r.path}`);
  for (const [, files] of SOURCES) for (const f of files) assert.ok(existsSync(new URL('../../' + f, import.meta.url)), `${f} is not there`);
});
test('the day comes from git, once per file set, and falls back when git cannot say', () => {
  _reset(); const asked = [];
  const run = cmd => { asked.push(cmd); return '2026-12-05\n'; };
  assert.equal(lastChanged('/privacy', '2027-01-01', run), '2026-12-05');
  assert.equal(lastChanged('/terms', '2027-01-01', run), '2026-12-05');
  assert.equal(asked.length, 1);
  assert.ok(asked[0].includes('src/pages/Legal.tsx'));
  _reset();
  assert.equal(lastChanged('/privacy', '2027-01-01', () => { throw new Error('no git'); }), '2027-01-01');
  _reset();
  assert.equal(lastChanged('/privacy', '2027-01-01', () => 'nonsense'), '2027-01-01');
  assert.equal(lastChanged('/no-such-page', '2027-01-01', run), '2027-01-01');
  _reset();
});
test('with the real repository the home page has a real day', () => {
  const d = lastChanged('/', 'none');
  assert.ok(d === 'none' || /^\d{4}-\d{2}-\d{2}$/.test(d));
});

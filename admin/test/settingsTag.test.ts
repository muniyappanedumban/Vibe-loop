import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { keepTags, tagLike, was, withWas } from '../src/settingsTag.ts';
const load = (tags?: Record<string, string>) => { const d = { layers: { base: { features: { a: true } } as Record<string, unknown> }, tags }; keepTags('/admin/config/layers', d); return d.layers.base; };
test('a save says which copy it was made from, and the settings themselves stay as they are', () => {
  const base = load({ base: 'abc' }); const next = { ...base, features: { a: false } };
  assert.equal(withWas('/admin/config/base', 'PUT', next), '/admin/config/base?was=abc'); assert.equal(JSON.stringify(next), '{"features":{"a":false}}');
  load({ base: 'new' }); assert.equal(withWas('/admin/config/base', 'PUT', next), '/admin/config/base?was=abc');      // another card loading again doesn't make an old copy new
  assert.equal(withWas('/admin/config/lang%3Ata', 'PUT', {}), '/admin/config/lang%3Ata?was=none');
  assert.equal(was(tagLike(JSON.parse(JSON.stringify(base)), base)), '?was=abc');
  assert.equal(withWas('/admin/money/settings', 'PUT', next), '/admin/money/settings'); assert.equal(withWas('/admin/config/base/draft', 'PUT', next), '/admin/config/base/draft');
});
test('an older server without tags gets the save as before', () => { const b = load(); assert.equal(withWas('/admin/config/base', 'PUT', { ...b }), '/admin/config/base'); assert.equal(was(b), ''); });
test('no page deletes or puts back a layer without saying which copy it saw', () => {
  const dir = new URL('../src/', import.meta.url); const files = ['App.tsx', ...readdirSync(new URL('pages/', dir)).map(f => 'pages/' + f)].filter(f => f.endsWith('.tsx'));
  for (const f of files) for (const l of readFileSync(new URL(f, dir), 'utf8').split('\n'))
    for (const c of l.matchAll(/api(?:<[^(]*>)?\(`?\/admin\/config\/[^,]*?, \{ method: '(DELETE|POST)'/g)) assert.match(c[0], /\+ was\(/, `${f}: ${c[0]}`);
});

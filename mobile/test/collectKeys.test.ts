import { test } from 'node:test';
import assert from 'node:assert/strict';
import { collect, keysOf } from '../scripts/collect-keys.mjs';

test('a prefix, a helper, a template and "as const" are read; a key built while running is named', () => {
  const src = `import { t as $t, useSwitch } from '../lib/config';
    const K = 'app.x.' as const; const w = (k: string, en: string) => $t(K + k, en);
    a($t('app.plain', "Plain")); a($t(K + 'one', 'One')); a(w('two', 'Two')); a($t(\`\${K}three\`, 'Three')); a($t(K + kind, 'Four')); a(t('app.other', 'not ours'));`;
  const r = keysOf(src); assert.deepEqual(r.got, { 'app.plain': 'Plain', 'app.x.one': 'One', 'app.x.two': 'Two', 'app.x.three': 'Three' });
  assert.equal(r.open.length, 1); assert.match(r.open[0], /Four/); assert.deepEqual(r.twice, []);
  assert.equal(keysOf(`import { t as $t } from '../lib/config'; $t('a.b', 'Stop'); $t('a.b', 'Stop everything');`).twice.length, 1);
});

test('no key of the app stands for two different texts, and every key can be read from the code', () => {
  // one translation would then stand in both places: "Stop" and "Stop all RAJI activity" had one key until 26 Dec
  const { all, twice, open } = collect(); assert.ok(Object.keys(all).length > 15_000); assert.deepEqual(twice, []); assert.deepEqual(open, []);
});

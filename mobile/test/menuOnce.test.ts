import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { extraShown } from '../src/lib/sectionSwitches.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8');

test('the social originals show only when the admin turned them on', () => {
  for (const route of ['ColorDay', 'First100', 'Fame']) {
    assert.equal(extraShown({ route }, {}, {}), false); assert.equal(extraShown({ route }, {}, undefined), false); assert.equal(extraShown({ route }, {}, { socOriginals: true }), true);
  }
});
test('one way to delete an account: both rows lead to the same screen', () => {
  const s = src('screens/System.tsx'); assert.equal(s.split("navigate('DeleteAccount')").length, 3); assert.doesNotMatch(s, /privacy\/deletion/);
});
test('Saved leads to the page with every saved thing', () => {
  assert.match(src('components/QuickTaps.tsx'), /key: 'saved'.*route: 'Saved'/); assert.match(src('screens/NavV2Hubs.tsx'), /route: 'Saved', title: 'Saved'/);
});
test('every page that had no entry has one', () => {
  for (const [f, r] of [['screens/Hub.tsx', 'BookService'], ['screens/System.tsx', 'DuetSettings'], ['screens/extras/index.ts', 'GroupInvites']]) assert.ok(src(f).includes(`'${r}'`), r);
});

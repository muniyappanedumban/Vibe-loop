// E/057: favourite shared themes.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { cleanFavs, keepOnly, MAX_FAVS, toggleFav, type ThemeFav } from '../src/lib/themeFavRules';
const f = (code: string): ThemeFav => ({ code, name: 'Calm', module: 'hush' });
test('a tap adds, a second tap takes out; newest first; a full list is not changed', () => {
  let l = toggleFav([], f('AAAA1111')); l = toggleFav(l, f('BBBB2222')); assert.deepEqual(l.map(x => x.code), ['BBBB2222', 'AAAA1111']);
  assert.deepEqual(toggleFav(l, f('BBBB2222')).map(x => x.code), ['AAAA1111']);
  const full = Array.from({ length: MAX_FAVS }, (_, i) => f('CODE' + (1000 + i))); assert.equal(toggleFav(full, f('NEWONE11')), full); assert.equal(toggleFav(full, full[0]).length, MAX_FAVS - 1);
});
test('what is read from the phone is checked, and a signed-out account leaves', () => {
  assert.deepEqual(cleanFavs('junk'), []); assert.deepEqual(cleanFavs([null, { code: '../x', name: 'a', module: 'hush' }, { ...f('AAAA1111'), colors: { bg: '#000' } }]), [f('AAAA1111')]);
  assert.deepEqual(keepOnly({ a: [f('AAAA1111')], b: [] }, ['b']), { b: [] });
});
test('shown only with shared themes on, and opening one asks the server again', () => {
  const s = readFileSync(new URL('../src/screens/ThemeStudio.tsx', import.meta.url), 'utf8');
  assert.ok(s.indexOf('favs.map(') > s.indexOf('a?.sharedThemes?.enabled === true ?')); assert.match(s, /favs\.map\(f => <Pressable key=\{f\.code\} onPress=\{\(\) => load\(f\.code\)\}/);
});

import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { chooseFilm, filmKey, filmsOf, onlyHere } from '../src/lib/filmKeep';
const k = (n: number, base?: number, id = 'sp1') => ({ id, body: { clips: Array(n).fill({}) }, base, at: n }); const d = (n: number, version: number) => ({ id: 'sp1', version, body: { clips: Array(n).fill({}) } });
test('unsaved changes open again; a newer film from another phone is offered, never written over', () => {
  assert.deepEqual(chooseFilm(null, null), { use: 'blank' }); assert.deepEqual(chooseFilm(d(1, 4), null), { use: 'server' });
  assert.deepEqual(chooseFilm(d(1, 4), k(2, 4)), { use: 'kept' });                                  // edited here with no network
  const newer = d(3, 5); assert.deepEqual(chooseFilm(newer, k(2, 4)), { use: 'kept', other: newer });   // both changed: the person chooses
  assert.deepEqual(chooseFilm(d(2, 5), k(2, 4)), { use: 'server' });                                 // it did arrive; only the answer was lost
  assert.deepEqual(chooseFilm(null, k(2)), { use: 'kept' });                                         // a new film that was never saved
});
test('the list shows films that are only on this phone, newest first, and only this account’s', () => {
  assert.deepEqual(onlyHere([k(1, undefined, 'a'), k(3, undefined, 'b'), k(0, undefined, 'empty'), k(2, 1, 'saved')], [{ id: 'saved' }]).map(x => x.id), ['b', 'a']);
  assert.deepEqual(onlyHere([k(1, 2, 'a')], null).map(x => x.id), ['a']);                            // no network: the list itself could not be read
  assert.deepEqual(filmsOf('A', [filmKey('A', '1'), filmKey('AB', '2'), 'vibeloop.other']), [filmKey('A', '1')]);
});
test('leaving the editor keeps what the server does not have, and never under another account', () => {
  const e = readFileSync('src/screens/StudioEditor.tsx', 'utf8');
  assert.match(e, /useEffect\(\(\) => \(\) => \{ const now = H\.current\?\.now; if \(now\?\.clips\.length && JSON\.stringify\(now\) !== kept\.current\) keepFilm\(.*, me\); \}, \[\]\)/);
  assert.match(e, /useSession\.getState\(\)\.activeId === me\) save\(\)/); assert.match(e, /=== body\) dropFilm\(id, me\); else if \(last\) keepFilm\(/);
  assert.match(readFileSync('src/lib/filmStore.ts', 'utf8'), /onForgetAccount\(/);
});

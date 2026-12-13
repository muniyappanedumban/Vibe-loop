// RAJI 1.0: the app shows what the server answers and adds nothing of its own.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { askable, noteUnder, leftToday, storeLinks, kmText, RAJI_MAX } from '../src/lib/raji';

const A = (o: any) => ({ label: 'RAJI 1.0', kind: 'answer', say: 'x', ...o });
test('only a model answer carries the "can be wrong" line; help answers name Help; fixed lines carry the label only', () => {
  assert.equal(noteUnder(A({})), 'RAJI 1.0 · can be wrong, check important things');
  assert.equal(noteUnder(A({ kind: 'app' })), 'RAJI 1.0 · from LoopVib Help');
  for (const kind of ['refused', 'fixed', 'products', 'unknown', 'limit']) assert.equal(noteUnder(A({ kind })), 'RAJI 1.0');
});
test('questions left, and what may be asked', () => {
  assert.equal(leftToday(null), ''); assert.equal(leftToday(undefined), ''); assert.equal(leftToday(1), '1 question left today'); assert.equal(leftToday(7), '7 questions left today');
  assert.equal(leftToday(0), "Today's questions are used. More tomorrow.");
  assert.equal(askable(' a '), false); assert.equal(askable('hi'), true); assert.equal(askable('x'.repeat(RAJI_MAX + 1)), false);
});
test('a card that is not out yet has no store button; a card shows only the links it has', () => {
  assert.deepEqual(storeLinks({ id: 'a', name: 'A', line: '', googlePlay: 'https://play.example/a', comingSoon: true }), []);
  assert.deepEqual(storeLinks({ id: 'a', name: 'A', line: '', googlePlay: 'https://play.example/a' }), [{ label: 'Google Play', url: 'https://play.example/a' }]);
  assert.deepEqual(storeLinks({ id: 'a', name: 'A', line: '' }), []);
});
test('the screen sits behind its switch, has no floating button and writes no answer itself', () => {
  const scr = readFileSync(new URL('../src/screens/RajiAsk.tsx', import.meta.url), 'utf8');
  assert.match(scr, /'\/raji\/ask'/); assert.match(scr, /'\/raji\/status'/); assert.match(scr, /'\/raji\/me'/);
  assert.doesNotMatch(scr, /founder|position: 'absolute'|scrollToEnd/);   // no fixed fact is written in the app; no floating button; never scrolls by itself
  assert.match(readFileSync(new URL('../src/lib/sectionSwitches.ts', import.meta.url), 'utf8'), /RajiAsk: 'raji01'/);
});

test('place answers: the place is asked for only on a tap, sent with that one question, and named as map data', () => {
  assert.equal(noteUnder(A({ kind: 'places', source: 'LoopVib map data' })), 'RAJI 1.0 · LoopVib map data'); assert.equal(noteUnder(A({ kind: 'trip' })), 'RAJI 1.0 · your own amounts, not prices');
  assert.equal(kmText(0.3), '300 m'); assert.equal(kmText(1.24), '1.2 km'); assert.equal(kmText(undefined), '');
  const scr = readFileSync(new URL('../src/screens/RajiAsk.tsx', import.meta.url), 'utf8');
  assert.equal(scr.split('expo-location').length - 1, 1); assert.ok(scr.indexOf('expo-location') > scr.indexOf('const withPlace'));
  assert.doesNotMatch(scr, /useEffect\([^)]*withPlace|Background|watchPosition|AsyncStorage/); assert.match(scr, /onPress=\{\(\) => withPlace\(t\.q\)\}/);
});

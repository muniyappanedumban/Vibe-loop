// Owner #35 (features.placeLanguages, OFF): the languages of the person's state come first in the list; none is hidden or added.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { langsFirst } from '../src/lib/langsFirst';

test('the state languages come first, the rest keep their order', () => {
  assert.deepEqual(langsFirst(['en', 'hi', 'ta', 'te'], ['ta']), ['ta', 'en', 'hi', 'te']);
  assert.deepEqual(langsFirst(['en', 'hi', 'ta', 'te'], ['te', 'ta']), ['te', 'ta', 'en', 'hi']);
});
test('a language that is not offered is never added; nothing set is the all-India order', () => {
  assert.deepEqual(langsFirst(['en', 'hi'], ['ta']), ['en', 'hi']);
  assert.deepEqual(langsFirst(['en', 'hi'], []), ['en', 'hi']);
  assert.deepEqual(langsFirst(['en', 'hi'], null), ['en', 'hi']);
});
test('the picker asks the server only while the switch is on', () => {
  const s = readFileSync(new URL('../src/chat/screens/Me.tsx', import.meta.url), 'utf8');
  assert.match(s, /placeLanguages/); assert.match(s, /if \(!placeOn \|\| !online\(\)\)/); assert.match(s, /langsFirst\(offeredLangs\(cfg\), placeLangs\)/);
});

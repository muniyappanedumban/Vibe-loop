import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { tapsInside } from '../src/lib/tapsInside.ts';
const el = (props: object) => ({ type: 'x', props });
test('a button inside a card or a line is found, words alone are not', () => {
  const tap = () => {};
  for (const n of [el({ onPress: tap }), [null, 'a', el({ children: [el({ onChange: tap })] })], el({ right: el({ onPress: tap }) }), el({ children: el({ onChangeText: tap }) })]) assert.equal(tapsInside(n), true);
  for (const n of [null, undefined, 'words', 3, false, [], el({ children: ['a', el({ title: 'b' })] })]) assert.equal(tapsInside(n), false);
});
test('cards, lines and translated messages let a screen reader reach the button inside', () => {
  for (const f of ['src/components/UI.tsx', 'src/chat/ui.tsx']) { const s = readFileSync(f, 'utf8'); assert.equal(s.split('tapsInside(right) ? HOLDS').length, 3, f); assert.match(s, /holds \|\| tapsInside\(children\) \? HOLDS/); }
  assert.match(readFileSync('src/chat/screens/Chats.tsx', 'utf8'), /ownControls = again \|\| translates \|\| hasOwnControls/);
});

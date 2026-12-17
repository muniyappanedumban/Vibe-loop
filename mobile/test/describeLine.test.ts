import test from 'node:test'; import assert from 'node:assert/strict';
import { describeLine, type Seen } from '../src/lib/describeLine.ts';
const $t = (_: string, en: string) => en; const s: Seen = { shape: 'wide', light: '', colours: ['blue', 'white'], text: '', wordsRead: true };
test('only what was measured is said', () => {
  assert.equal(describeLine(s, null, $t, 200), 'A wide picture. Colours: blue, white.'); assert.equal(describeLine(s, 0, $t, 200), 'A wide picture. Colours: blue, white.');
  assert.equal(describeLine({ ...s, light: 'dark', colours: [] }, 1, $t, 200), 'A wide picture. It is dark. One face.');
  assert.equal(describeLine({ ...s, text: 'Fresh $& milk' }, 3, $t, 200), 'A wide picture. Colours: blue, white. 3 faces. Words in it: “Fresh $& milk”'); });
test('long words are cut at a whole word and the line never passes the limit', () => { const r = describeLine({ ...s, text: 'word '.repeat(90).trim() }, 2, $t, 200); assert.ok(r.length <= 200 && r.endsWith('word…”'), r); });

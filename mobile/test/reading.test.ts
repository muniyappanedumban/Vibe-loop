import { test } from 'node:test';
import assert from 'node:assert/strict';
import { onPage, paras, sayParts } from '../src/lib/reading.ts';
test('a story is read out whole, in pieces a phone can say', () => {
  assert.deepEqual(paras('One\n\nTwo\nThree \n'), ['One', 'Two', 'Three']);
  const long = 'A short sentence. '.repeat(120).trim(), p = sayParts([long, 'End', 'x'.repeat(2000)]); assert.ok(p.every(x => x.length <= 900 && x)); assert.equal(p.join('').replace(/\s/g, ''), (long + 'End' + 'x'.repeat(2000)).replace(/\s/g, '')); assert.ok(p[0].endsWith('.'));
});
test('the voice follows the letters', () => { assert.equal(onPage('வணக்கம் எல்லோருக்கும்', 'en'), 'ta-IN'); assert.equal(onPage('नमस्ते दोस्तों', 'en'), 'hi-IN'); assert.equal(onPage('नमस्कार मित्रांनो', 'mr-IN'), 'mr-IN'); assert.equal(onPage('Hello friends', 'ta'), 'en-IN'); });

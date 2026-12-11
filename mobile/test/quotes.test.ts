// L1383 quotes: caption lines exactly as written, picked by the highlights' energy, behind autoQuotes (OFF).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { quotesOf } from '../src/lib/quotes.ts';

const caps = [
  { text: 'hi', at: 1, until: 2 },                                                          // too short
  { text: 'this is the calm start of the video', at: 3, until: 6 },
  { text: 'and here comes the part everyone loves most', at: 30, until: 34 },
  { text: 'AND here comes the part everyone loves most', at: 50, until: 54 },                // the same text again
  { text: 'a quiet line near the end of it all', at: 60, until: 63 },
  { text: 'the loudest line of the whole video right here', at: 40, until: 43 },
];
const energy = Array.from({ length: 70 }, (_, i) => (i >= 30 && i < 45 ? 0.9 : 0.1));

test('the lines spoken in the liveliest parts, exactly as written, in time order, never twice', () => {
  const q = quotesOf(caps, energy);
  assert.deepEqual(q.map(x => x.at), [3, 30, 40]);
  assert.equal(q[1].text, 'and here comes the part everyone loves most');
  assert.ok(q.every(x => caps.some(c => c.text === x.text)));                               // nothing invented
});

test('no captions, or only short ones: no quotes; no curve: longer lines first', () => {
  assert.deepEqual(quotesOf([], energy), []); assert.deepEqual(quotesOf([{ text: 'ok then', at: 1 }], energy), []);
  const q = quotesOf([{ text: 'one two three four five', at: 1 }, { text: 'one two three four five six seven eight nine ten', at: 9 }], [], 1);
  assert.equal(q[0].at, 9);
});

test('a line past the end of the curve never beats a lively one', () => {
  const q = quotesOf([{ text: 'a lively line right in the middle', at: 2, until: 4 }, { text: 'a very long line spoken after the curve has already ended for this video', at: 50, until: 55 }], [0.2, 0.2, 0.6, 0.6, 0.2], 1);
  assert.equal(q[0].at, 2);
});

test('OFF unless autoQuotes; read from the video\'s own captions', () => {
  const ts = readFileSync(new URL('../src/components/TimelineSync.tsx', import.meta.url), 'utf8');
  assert.match(ts, /features as any\)\.autoQuotes === true/);
  assert.match(ts, /if \(!quotesOn \|\| !story\) return;/); assert.match(ts, /`\$\{path\}\/captions`/);
});

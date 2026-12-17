import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { askUse, stateWords, wordsOf, type Ask } from '../src/lib/postPrice'; import { paiseOf } from '../src/lib/earnTools';
const L = { leastPaise: 10_000, mostPaise: 100_000 }; const t = (_: string, d: string) => d;
test("the author's price stays inside the staff's limits; without a most only a free permission", () => {
  assert.deepEqual(wordsOf('500', ' One website ', 365, L, paiseOf), { pricePaise: 50_000, note: 'One website', days: 365 }); assert.equal(wordsOf('50', 'One website', 365, L, paiseOf), 'price'); assert.equal(wordsOf('abc', 'One website', 365, L, paiseOf), 'price');
  assert.equal(wordsOf('500', 'One', 365, L, paiseOf), 'note'); assert.deepEqual(wordsOf('', 'One website', 0, L, paiseOf), { pricePaise: 0, note: 'One website', days: 0 });
  assert.deepEqual(wordsOf('500', 'One website', 0, { leastPaise: 0, mostPaise: 0 }, paiseOf), { pricePaise: 0, note: 'One website', days: 0 }); });
test('a yes carries the words on the screen, and nobody reads "you may use it" before both said yes', () => {
  assert.equal(askUse({ pricePaise: 1, note: 'n', days: 0 }, 'ab'), null); assert.deepEqual(askUse({ pricePaise: 1, note: 'n', days: 0 }, ' my shop '), { pricePaise: 1, note: 'n', days: 0, use: 'my shop' });
  const a = (state: Ask['state'], side: Ask['side']) => stateWords({ state, side } as Ask, t); for (const s of ['asked', 'agreed', 'ended', 'no', 'cancelled'] as const) assert.doesNotMatch(a(s, 'out'), /^You may use/); assert.match(a('active', 'out'), /^You may use/); });
test('the card is gone while its switch is off', () => assert.match(readFileSync(new URL('../src/components/PostTerms.tsx', import.meta.url), 'utf8'), /contentLicencePaid === true/));

import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { KEEP_MS, keepKey, kept } from '../src/lib/keepTextRule.ts'; import { waitStep } from '../src/lib/rajiChat.ts';
const src = (f: string) => fs.readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('kept words come back for a week, for this account only', () => {
  const now = 1_800_000_000_000, raw = JSON.stringify({ t: 'My video', at: now - 1000 });
  assert.equal(kept(raw, now), 'My video'); assert.equal(kept(raw, now + KEEP_MS), ''); assert.equal(kept(null, now), ''); assert.equal(kept('{bad', now), ''); assert.equal(kept('{"t":5,"at":1}', now), '');
  assert.notEqual(keepKey('usr_a', 'x'), keepKey('usr_b', 'x')); assert.ok(!keepKey('usr_ab', 'x').startsWith(keepKey('usr_a', '')));      // one account's sign-out never clears another's
});
test('the waiting words change as the wait grows', () => { assert.deepEqual([0, 3, 4, 11, 12, 60].map(waitStep), ['writing', 'writing', 'still', 'still', 'slow', 'slow']); });
test('RAJI can be asked again after an error or Stop, on both pages', () => {
  assert.match(src('screens/RjiAi.tsx'), /\{!busy && i === lines\.length - 1 && lastAsk\(lines\) >= 0 \?/); assert.match(src('screens/RajiAsk.tsx'), /send\(t\.q, t\.at, t\.why, true\)/);
});

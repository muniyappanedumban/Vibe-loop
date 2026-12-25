// A Story keeps its time in the line at the top (components/StoryLine.tsx): the page is not drawn again ten times a second, the end is told once, and it
// waits while another page lies over it (before: Settings opened from a Story closed by itself when the Story had run out).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { tick } from '../src/lib/storyTime';
import { storySecs } from '../src/lib/storyRoom';

const run = (part: () => number, most = 2000) => { let at = 0, ends = 0, n = 0; while (n < most && !ends) { const r = tick(at, part()); at = r.at; if (r.ended) ends++; n++; } return { n, at, ends }; };
test('a picture runs 5 seconds, a chain frame 5, a Mood 6: the end is told once, and nothing runs past it', () => {
  assert.deepEqual(run(() => 0.1 / storySecs(0)), { n: 50, at: 1, ends: 1 }); assert.deepEqual(run(() => 0.02), { n: 50, at: 1, ends: 1 }); assert.deepEqual(run(() => 0.1 / 6), { n: 60, at: 1, ends: 1 });
  assert.deepEqual(tick(1, 0.5), { at: 1, ended: false });
});
test('a video whose length comes later goes on from where it is', () => {
  let k = 0; const r = run(() => 0.1 / storySecs(++k > 10 ? 20 : -1)); assert.ok(r.n > 190 && r.n < 201, String(r.n));      // 1 s at the unknown pace, the rest at its own
});
test('an odd part never turns the line back', () => { assert.deepEqual(tick(0.4, -1), { at: 0.4, ended: false }); assert.deepEqual(tick(0.4, NaN), { at: 0.4, ended: false }); });
test('the three Story pages use the line, and none keeps a clock of its own', () => {
  for (const f of ['screens/Social.tsx', 'screens/Chains.tsx', 'chat/screens/Mood.tsx']) { const s = readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8'); assert.match(s, /<StoryLine /, f); assert.doesNotMatch(s, /setInterval\([^;]*, 100\)/, f); }
  const line = readFileSync(new URL('../src/components/StoryLine.tsx', import.meta.url), 'utf8'); assert.match(line, /runs && front && awake && !full/); assert.match(line, /useNativeDriver: true/);
});

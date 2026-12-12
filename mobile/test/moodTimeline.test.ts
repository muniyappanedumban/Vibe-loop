// L1648 My moods over time: the card's shaping (newest week first, empty weeks left out, most used moods first).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { topMoods, weekRows } from '../src/lib/moodTimeline.ts';

const d = { weeks: [{ week: '2026-11-30', moods: { calm: 1 } }, { week: '2026-12-07', moods: {} }, { week: '2026-12-14', moods: { hype: 3, calm: 1 } }], totals: { calm: 2, hype: 3, zero: 0 } };
test('moods most used first, none with zero', () => assert.deepEqual(topMoods(d), ['hype', 'calm']));
test('weeks newest first, empty weeks left out, shares of the busiest week', () => {
  const r = weekRows(d, topMoods(d));
  assert.deepEqual(r.map(x => x.week), ['2026-12-14', '2026-11-30']); assert.equal(r[0].top, 'hype');
  assert.equal(r[0].parts[0].share, 0.75); assert.equal(r[1].parts[1].share, 0.25);
});
test('the card reads its own switch and nothing about anybody else', () => {
  const s = readFileSync(new URL('../src/components/MoodTimelineCard.tsx', import.meta.url), 'utf8');
  assert.match(s, /useSwitch\('moodTimeline'\)/); assert.match(s, /\/me\/moods\/timeline/); assert.doesNotMatch(s, /C\.mint/);
});

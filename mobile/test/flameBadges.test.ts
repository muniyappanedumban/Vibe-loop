// L1567 friend badges: a flame beside a friend with a Chat Flame of 3+ days, behind flameBadges AND Chat Flame (both OFF by default).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { flameOf, FLAME_MIN } from '../src/chat/flameBadge.ts';
test('a badge only from FLAME_MIN days', () => {
  const rows = [{ convId: 'a', current: 2 }, { convId: 'b', current: 5 }];
  assert.equal(FLAME_MIN, 3); assert.equal(flameOf(rows, 'a'), 0); assert.equal(flameOf(rows, 'b'), 5); assert.equal(flameOf(null, 'b'), 0);
});
test('read from the existing Chat Flame list, only with both switches on', () => {
  const s = readFileSync(new URL('../src/chat/screens/ChatListV2.tsx', import.meta.url), 'utf8');
  assert.match(s, /useFeature\('flameBadges'\), csOn = useConfig\(c => \(c\.cfg as any\)\.addons\?\.hush\?\.chatStreak !== false\)/);   // the add-on lives in cfg.addons (features never had it)
  assert.match(s, /call<any\[\]>\('GET', `\/addons\/b14\/streaks\?tz=330&badges=1`\)/);
});

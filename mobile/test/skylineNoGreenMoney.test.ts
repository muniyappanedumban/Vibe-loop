// R190 "no green anywhere" under Skyline, for the money screens' own hard-coded greens (the theme's C.mint and C.money are
// already blue under Skyline). Each green stays only as the OFF side of a skyline check, so OFF looks exactly as today.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const GREEN = /#(0D795C|127a46|2FB67C)\b/i;
const files = ['screens/Money2.tsx', 'screens/Payments.tsx', 'screens/Payouts.tsx', 'screens/Money.tsx'];

test('money screens: a hard-coded green is only ever the OFF side of the skyline switch', () => {
  const bad: string[] = [];
  for (const f of files) {
    const s = readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
    s.split('\n').forEach((l, i) => { if (GREEN.test(l) && !/skyOn \?/.test(l) && !/^const TONE\b/.test(l)) bad.push(`${f}:${i + 1}`); });
    if (GREEN.test(s)) assert.match(s, /const skyOn = useSwitch\('skyline'\);/, f);
  }
  assert.deepEqual(bad, []);
  const pay = readFileSync(new URL('../src/screens/Payments.tsx', import.meta.url), 'utf8');
  assert.match(pay, /color: skyOn && o\.status === 'paid' \? C\.money : TONE\[o\.status\]/);      // TONE's green is only read with Skyline OFF
});

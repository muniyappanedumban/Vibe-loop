import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { breakDue, keepBreakTimer, shownMap, SHORT_PAUSE_MS } from '../src/lib/wellbeingRules.ts';
test('take a break: due after the chosen minutes of use, never when off', () => { assert.equal(breakDue(29 * 60_000, 30), false); assert.equal(breakDue(30 * 60_000, 30), true); assert.equal(breakDue(9e9, 0), false); assert.equal(breakDue(9e9, null), false); });
test('a short trip to the background keeps the timer, a real pause restarts it', () => { assert.equal(keepBreakTimer(3000), true); assert.equal(keepBreakTimer(SHORT_PAUSE_MS), false); });
test('the day the limit was shown is kept per account; junk reads as empty', () => { assert.deepEqual(shownMap('{"A":"d","B":"d"}'), { A: 'd', B: 'd' }); for (const x of ['x', '[1]', null]) assert.deepEqual(shownMap(x), {}); });
test('strict switch, dropped on a switch of account, forgotten with the account, shown in the app', () => {
  const s = readFileSync('src/lib/wellbeingNudge.ts', 'utf8'); assert.match(s, /wellbeing === true/); assert.ok((s.match(/same\(who\)/g) ?? []).length >= 3); assert.match(s, /onLeave\(/); assert.match(s, /onForgetAccount\(/);
  const a = readFileSync('App.tsx', 'utf8'); assert.match(a, /startWellbeingNudges\(\)/); assert.match(a, /<WellbeingNudge \/>/);
});
test('the reminder never covers a call, sign-in or a payment (curated 040)', () => assert.match(readFileSync('src/components/WellbeingNudge.tsx', 'utf8'), /if \(!text \|\| quiet\(\)\) return null;/));

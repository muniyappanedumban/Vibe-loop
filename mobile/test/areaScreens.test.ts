// The area screens (features.areaScreens, OFF): first views for pages the app has; the page as before while the switch is off.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { ringsOf, swipeOf, topOf, wholeOf } from '../src/engines/areaRules.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
test('rings: only open parts, a full ring stays full, nothing noted is zero and never a wrong number', () => {
  const r = ringsOf({ steps: 9000, water: 4, meals: NaN }, ['steps', 'water', 'meals']); assert.deepEqual(r.map(x => [x.key, x.part]), [['steps', 1], ['water', 0.5], ['meals', 0]]); assert.equal(wholeOf(r), 50); assert.equal(wholeOf([]), 0); assert.deepEqual(ringsOf({ steps: 5 }, []), []);
});
test('jobs: put aside goes on, the end is said, a short drag is no answer', () => {
  const J = [{ id: 'a' }, { id: 'b' }]; assert.equal(topOf(J, []).top!.id, 'a'); assert.deepEqual(topOf(J, ['a']), { top: J[1], next: null, left: 1 }); assert.equal(topOf(J, ['a', 'b']).top, null); assert.deepEqual([swipeOf(60), swipeOf(-60), swipeOf(150), swipeOf(-150)], [null, null, 'open', 'aside']);
});
test('wired behind one switch; nothing is sent or stored; Help never says it calls 112', () => {
  for (const f of ['screens/MyDay.tsx', 'screens/SafetyCentre.tsx', 'screens/Jobs.tsx', 'screens/extras/B12.tsx', 'chat/screens/People.tsx']) assert.match(src(f), /useSwitch\('areaScreens'\)/, f);
  const a = src('engines/AreaLook.tsx'); assert.doesNotMatch(a, /call\(|AsyncStorage|fetch\(/); assert.match(a, /It does not call 112\./); assert.match(a, /never asks you for money/);
});

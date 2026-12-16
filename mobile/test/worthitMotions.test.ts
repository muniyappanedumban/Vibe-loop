// WorthIt motions: each listed one that has a real element is played by it, OFF by default and off under Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
const PLAYED = ['01', '02', '03', '05', '09', '17', '25', '26', '27', '28', '29', '33', '38', '39', '41', '42', '43', '45', '54', '55', '56', '57', '60', '62', '64', '65'];
test('every connected WorthIt motion has exactly one renderer', () => {
  const s = at('../src/screens/WorthIt.tsx') + at('../src/components/WorthItLine.tsx');
  const found = [...s.matchAll(/<Ev [^>]*?motionKey="both\.moment_worthit_(\d\d)"/g)].map(m => m[1]).sort();
  assert.deepEqual(found, PLAYED);
});
test('they are OFF until the admin turns them on, and Reduce Motion stops them', () => {
  for (const n of PLAYED) { const k = `both.moment_worthit_${n}`; const on = { motion: { places: { [k]: true } } };
    assert.equal(placeAllowed(ROWS[k], {}, k, false), false); assert.equal(placeAllowed(ROWS[k], on, k, false), true); assert.equal(placeAllowed(ROWS[k], on, k, true), false); }
});
test('a motion for an event waits for the event, and none can loop', () => {
  const s = at('../src/lib/motionEvent.tsx'); assert.match(s, /changesOnly=\{'trigger' in p\}/); assert.match(s, /Exclude<FxKind, 'sway' \| 'float' \| 'nudge'>/);
});

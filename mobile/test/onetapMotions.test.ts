// OneTap motions: only for states and parts that exist; OFF by default and off under Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
const s = at('../src/screens/OneTap.tsx'); const PLAYED = ['21', '22', '40', '41', '42', '43', '44', '48', '50', '51', '61', '64', '66'];
test('the connected OneTap motions are exactly these, and the order state really plays its own', () => {
  assert.deepEqual([...new Set([...s.matchAll(/both\.moment_onetap_(\d\d)/g)].map(m => m[1]))].sort(), PLAYED);
  assert.match(s, /<Ev motionKey=\{stateMotion\(o\.app, o\.state\)\} kind="rise" trigger=\{o\.state\}><Text/);
  for (const n of ['21', '22', '64']) assert.match(s, new RegExp(`<Ev [^>]*motionKey="both\\.moment_onetap_${n}"`));
});
test('every state the app has words for has a motion, and anything else counts as not known', () => {
  const words = at('../src/lib/onetapRules.ts').match(/const STATE: Record<string, string> = \{([^}]*)\}/)![1]; const map = s.match(/const STATE_MOTION: Record<string, string> = \{([^}]*)\}/)![1];
  for (const [, k] of words.matchAll(/(\w+):/g)) assert.ok(k === 'done' || new RegExp(`\\b${k}:`).test(map), k);
  assert.match(s, /: 'both\.moment_onetap_42'\)/);
});
test('OFF until the admin turns them on, and Reduce Motion stops them', () => {
  for (const n of PLAYED) { const k = `both.moment_onetap_${n}`; const on = { motion: { places: { [k]: true } } };
    assert.equal(placeAllowed(ROWS[k], {}, k, false), false); assert.equal(placeAllowed(ROWS[k], on, k, false), true); assert.equal(placeAllowed(ROWS[k], on, k, true), false); }
});

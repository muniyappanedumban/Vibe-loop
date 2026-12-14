// Group call: motions that nothing played before; OFF until the admin, off under Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
const KEYS = ['hush.incoming_call', 'hush.connected', 'hush.call_ended', 'hush.mute_in_call', 'hush.raise_hand', 'hush.screen_share', 'hush.r72_hush_calls_active_speaker_outline'];
test('each has one renderer in GroupCall.tsx and is OFF by default', () => {
  const s = at('../src/chat/screens/GroupCall.tsx'); assert.deepEqual([...s.matchAll(/<Ev [^>]*?motionKey="(hush\.\w+)"/g)].map(m => m[1]).sort(), [...KEYS].sort());
  for (const k of KEYS) { const on = { motion: { places: { [k]: true } } }; assert.equal(placeAllowed(ROWS[k], {}, k, false), false, k); assert.equal(placeAllowed(ROWS[k], on, k, false), true, k); assert.equal(placeAllowed(ROWS[k], on, k, true), false, k); }
});
test('call buttons are wrapped from outside: Btn is a new component on every redraw', () => {
  const s = at('../src/chat/screens/GroupCall.tsx'); const b = s.slice(s.indexOf('const Btn = ('), s.indexOf('void tick;')); assert.ok(b.length > 50 && !b.includes('<Ev'));
});

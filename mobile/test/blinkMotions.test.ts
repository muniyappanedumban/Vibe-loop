// Blink and feed motions in Social.tsx that nothing played before: one renderer each, OFF until the admin, off under Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
const KEYS = ['unseen_ring', 'seen_ring', 'add_blink', 'r72_glow_feed_comment_count_tick', 'open_blink', 'next_blink', 'blink_poll', 'close_friends_tag', 'quick_reactions',
  'like_on_flick', 'follow_from_flick', 'swipe_next', 'sound_tag', 'loading_flick', 'progress_bars', 'pause'].map(k => `glow.${k}`);
test('each is played by exactly one element in Social.tsx, OFF by default', () => {
  const s = at('../src/screens/Social.tsx'); const found = [...s.matchAll(/<Ev [^>]*?motionKey="(glow\.\w+)"/g)].map(m => m[1]).sort(); assert.deepEqual(found, [...KEYS].sort());
  for (const k of KEYS) { const on = { motion: { places: { [k]: true } } }; assert.equal(placeAllowed(ROWS[k], {}, k, false), false, k); assert.equal(placeAllowed(ROWS[k], on, k, false), true, k); assert.equal(placeAllowed(ROWS[k], on, k, true), false, k); }
});

// Carousel dots and the Blink viewer's replies and views: motions that nothing played before; OFF until the admin, off under Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
const IN = { '../src/screens/PostMedia.tsx': ['glow.carousel_dots'], '../src/chat/screens/Parity.tsx': ['glow.reply_bar', 'glow.viewers_list', 'hush.call_log', 'hush.call_quality', 'hush.camera_flip', 'hush.add_to_call', 'hush.call_hold', 'hush.expiry', 'hush.voice_video_switch', 'hush.magic_filter_swipe', 'hush.ringing_out', 'hush.r72_hush_calls_missed_call_tint', 'hush.r72_hush_calls_call_controls_auto_hide', 'hush.zap_open'] };   // + R72 missed label (vibeloop4)
for (const [f, keys] of Object.entries(IN)) test(`${f}: each has one renderer and is OFF by default`, () => {
  assert.deepEqual([...at(f).matchAll(/<Ev [^>]*?motionKey="([a-z0-9_.]+)"/g)].map(m => m[1]).sort(), [...keys].sort());
  for (const k of keys) { const on = { motion: { places: { [k]: true } } }; assert.equal(placeAllowed(ROWS[k], {}, k, false), false, k); assert.equal(placeAllowed(ROWS[k], on, k, false), true, k); assert.equal(placeAllowed(ROWS[k], on, k, true), false, k); }
});

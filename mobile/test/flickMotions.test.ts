// The Flicks player: motions that nothing played before; OFF until the admin, off under Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
const IN = { '../src/screens/Social.tsx': ['glow.like_on_flick', 'glow.pause', 'glow.follow_from_flick', 'glow.swipe_next', 'glow.sound_tag', 'glow.loading_flick'], '../src/components/VideoClip.tsx': ['glow.mute_toggle'] };
test('each has one renderer and is OFF by default', () => {
  for (const [f, keys] of Object.entries(IN)) for (const k of keys) { assert.equal(at(f).split(`<Ev motionKey="${k}"`).length, 2, k);
    const on = { motion: { places: { [k]: true } } }; assert.equal(placeAllowed(ROWS[k], {}, k, false), false, k); assert.equal(placeAllowed(ROWS[k], on, k, false), true, k); assert.equal(placeAllowed(ROWS[k], on, k, true), false, k); }
});
test('the speaker stays still on a one-time video (a Hush Zap) and in the full-screen viewer', () => { assert.ok(at('../src/components/VideoClip.tsx').includes('glow.mute_toggle" kind="pop" when={sound && !once && !seek}')); });

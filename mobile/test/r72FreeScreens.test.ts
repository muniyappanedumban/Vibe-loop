// R72 motions that had a style but nothing that played them: each now has one renderer, OFF by default, off under Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
const WHERE: Record<string, string[]> = {
  Games: ['glow.r72_glow_extras_game_tile_flip_in', 'glow.r72_glow_extras_memory_card_flip', 'glow.r72_glow_extras_memory_pair_match'],
  Security: ['hush.r72_hush_safety_privacy_two_step_enabled_shield'], LevelUp: ['both.r72_shared_lesson_progress_dots'],
  Orbit: ['hush.live_pin', 'hush.share_timer', 'hush.r72_orbit_location_sharing_share_ends_soon_ring'], PayoutDetails: ['both.r72_shared_bank_verified_tick'],
  Studio: ['glow.lens_pick', 'glow.schedule_post', 'glow.upload_progress', 'glow.publish'],
  LiveRoom: ['glow.live_comments', 'glow.host_joins_guest', 'glow.end_of_live_summary', 'glow.r72_glow_live_live_ended_fade_card', 'glow.r72_glow_live_hearts_stream_right', 'glow.r72_glow_live_qa_question_card_slide', 'glow.r72_glow_live_split_screen_guest_slide'],
  SignIn: ['glow.r72_profile_creator_handle_available_tick', 'glow.r72_profile_creator_handle_taken_shake_soft', 'both.r72_shared_resend_code_timer'],
  Extras: ['both.data_saver', 'both.keyboard_look'],
  Privacy: ['both.r72_shared_standing_status_settle'],
  OutboxScreen: ['both.r72_shared_outbox_retry_spin', 'both.r72_shared_outbox_cleared_fade'],
};
for (const [file, keys] of Object.entries(WHERE)) test(`${file}: its motions are played`, () => {
  const s = at(`../src/screens/${file}.tsx`);
  for (const k of keys) { const on = { motion: { places: { [k]: true } } };
    assert.equal([...s.matchAll(/<Ev [^>]*?motionKey="([a-z0-9_.]+)"/g)].filter(m => m[1] === k).length, 1, k);
    assert.equal(placeAllowed(ROWS[k], {}, k, false), false, k); assert.equal(placeAllowed(ROWS[k], on, k, false), true, k); assert.equal(placeAllowed(ROWS[k], on, k, true), false, k); }
});
test('"All sent" moves only when something was waiting', () => assert.match(at('../src/screens/OutboxScreen.tsx'), /outbox_cleared_fade" kind="rise" when=\{had\.current\}/));
test('a live room\'s older comments stay still when it opens; only new ones move', () => {
  const s = readFileSync(new URL('../src/screens/LiveRoom.tsx', import.meta.url), 'utf8');
  assert.ok(s.includes('motionKey="glow.live_comments" kind="rise" when={m.at > (opened.current ?? Infinity)}'));
  assert.ok(s.indexOf('if (opened.current === null) opened.current') < s.indexOf('setMsgs(m => addNew(m, r))'));
});

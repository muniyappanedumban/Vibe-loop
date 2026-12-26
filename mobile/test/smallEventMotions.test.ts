// Listed motions, each played by one real change, OFF by default and off under Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const at = (p: string) => __RFS(new URL(p, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
const PLAYS: [string, string, string][] = [
  ['screens/Saathi', 'both.thinking', 'when={busy} trigger={busy}'],
  ['screens/Saathi', 'both.answer_reveal', "when={l.from === 'saathi' && i > 0}"],
  ['screens/extras/B6', 'hush.rsvp', 'trigger={p.counts.yes}'],
  ['screens/Orbit', 'hush.stop_sharing', 'when={!mine?.active} trigger={!!mine?.active}'],
  ['chat/screens/GroupInfo', 'hush.group_slow_mode', 'trigger={g.slowModeSec}'],
  ['screens/extras/B14', 'hush.vote_results', 'when={p.closed} trigger={p.closed}'],
  ['chat/ChatSafety', 'both.r132_safety_report_sent', "when={sent === 'sent'} trigger={sent}"],
  ['chat/screens/HushSettings', 'both.storage_cleanup', 'trigger={cleared}'],
  ['screens/MyTrust', 'glow.r132_trust_check_approved', "when={c.status === 'approved'} trigger={c.status}"],
  ['screens/MyTrust', 'glow.r132_trust_check_rejected_refund', "when={c.status === 'refused'} trigger={c.status}"],
  ['screens/MyTrust', 'glow.r132_trust_vault_doc_verified', "when={x.status === 'accepted'} trigger={x.status}"],
  ['screens/MyTrust', 'glow.r132_trust_vault_doc_again', "when={x.status === 'reupload'} trigger={x.status}"],
  ['screens/MyTrust', 'glow.r132_trust_vault_doc_review', "when={x.status === 'in_review'} trigger={x.status}"],
  ['screens/MyTrust', 'glow.r132_trust_vault_doc_add', "when={d.files.length > 0} trigger={d.files.length}"],
  ['screens/MyTrust', 'glow.r132_seals_seal_choose', "trigger={kind === x.kind}"],
  ['screens/MyTrust', 'glow.r132_trust_trustcheck_step', "trigger={slab === k}"],
  ['screens/MyTrust', 'glow.r132_seals_seal_where_shows', "trigger={scope === k}"],
  ['screens/MyTrust', 'glow.r132_trust_eligibility_pass', "when={needs.every(n => n.have)}"],
  ['screens/MyTrust', 'glow.r132_trust_vault_consent', "when={ok} trigger={ok}"],
  ['chat/screens/People', 'hush.id_card', 'kind="pop"'],
  ['chat/screens/Parity', 'hush.call_log', 'kind="rise"'],
  ['chat/Wallpaper', 'both.wallpaper_pick', 'when={active} trigger={active}'],
  ['screens/MyTrust', 'both.r132_screen_choose_seal_enter', 'kind="rise"'],
  ['screens/MyTrust', 'both.r132_screen_doc_upload_enter', 'kind="rise"'],
  ['screens/AudioStudio', 'both.r132_screen_audio_library_enter', 'kind="rise"'],
  ['screens/Extras', 'both.r132_screen_privacy_enter', 'kind="rise"'],
  ['chat/screens/Me', 'both.r132_screen_language_enter', 'kind="rise"'],
  ['screens/Studio', 'glow.draft_saved', 'when={savedOnce.current} trigger={savedOnce.current}'],
  ['chat/VoiceNote', 'hush.voice_speed', 'trigger={rate}'],
  ['chat/screens/GroupCall', 'hush.screen_share', 'trigger={sharing}'],
  ['screens/JoinClips', 'glow.r132_studio_render_done', 'kind="pop"'],
  ['screens/Duet', 'glow.duet_split', 'trigger={layout}'],
  ['screens/Winners', 'both.apply_sent', 'when={sent === x.id}'],
  ['screens/Saathi', 'both.hand_off_to_a_person', 'kind="rise"'],
  ['chat/screens/Parity', 'hush.ringing_out', "when={state === 'ringing'}"],
  ['chat/screens/Parity', 'hush.call_quality', 'trigger={quality}'],
  ['chat/screens/Parity', 'hush.camera_flip', 'trigger={flips}'],
  ['chat/screens/ChatBackup', 'hush.backup_progress', "trigger={busy?.replace(/\\d+/g, '')}"],
  ['screens/DeviceSignIn', 'hush.device_linked', 'trigger={linked}'],
  ['screens/extras/B10', 'hush.event_reminder', 'when={asked === c.id}'],
  ['screens/LifeReel', 'glow.lifereel_intro', 'kind="rise"'],
  ['screens/LifeReel', 'glow.lifereel_chapters', 'trigger={i}'],
  ['screens/LifeReel', 'glow.lifereel_share', 'kind="pop"'],
  ['screens/MyTrust', 'glow.r132_seals_seal_appear', 'kind="pop"'],
  ['screens/MyTrust', 'glow.r132_seals_seal_tier_switch', 'trigger={s.plan}'],
  ['chat/screens/ChatBackup', 'hush.backup_done', 'when={made > 0} trigger={made}'],
  ['chat/screens/Parity', 'hush.magic_filter_swipe', 'when={lens === l.key} trigger={lens}'],
  ['chat/screens/QrJoin', 'hush.scanner', 'kind="pop"'],
  ['components/BlockedPost', 'both.r132_safety_blocked_notice', 'kind="wobble"'],
];
for (const [file, key, rule] of PLAYS) test(`${key} plays on its own event only`, () => {
  const s = at(`../src/${file}.tsx`); const tag = s.split(`<Ev motionKey="${key}"`);
  assert.equal(tag.length, 2, 'one place'); assert.ok(tag[1].slice(0, tag[1].indexOf('><')).includes(rule), rule);
  const on = { motion: { places: { [key]: true } } };
  assert.equal(placeAllowed(ROWS[key], {}, key, false), false); assert.equal(placeAllowed(ROWS[key], on, key, false), true); assert.equal(placeAllowed(ROWS[key], on, key, true), false);
});
test('hush.invite_qr plays for each new invite code', () => assert.ok(at('../src/chat/screens/QrJoin.tsx').includes('<Ev key={fresh.link} motionKey="hush.invite_qr" kind="pop">')));
test('the reminder motion plays once: a section opened again later has nothing left to play', () => {
  assert.match(__RFS(new URL('../src/screens/extras/B10.tsx', import.meta.url), 'utf8'), /setTimeout\(\(\) => setAsked\(null\), 1500\)[^\n]*\[d\]\)/);
});

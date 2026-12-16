// The last open motion places (16 Dec): each plays on its own event, is OFF until the admin allows it, and never with Reduce Motion.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { tileMoment } from '../src/lib/appTileMoment.ts'; import { adButtonArt } from '../src/lib/adButton.ts';
import { placeAllowed } from '../src/lib/motionAllow.ts';
import { MOTION_NO_SCREEN } from '../src/lib/motionNoScreen.ts';
const at = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
const CAT = JSON.parse(at('lib/motionCatalogue.json')) as { key: string }[]; const ROWS: Record<string, any> = Object.fromEntries(CAT.map(r => [r.key, r]));
const PLAYS: [string, string, string][] = [
  ['components/WorthItLine', 'both.moment_worthit_02', 'when={tap > 0} trigger={tap}'],
  ['components/PromoSlot', 'both.moment_onetap_69', "when={L.look === 'story'}"],
  ['components/SwipeRow', 'hush.swipe_actions', 'when={open} trigger={open}'],
  ['components/SeekBar', 'glow.scrub', 'when={!!hold && hold.at === null}'],
  ['components/TouchLayers', 'glow.text_tool', "trigger={list.filter(x => x.kind === 'text').length}"],
  ['components/LooksCarousel', 'glow.filter_swipe', 'when={value === k}'],
  ['navigation/TabBar', 'glow.make_button', 'when={make > 0} trigger={make}'],
  ['navigation/SkylineTabBar', 'glow.make_button', 'when={make > 0} trigger={make}'],
  ['chat/screens/ChatBackup', 'hush.backup_partial', 'when={missed > 0}'],
  ['chat/screens/Parity', 'hush.zap_open', 'when={ready} trigger={ready}'],
  ['chat/screens/Chats', 'hush.draft_restored', 'when={draftBack > 0} trigger={draftBack}'],
  ['chat/screens/Chats', 'hush.moment_sent', 'when={me && justNow(msg.at)}'],
  ['chat/screens/Chats', 'hush.moment_opened', 'trigger={!!msg.opened}'],
  ['chat/screens/Chats', 'hush.album_open', 'when={tapped.id === x.id}'],
  ['screens/Memberships', 'glow.r132_creators_price_limit_hint', 'when={noPrice > 0}'],
  ['screens/VideoTimeline', 'glow.r132_studio_editor_trim', 'trigger={e.end - e.start}'],
  ['screens/games16/FootballMatch', 'glow.game_football_pass', "when={a === 'pass' && passed > 0}"],
];
for (const [file, key, rule] of PLAYS) test(`${file}: ${key} plays on its own event only`, () => {
  const tag = at(`${file}.tsx`).split(`motionKey="${key}"`); assert.equal(tag.length, 2, 'one place'); assert.ok(tag[1].slice(0, 220).includes(rule), rule);
  const on = { motion: { places: { [key]: true } } };
  assert.equal(placeAllowed(ROWS[key], {}, key, false), false); assert.equal(placeAllowed(ROWS[key], on, key, false), true); assert.equal(placeAllowed(ROWS[key], on, key, true), false);
});
test('an app tile shows what came of the press; another app has only the two drawings that fit every app', () => {
  assert.equal(tileMoment('nxaride', 'opened'), 'both.moment_onetap_15'); assert.equal(tileMoment('nxaride', 'back'), 'both.moment_onetap_19');
  assert.equal(tileMoment('other', 'missing'), 'both.moment_onetap_16'); assert.equal(tileMoment('other', 'store'), 'both.moment_onetap_17'); assert.equal(tileMoment('other', 'rest'), null);
});
test('an ad button has a drawing only for buying, getting an app and reaching the business', () => {
  assert.equal(adButtonArt('Order now'), 'both.moment_adsloc_41'); assert.equal(adButtonArt('Install'), 'both.moment_adsloc_42'); assert.equal(adButtonArt('Call now'), 'both.moment_adsloc_43'); assert.equal(adButtonArt('Learn more'), null);
});
test('no app place is left open: each is wired or has its reason', () => assert.deepEqual(MOTION_NO_SCREEN, []));

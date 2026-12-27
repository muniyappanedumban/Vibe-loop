import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
// Owner-approved catalogue places (28 Nov) wired in batches. Each wiring = a literal useMotion key + an Fx that renders
// the same element when off (Reduce Motion / admin switch), so nothing is decorative-only or layout-changing.
test('batch 1 — Hush messages: send, reactions, star, read ticks', () => {
  const s = __RFS('src/chat/screens/Chats.tsx', 'utf8');
  for (const k of ['hush.send_message', 'hush.reactions', 'hush.star_message', 'hush.delivered_read']) assert.match(s, new RegExp(`useMotion\\('${k.replace('.', '\\.')}'\\)`), k);
  assert.match(s, /<Fx on=\{moSend && me && !!msg\.pending\} kind="rise"/, 'only a just-sent message rises (not every bubble on open)');
  assert.match(s, /<Fx on=\{moReact\} kind="pop" changesOnly trigger=\{msg\.reactions\.length\}/);
});
test('Fx keeps one element type when off (no remount) — the guarantee every wired place relies on', () => {
  assert.match(__RFS('src/lib/motion.tsx', 'utf8'), /if \(!on\) return <Animated\.View style=\{style\}>\{children\}<\/Animated\.View>;/);
});
test('MF1: changesOnly animates on a change after mount, never on mount', async () => {
  const src = __RFS('src/lib/motion.tsx', 'utf8');
  const { fxShouldRun } = await import('../src/lib/fxRule');
  assert.equal(fxShouldRun(true, false, 0, 0), false, 'mount: no pop');
  assert.equal(fxShouldRun(true, true, 1, 1), false, 'same value: no pop');
  assert.equal(fxShouldRun(true, true, 1, 2), true, 'changed: pop');
  assert.equal(fxShouldRun(false, false, 0, 0), true, 'one-shot places still run on mount');
  const c = __RFS('src/chat/screens/Chats.tsx', 'utf8');
  for (const k of ['moReact', 'moStar', 'moRead']) assert.match(c, new RegExp(`<Fx on=\\{${k}\\} kind="pop" changesOnly`), k);
  assert.match(src, /return useConfig\(s => motionAllowed\(s\.cfg, key, rm, picks\)\);/);
});
test('batch 2 — Hush chat list: rows rise on first load (keyed), unread/pin/mute pop only on change', () => {
  const s = __RFS('src/chat/screens/Chats.tsx', 'utf8');
  assert.match(s, /<Rise motionKey="hush\.chats_list" key=\{c\.id\} index=\{i\}( style=\{look\?\.cell\})?>/);
  for (const k of ['moUnread', 'moPin', 'moMute']) assert.match(s, new RegExp(`<Fx on=\\{${k}\\} kind="pop" changesOnly`), k);
});
test('batch 3 — poll in chat: a vote count pops only when it changes; list rows keep key c.id (re-sort moves, no re-rise)', () => {
  const s = __RFS('src/chat/screens/Chats.tsx', 'utf8');
  assert.match(s, /<Fx on=\{moPoll\} kind="pop" changesOnly trigger=\{o\.votes\}>/);
  assert.match(s, /<Rise motionKey="hush\.chats_list" key=\{c\.id\}/);
});
test('batch 4 — Hush jump-to-newest button: appears a screen above the end, pops in, scrolls down, honours Reduce Motion', () => {
  const s = __RFS('src/chat/screens/Chats.tsx', 'utf8');
  assert.match(s, /setJump\(j => \(j === far \? j : far\)\)/, 'state only flips, not every scroll event');
  assert.match(s, /<Fx on=\{moJump\} kind="pop"/); assert.match(s, /accessibilityLabel="Jump to the newest message"/);
  assert.match(s, /scrollToEnd\(\{ animated: !reduceMotion\(\) \}\)/);
});
test('batch 4b — typing dots: a real three-dot row while the other side types, announced politely, nudging only when motion is allowed', () => {
  const s = __RFS('src/chat/screens/Chats.tsx', 'utf8');
  assert.match(s, /\{typingNow \? <View accessibilityLiveRegion="polite"/); assert.match(s, /<Fx key=\{d\} on=\{moTyping\} kind="nudge">/);
});
test('batch 5 — Glow post card: like, save and share pop/slide only when they change', () => {
  const s = __RFS('src/screens/Social.tsx', 'utf8');
  for (const [k, kind] of [['moSave', 'pop'], ['moShare', 'slide']]) assert.match(s, new RegExp(`<Fx on=\\{${k}\\} kind="${kind}" changesOnly`), k);
});
test('glow.share_sent slides only on the person\'s own share tap; glow.like follows their own reaction', () => {
  const s = __RFS('src/screens/Social.tsx', 'utf8');
  assert.match(s, /kind="slide" changesOnly trigger=\{sharedTap\}/); assert.match(s, /setSharedTap\(n => n \+ 1\)/);
  assert.match(s, /<Fx on=\{mine \? moLike : moUnlike\} kind=\{mine \? 'pop' : 'drop'\} changesOnly trigger=\{mine \?\? ''\}>/);
});

test('Squad: friend request and accept pop only after the server says yes; the friends list rises only when its size changes', () => {
  const s = __RFS('src/chat/screens/People.tsx', 'utf8');
  assert.match(s, /useMotion\('hush.friend_request'\)/); assert.match(s, /useMotion\('hush.accept'\)/); assert.match(s, /useMotion\('hush.squad_list'\)/);
  assert.match(s, /<Fx on=\{moReq\} kind="pop" changesOnly trigger=\{sentN\}>/); assert.match(s, /friendRequest\([^\n]*\.then\(\(\) => \{ show\([^\n]*'Friend request sent'\)\); setSentN\(n => n \+ 1\)/);
  assert.match(s, /show\(`You and \$\{r.from.name\} are friends`\); setAcceptN\(n => n \+ 1\)/);
  assert.match(s, /<Fx on=\{moSquad\} kind="rise" changesOnly trigger=\{st.friends.length\}>/);
});

test('Hoods and Moods: join and mood share pop only after success; your Hoods list rises only when it changes', () => {
  const s = __RFS('src/chat/screens/People.tsx', 'utf8');
  for (const k of ['hush.hoods_groups', 'hush.join_group', 'hush.post_a_mood']) assert.ok(s.includes(`useMotion('${k}')`), k);
  assert.match(s, /if \(!r\?\.requested\) setJoinN\(n => n \+ 1\)/); assert.match(s, /show\(\$t\('[^']*', 'Joined'\)\); setJoinN\(n => n \+ 1\)/);
  assert.match(s, /<Fx on=\{moHoods\} kind="rise" changesOnly trigger=\{mine.length\}>/);
  assert.match(s, /`Mood shared for \$\{hours \?\? statusH\}h`\); setMoodN\(n => n \+ 1\)/);
});

test('Moods ring: the recent Moods grid rises only when the number of Moods changes', () => {
  const s = __RFS('src/chat/screens/People.tsx', 'utf8');
  assert.match(s, /const moRing = useMotion\('hush.moods_ring'\);\n  if \(!online\(\)\)/);
  assert.match(s, /<Fx on=\{moRing\} kind="rise" changesOnly trigger=\{others.length\}>/);
});

test('Channels: the subscribed list rises only when you subscribe or leave (hook before the switch-off return)', () => {
  const s = __RFS('src/chat/screens/Channels.tsx', 'utf8');
  assert.ok(s.indexOf("useMotion('hush.channels')") < s.indexOf('if (!on) return'));
  assert.match(s, /<Fx on=\{moCh\} kind="rise" changesOnly trigger=\{mine.subscribed.length\}>/);
});

test('Plan Board RSVP pops only when your saved answer (from the server) changes', () => {
  const s = __RFS('src/screens/extras/B6.tsx', 'utf8');
  assert.match(s, /const moEvent = useMotion\('hush.community_event'\)/);
  assert.match(s, /<Fx on=\{moEvent\} kind="pop" changesOnly trigger=\{p.me \?\? ''\}>/);
});

test('Glow post card: poll option pops when your saved vote lands on it; hidden / not-interested card rises in (it only mounts after the action)', () => {
  const s = __RFS('src/screens/Social.tsx', 'utf8');
  for (const k of ['glow.poll_vote', 'glow.hide_post', 'glow.not_interested']) assert.ok(s.includes(`useMotion('${k}')`), k);
  assert.match(s, /<Fx on=\{moPoll\} kind="pop" changesOnly trigger=\{\(p as any\)\.poll\.myVote === i\}>/);
  assert.match(s, /<Fx on=\{\['archived', 'muted'\]\.includes\(gone\.reason as string\) \? moHide : moNi\} kind="rise">/);
  assert.ok(s.indexOf("useMotion('glow.not_interested')") < s.indexOf('if (gone) return'));
});

test('Glow post menu: the options button pops when the menu opens or closes, never on first paint', () => {
  const s = __RFS('src/screens/Social.tsx', 'utf8');
  assert.match(s, /useMotion\('glow.post_menu'\)/); assert.match(s, /<Fx on=\{moMenu\} kind="pop" changesOnly trigger=\{menu\}>/);
});

test('Back to top (Glow only): the button rises in when it appears; Hush passes no glow flag so it stays still', () => {
  const s = __RFS('src/components/ScrollHost.tsx', 'utf8');
  assert.match(s, /const mo = useMotion\('glow.scroll_to_top'\) && glow;/); assert.ok(s.indexOf("useMotion('glow.scroll_to_top')") < s.indexOf('if (!show) return null'));
  assert.match(__RFS('src/components/UI.tsx', 'utf8'), /<BackToTop glow /); assert.doesNotMatch(__RFS('src/chat/ui.tsx', 'utf8'), /<BackToTop glow/);
});

test('Glow double-tap: the heart burst pops in on every media kind (it only mounts on a double tap)', () => {
  const s = __RFS('src/screens/Social.tsx', 'utf8');
  assert.match(s, /useMotion\('glow.double_tap_photo'\)/);
  assert.equal(s.split('<Fx on={moTap} kind="pop"><VibeMoji id={7} size={96} /></Fx>').length - 1, 3);
});

// One picture, then the real one (owner's phone, 27 Dec: blinking after sign-in). Read from the source: the pages draw natively.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ENGINE_KEYS } from '../src/lib/socialEngines.data'; import { LIVE } from '../src/lib/liveEngines.data';
const src = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');

test('Home: the first picture of a tab waits, and a refresh keeps the posts on screen', () => {
  const s = src('screens/Social.tsx');
  assert.match(s, /waiting = live && \(!asked \|\| srv\.loading\)/);
  assert.match(s, /\{waiting && !list\.length \? <View><SkeletonCard/);
  assert.match(s, /cursor \|\| x\.key === key \? \{\} : \{ items: \[\] \}/);
  assert.match(s, /if \(isOn\) fetchTab\(null\); \}, \[key, isOn\]/);      // signing in while Home stands there asks too: no endless wait
});
test('the grey waiting rows wear the look, and Hush its own', () => {
  const m = src('lib/motion.tsx');
  assert.doesNotMatch(m, /#E3E7F0/); assert.match(m, /hush \? CC\.line : C\.line/); assert.match(m, /hush \? CC\.surface : C\.surface/);
  for (const f of ['Chats', 'ChatListSimple', 'Channels', 'GroupInvites', 'GroupThread', 'Parity', 'HushSettings']) assert.doesNotMatch(src(`chat/screens/${f}.tsx`), /<ListSkeleton (?!hush)/, f);
});
test('planned calls, an open channel, the blocked list and the archive wait with the same rows', () => {
  assert.match(src('chat/CallsTop.tsx'), /if \(!rows\) return <ListSkeleton hush/); assert.doesNotMatch(src('chat/screens/Channels.tsx'), /ActivityIndicator/);
  assert.equal(src('chat/screens/HushSettings.tsx').split('!list ? <ListSkeleton hush').length, 3);
});
test('calls show waiting rows until both lists are here; a failed group list does not hold the others back', () => {
  const p = src('chat/screens/Parity.tsx');
  assert.match(p, /!soonOnly && !rows && !err \? <ListSkeleton hush/); assert.match(p, /catch\(\(\) => \{ if \(here\) setGroups\(\[\]\); \}\); else setGroups\(\[\]\)/);
});
test('after sign-in the person\'s own settings come before Home, with a limit', () => {
  assert.match(src('lib/afterLogin.ts'), /Promise\.race\(\[loadConfig\(\), new Promise<void>\(r => setTimeout\(r, 2500\)\)\]\)[\s\S]*navigation\.reset/);
});
test('places are kept: the Moods number and my own profile tabs', () => {
  assert.match(src('components/OwnScores.tsx'), /if \(!d && !waits\) return null/);
  assert.match(src('screens/Money.tsx'), /srv\?\.user\?\.parts \?\? myParts/);
});
test('an engine asks for itself: it leaned on the switch of another place, which is OFF as shipped, so every engine stood still', () => {
  assert.match(src('lib/engineRun.ts'), /const less = useStillFor\(key\)/);
  const places = new Set((JSON.parse(src('lib/motionCatalogue.json')) as { key: string }[]).map(x => x.key));
  assert.ok(places.has('glow.filter_swipe')); for (const k of [...ENGINE_KEYS, ...Object.keys(LIVE)]) assert.ok(!places.has(k), k);
});

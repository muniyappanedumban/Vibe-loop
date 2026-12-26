// Duplicates rows 13 and 14: one People page and one codes page in the simple version; the classic pages stay for the full version.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const rd = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
test('Squad and Connections open the same People page in the simple version only', () => {
  assert.match(rd('chat/screens/People.tsx'), /simple && online\(\) \? <PeopleSimple \{\.\.\.p\} \/> : <FriendsFull/); assert.match(rd('screens/Connections.tsx'), /simple && online\(\) \? <PeopleSimple \{\.\.\.p\} \/> : <ConnectionsFull/);
});
test('My code and Scan share one page; an opened link and a switched-off scanner keep their own rules', () => {
  const people = rd('chat/screens/People.tsx'), scan = rd('chat/screens/QrJoin.tsx');
  assert.match(people, /useSectionOn\('QrJoin'\)/); assert.match(people, /scan=\{scan && online\(\)/); assert.match(scan, /simple && !p\.route\?\.params\?\.token \? <CodePage first="scan"/);
});
test('nothing from the old pages is lost', () => {
  const s = rd('chat/screens/PeopleSimple.tsx');
  for (const w of ['chat.answer(r.id, true)', 'chat.answer(r.id, false)', 'chat.unfriend(', "'wave'", "'heart'", 'bestie: !', 'close: !', 'FriendCodeCard', 'VibeLinkCard', "'VibeCircle'", "'Orbit'", "'MutedAndBlocked', { module: 'hush' }", "'FollowRequests'", '/me/followers/', '/me/friend-requests/', "'MyCode'", 'Share.share']) assert.ok(s.includes(w), w);
});
test('"Unfollowed" is said only when the server says so', () => { assert.match(rd('chat/screens/PeopleSimple.tsx'), /r\?\.state === 'following'\) throw/); });
test('the simple Mood page folds the rarer choices away but never one that is in use', () => {
  const s = rd('chat/screens/People.tsx');
  for (const w of ["more || kind === 'mood'", "more || aud === 'ghost'", 'more || hideIds.length', 'Goes away after']) assert.ok(s.includes(w), w);
});
test('only one swiped row stays open', () => { assert.match(rd('components/SwipeRow.tsx'), /onPanResponderGrant: \(\) => \{ if \(shutOpen && shutOpen !== mine\) shutOpen\(\); shutOpen = mine; \}/); });
test('the simple group page never says Hood', () => {
  const s = rd('chat/screens/People.tsx'); const room = s.slice(s.indexOf('export function TownRoom'), s.indexOf('/** Hood Watch'));
  for (const m of room.matchAll(/\$t\("[^"]+", "([^"]*\bHood\b[^"]*)"\)/g)) assert.ok(room.slice(Math.max(0, m.index! - 160), m.index!).includes('simple ?'), m[1]);
});

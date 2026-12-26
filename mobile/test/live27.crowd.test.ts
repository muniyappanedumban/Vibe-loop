// Live engines, the crowd and the talk: what goes to the page is only what the app knows, short, and nothing a person may not see yet.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { beatsOf, floorOf, hintsOf, pollOf, roomsOf, starsOf, stationsOf, stormsOf, towersOf } from '../src/lib/live27/crowdReal';
const o = [{ text: 'A', votes: 3 }, { text: 'B', votes: 1 }], D = 86400_000, now = 1_000 * D;
test('a poll keeps its counts back until they may be seen, and needs two to six choices', () => {
  assert.deepEqual(pollOf('Q', o, null, true, false), { q: 'Q', options: [{ text: 'A', votes: 0 }, { text: 'B', votes: 0 }], mine: -1, open: true, shown: false });
  assert.deepEqual(pollOf('Q', o, 0, false, true)!.options.map(x => x.votes), [3, 1]); assert.equal(pollOf('Q', o.slice(1), 0, true, true), null); assert.equal(pollOf('Q', Array(7).fill(o[0]), 0, true, true), null);
});
test('towers count messages of each member, mine too, never deleted or automatic ones', () => {
  const m = [{ from: 'me', at: now - D }, { from: 'u2', at: now - 20 * D }, { from: 'u2', at: now - 60 * D }, { from: 'u2', at: now - D, deleted: true }, { from: 'u2', at: now - D, automatic: true }, { from: 'u2', at: now - 100 * D }];
  assert.deepEqual(towersOf([{ id: 'u1', name: 'One' }, { id: 'u2', name: 'Two' }, { id: 'u3', name: 'Three' }], m, 'u1', now), [{ name: 'Two', n: [0, 1, 2] }, { name: 'One', n: [1, 1, 1] }, { name: 'Three', n: [0, 0, 0] }]);
});
test('stations are the lives, rooms only the voice rooms', () => {
  const L = [{ id: 'a', title: 'Songs', mode: 'audio', host: { name: 'H' }, peakViewers: 4 }, { id: 'b', title: 'Cooking', mode: 'video' }, { id: 'c', title: 'Talk', mode: 'audio', peakViewers: 2 }];
  assert.deepEqual(stationsOf(L, 'with {name}').map(x => [x.id, x.line, x.voice]), [['a', 'with H', true], ['b', '', false], ['c', '', true]]); assert.deepEqual(roomsOf(L, '').map(x => [x.id, x.big]), [['a', 1], ['c', 0.5]]); assert.deepEqual(roomsOf([], ''), []);
});
test('hints are true and do not say the title', () => {
  const w = { movie: 'a movie', show: 'a show', one: 'one word', many: '{n} words', starts: 'starts with {x}' };
  assert.deepEqual(hintsOf('the long camp', 'movie', w), ['a movie', '3 words', 'starts with T']); assert.deepEqual(hintsOf('Sunday', 'show', w), ['a show', 'one word', 'starts with S']);
});
test('a star knows the one it answers, and a parent always stands before it', () => {
  const s = starsOf([{ id: 'r', text: 'reply', replyTo: 'a', at: 5 }, { id: 'a', text: 'first', at: 1, user: { name: 'N' } }, { id: 'x', text: '', replyTo: 'gone', at: 6 }], 'Someone');
  assert.deepEqual(s, [{ p: -1, who: 'N', text: 'first' }, { p: 0, who: 'Someone', text: 'reply' }, { p: -1, who: 'Someone', text: '…' }]);
});
test('the floor shows both sides by turns, the most backed first; storms keep an unknown count unknown', () => {
  const t = (argument: string, backers: number) => ({ argument, backers });
  assert.deepEqual(floorOf({ statement: 'S', sideA: 'A', sideB: 'B', countA: 2, countB: 1, topA: [t('low', 0), t('high', 3)], topB: [t('b', 1)] }).top, [{ text: 'high', b: false }, { text: 'b', b: true }, { text: 'low', b: false }]);
  assert.deepEqual(stormsOf([{ key: '#rain', viewers: 9 }, { key: 'bike', viewers: null }, { key: '' }]), [{ name: '#rain', n: 9 }, { name: '#bike', n: null }]);
});
test('a day with nothing known has no film; zero gets no card', () => {
  const w = { today: 'TODAY', unread: '{n} unread', due: '{n} due', overdue: '{n} late', near: 'near', bye: 'BYE' };
  assert.equal(beatsOf({ day: 'd', unread: 0, due: 0, overdue: 0, tags: [] }, w), null); assert.deepEqual(beatsOf({ day: 'd', unread: 2, due: 0, overdue: 0, tags: ['rain'] }, w)!.map(b => b.w), ['TODAY', 'd', '2 unread', '2', 'near', '#rain', 'BYE']);
});
test('every engine that belongs to another part has its door there', () => {
  const src = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
  for (const [p, d] of [['screens/LiveRoom.tsx', '<HotSeatDoor '], ['screens/LiveRoom.tsx', '<ChargeDoor '], ['screens/LiveRoom.tsx', '<LiquidDoor '], ['screens/LiveRoom.tsx', '<DialDoor '], ['chat/TownPolls.tsx', '<LiquidDoor '], ['screens/Social.tsx', 'inDetail ? <PostDoors '], ['screens/Micro.tsx', '<GalaxyDoor '], ['screens/Discover.tsx', '<StormDoor '], ['screens/extras/B2.tsx', '<FloorDoor '], ['screens/extras/B7.tsx', '<BlindDoor '], ['chat/screens/GroupInfo.tsx', '<GroupDoors '], ['chat/screens/People.tsx', '<TownRadar ']]) assert.ok(src(p).includes(d), p + d);
});

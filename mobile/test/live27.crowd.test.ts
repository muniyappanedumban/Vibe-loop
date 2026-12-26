// Live engines, the crowd and the talk: what goes to the page is only what the app knows, short, and nothing a person may not see yet.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import vm from 'node:vm';
import { beatsOf, floorOf, hintsOf, pollOf, roomsOf, starsOf, stationsOf, stormsOf, towersOf } from '../src/lib/live27/crowdReal';
const o = [{ text: 'A', votes: 3 }, { text: 'B', votes: 1 }], D = 86400_000, now = 1_000 * D;
test('a poll keeps its counts back until they may be seen, and needs two to six choices', () => {
  assert.deepEqual(pollOf('Q', o, null, true, false), { q: 'Q', options: [{ text: 'A', votes: 0 }, { text: 'B', votes: 0 }], mine: -1, open: true, shown: false });
  assert.deepEqual(pollOf('Q', o, 0, false, true)!.options.map(x => x.votes), [3, 1]); assert.equal(pollOf('Q', o.slice(1), 0, true, true), null); assert.equal(pollOf('Q', Array(7).fill(o[0]), 0, true, true), null);
});
test('towers count messages of each member, mine too, never deleted or automatic ones', () => {
  const m = [{ from: 'me', at: now - D }, { from: 'u2', at: now - 20 * D }, { from: 'u2', at: now - 60 * D }, { from: 'u2', at: now - D, deleted: true }, { from: 'u2', at: now - D, automatic: true }, { from: 'u2', at: now - D, kind: 'system' }, { from: 'u2', at: now - 100 * D }];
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

/** The drawing page itself, with a sheet that only remembers the words written on it. */
function sheet(id: string, data: unknown, say: Record<string, string> = {}) {
  const src = (f: string) => readFileSync(new URL('../../backend/app/assets/live/' + f, import.meta.url), 'utf8'); const wrote: string[] = [], acts: [string, unknown][] = [];
  const ctx: any = (canvas: any) => new Proxy({ canvas }, { get: (o: any, k) => k in o ? o[k] : k === 'measureText' ? (s: string) => ({ width: s.length * 7 }) : k === 'getTransform' ? () => { const m: any = { a: 1, b: 0, e: 0, f: 0 }; m.translate = m.scale = () => m; return m; } : k === 'fillText' ? (s: string) => { wrote.push(s); } : k === 'createImageData' || k === 'getImageData' ? (...q: number[]) => ({ data: new Uint8ClampedArray(4 * q.at(-1)! * q.at(-2)!) }) : String(k).startsWith('create') ? () => ({ addColorStop() {} }) : () => {}, set: (o, k, v) => { o[k] = v; return true; } });
  const el = () => { const c: any = { width: 300, height: 150, style: {}, getContext: (k: string) => k === '2d' ? (c.x ??= ctx(c)) : null }; return c; };
  const box: any = vm.createContext({ document: { createElement: el, getElementById: el, addEventListener() {} }, navigator: {}, console, performance, setTimeout, clearTimeout, requestAnimationFrame() {}, fetch: () => new Promise(() => {}), Image: class {}, addEventListener() {}, devicePixelRatio: 1 }); box.window = box;
  vm.runInContext(['core.js', 'shaders.js', 'mine.js', 'photo.js', 'album.js', 'real.js', 'g_crowd.js'].map(src).join('\n') + ';globalThis.Z={ENG,LV,REALLY,go:n=>{NOW+=n;}};', box);
  const { ENG, LV, REALLY, go } = box.Z; LV.say = say; LV.act = (n: string, v: unknown) => acts.push([n, v]); const put = (d: unknown) => { LV.data = d === undefined ? null : REALLY[id](d); }; put(data);
  const e = ENG.find((q: any) => q.id === id), o = Object.fromEntries(e.set.map((q: any) => [q.k, q.def])), S = e.make(o), p: any = { x: 180, y: 240, d: 0, tap: '', mv: 0, dx: 0, dy: 0, vx: 0, vy: 0, at: () => false };
  const run = (secs: number, tap = '') => { for (let i = 0; i < secs * 20; i++) { p.tap = i ? '' : tap; go(.05); S.step(.05, p, 0); } }, draw = () => { wrote.length = 0; S.draw(ctx(el()), 0, p); return wrote.join(' | '); };
  return { S, run, draw, put, acts };
}
const film = (id: string, title: string, votes: number) => ({ id, title, words: ['a', 'b', 'c'], votes, voted: false });
test('the open curtain stays with its film when the list moves, and closes when the film leaves it', () => {
  const s = sheet('blind', { items: [film('x', 'Aaa', 3), film('y', 'Bbb', 1)] }); s.run(.1, 'open'); assert.equal(s.S.busy(), true); s.run(4); assert.equal(s.S.busy(), false); assert.match(s.draw(), /Aaa/);
  s.put({ items: [film('y', 'Bbb', 9), film('x', 'Aaa', 3)] }); s.run(.1); assert.match(s.draw(), /Aaa/); assert.doesNotMatch(s.draw(), /Bbb/);
  s.put({ items: [film('y', 'Bbb', 9), film('z', 'Ccc', 0)] }); s.run(.1); assert.doesNotMatch(s.draw(), /Bbb|Ccc/); assert.match(s.draw(), /Pick without looking/);
});
test('a round says it is busy until it is over, so a standing picture finishes it', () => {
  const n = sheet('nextball', undefined); n.run(1); assert.equal(n.S.busy(), false); n.run(.5, 'o1'); assert.equal(n.S.busy(), true); n.run(5); assert.equal(n.S.busy(), false);
  const u = sheet('umpire', undefined); u.run(1); assert.equal(u.S.busy(), true); u.run(2); assert.equal(u.S.busy(), false); u.run(5, 'out'); assert.equal(u.S.busy(), true); assert.match(u.draw(), /\/ 1/);
  const p = (v: number) => ({ q: 'Q', options: [{ text: 'A', votes: v }, { text: 'B', votes: 0 }], mine: -1, open: true, shown: true });
  for (const id of ['liquid', 'clash']) { const l = sheet(id, p(1)); l.run(1); assert.equal(l.S.busy(), false, id); l.put(p(2)); l.run(.1); assert.equal(l.S.busy(), true, id); l.run(6); assert.equal(l.S.busy(), false, id); }
  const h = sheet('hotseat', { qs: [{ id: 'a', text: 'Why?', up: 0 }], now: null, host: true }); h.run(1); assert.equal(h.S.busy(), false); h.put({ qs: [{ id: 'a', text: 'Why?', up: 0 }], now: { id: 'a', text: 'Why?' }, host: true }); h.run(1); assert.equal(h.S.busy(), true); h.run(61); assert.equal(h.S.busy(), false);
});
test('what people wrote is not translated; the page\'s own words are', () => {
  const say = { Out: 'XX', Level: 'XX', 'Your vote': 'MY-VOTE', 'Tap a storm to enter': 'TAP' };
  const l = sheet('liquid', { q: 'Level', options: [{ text: 'Out', votes: 1 }, { text: 'B', votes: 0 }], mine: 0, open: false, shown: true }, say); l.run(1); assert.match(l.draw(), /Level.*Out/); assert.match(l.draw(), /MY-VOTE/); assert.doesNotMatch(l.draw(), /XX/);
  const r = sheet('radar', { rooms: [{ id: '1', name: 'Out', line: 'Level', big: 1 }] }, say); r.run(1); assert.doesNotMatch(r.draw(), /XX/);
  const s = sheet('storm', { tags: [{ name: 'Out', n: 1 }] }, say); s.run(1); assert.match(s.draw(), /Out/); assert.match(s.draw(), /TAP/); assert.doesNotMatch(s.draw(), /XX/);
  const g = sheet('galaxy', { by: 'N', replies: [{ p: -1, who: 'Out', text: 'Level' }, { p: 0, who: 'Out', text: 'Level' }] }, say); g.run(1); assert.doesNotMatch(g.draw(), /XX/); assert.match(g.draw(), /2 replies shown here/);
});
test('the doors: nothing while OFF, a folded comment stays folded, a hidden count stays hidden, a list keeps its own pictures', () => {
  const d = readFileSync(new URL('../src/components/engines/live27/crowd.tsx', import.meta.url), 'utf8'), m = readFileSync(new URL('../src/screens/Micro.tsx', import.meta.url), 'utf8');
  assert.match(d, /\(lens && facts\.length > 1\)\)\) return null;/); assert.match(d, /q\.quiz && q\.right === undefined/); assert.match(d, /open=\{open\} shown=\{seen\}/); assert.match(d, /got\.key === key \? got\.list : null/); assert.match(d, /members=\{all\}.*members=\{all\}/); assert.match(d, /\[403, 404\]\.includes/);
  assert.match(m, /words=\{starWords\}/); assert.match(m, /const starWords = .*folded.*hidesLater/);
});

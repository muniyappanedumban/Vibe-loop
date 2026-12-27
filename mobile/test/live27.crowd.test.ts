// Live engines, the crowd and the talk: what goes to the page is only what the app knows, short, and nothing a person may not see yet.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import vm from 'node:vm'; import { blocksOf, goodRun, HOCKEY, lostOf, overOf, puzzleOf, ringOwner, runFrom, standOf, turnOf } from '../src/lib/live27/play.ts'; import { offered, validMove, waitingForPlayers } from '../src/lib/chatGames.ts';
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
  const box: any = vm.createContext({ document: { createElement: el, getElementById: el, addEventListener() {} }, navigator: {}, console, performance, setTimeout, clearTimeout, requestAnimationFrame() {}, fetch: () => new Promise(() => {}), Image: class {}, addEventListener() {}, devicePixelRatio: 1 }); box.window = box; box.AudioContext = undefined;
  vm.runInContext(['core.js', 'shaders.js', 'mine.js', 'photo.js', 'album.js', 'real.js', 'g_crowd.js'].map(src).join('\n') + ';globalThis.Z={ENG,LV,REALLY,go:n=>{NOW+=n;}};', box);
  const { ENG, LV, REALLY, go } = box.Z; LV.say = say; LV.act = (n: string, v: unknown) => acts.push([n, v]); const put = (d: unknown) => { LV.data = d === undefined ? null : REALLY[id](d); }; put(data);
  const e = ENG.find((q: any) => q.id === id), o = Object.fromEntries(e.set.map((q: any) => [q.k, q.def])), S = e.make(o), p: any = { x: 180, y: 240, d: 0, tap: '', mv: 0, dx: 0, dy: 0, vx: 0, vy: 0, at: () => false };
  const run = (secs: number, tap = '') => { for (let i = 0; i < secs * 20; i++) { p.tap = i ? '' : tap; go(.05); S.step(.05, p, 0); } }, draw = () => { wrote.length = 0; S.draw(ctx(el()), 0, p); return wrote.join(' | '); };
  return { S, run, draw, put, acts, LV, p, Z: box, say: () => S.say() };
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

// ---- the seven light games ----
const cmds = (s: any, base: any) => { let n = 0; return (k: string, secs = .1) => { s.put({ ...base(), cmd: [++n, k] }); s.run(secs); }; };
/** The lanes of the 24 gates, as the page works them out. */
const lanes = (s: any): string[] => { return s.Z.GL ??= Array.from({ length: 24 }, (_, i) => { const q = Math.sin((i + 1) * 127.1 + 3 * 311.7 + 1.3) * 43758.5453; return ['left', 'mid', 'right'][Math.floor((q - Math.floor(q)) * 3)]!; }); };
test('ghost run: a whole run by buttons is one the server takes, the next one is raced, and less motion plays it step by step', () => {
  const s = sheet('ghost', { run: null, who: '' }), press = cmds(s, () => ({ run: null, who: '' })); s.run(.1); assert.equal(s.S.busy(), false); press('go'); assert.equal(s.S.busy(), true);
  const L = lanes(s); let i = 0; for (let k = 0; k < 400 && s.S.busy(); k++) { const m = /Gate (\d+)/.exec(s.say()); i = m ? Number(m[1]) - 1 : i; press(L[i]!, .15); }
  const rx = s.acts.find(a => a[0] === 'rx'), rt = s.acts.find(a => a[0] === 'rt'); assert.ok(rx && rt, 'the run ended'); assert.ok(String(rx[1]).length < 200 && String(rt[1]).length < 200, 'both fit through the page'); const r = runFrom(rx[1], rt[1])!; assert.ok(r); assert.equal(r.s, 100); assert.ok(r.t.every((q, k) => !k || q - r.t[k - 1]! >= 40)); assert.ok(r.t[0]! >= 20); assert.match(s.draw(), /24 of 24 gates/);
  const g = sheet('ghost', { run: r, who: 'Out' }, { Out: 'XX' }); g.LV.run = 'still'; g.run(.1); g.run(.1, 'go'); assert.equal(g.S.busy(), false, 'nothing moves by itself'); const was = g.say(); g.run(3); assert.equal(g.say(), was); const go = cmds(g, () => ({ run: r, who: 'Out' })); go('left'); assert.match(g.say(), /Gate 2/); assert.doesNotMatch(g.draw(), /XX/);
  assert.equal(goodRun({ s: 100, x: [1], t: [2] }), null); assert.equal(runFrom('1,2', '100;3,x'), null); assert.equal(goodRun(null), null);
});
test('shadow pose, voice flyer and tower end or stand still when they should', () => {
  const p = sheet('pose', {}); p.run(1); assert.equal(p.S.busy(), false); p.run(.1, 'go'); assert.equal(p.S.busy(), true); p.run(70); assert.match(p.draw(), /of 10 walls/); assert.equal(p.S.busy(), false); assert.equal(p.acts.filter(a => a[0] === 'fit').length, 1);
  const q = sheet('pose', {}); q.LV.run = 'still'; const c = cmds(q, () => ({})); c('go'); const a = q.say(); q.run(5); assert.equal(q.say(), a); c('next'); assert.match(q.say(), /Right hand/); c('check'); assert.match(q.draw(), /of 1/);
  const f = sheet('flyer', { mic: true, shut: 0 }); f.run(.2); assert.match(f.draw(), /Fly with my voice/); f.run(.1, 'go'); assert.equal(f.S.busy(), true); assert.doesNotMatch(f.draw(), /how loud/); f.run(70); assert.match(f.draw(), /of 20 rings/); assert.equal(f.S.busy(), false);
  const w = sheet('tower', { names: ['Out', 'B'] }, { Out: 'XX' }); w.run(.2); const d = cmds(w, () => ({ names: ['Out', 'B'] })); for (let k = 0; k < 6; k++) d('drop', .6); assert.doesNotMatch(w.draw(), /XX/); assert.match(w.say(), /blocks high/);
});
test('voice flyer: no microphone is said, and the microphone closes when the app says so and at the end', async () => {
  const f = sheet('flyer', { mic: true, shut: 0 }); f.run(.1, 'voice'); await new Promise(r => setTimeout(r, 5)); f.run(.1); assert.match(f.draw(), /microphone is not open/); assert.equal(f.S.busy(), false);
  let stopped = 0; const track = { stop: () => { stopped++; } }; f.Z.navigator.mediaDevices = { getUserMedia: async (q: any) => { assert.equal(q.video, false); return { getTracks: () => [track] }; } };
  f.Z.window.AudioContext = class { state = 'running'; createAnalyser() { return { fftSize: 0, getFloatTimeDomainData: (b: Float32Array) => b.fill(.3) }; } createMediaStreamSource() { return { connect() {} }; } async close() {} };
  f.run(.1, 'voice'); await new Promise(r => setTimeout(r, 5)); f.run(.3); assert.match(f.draw(), /Hears only how loud you are/); assert.equal(stopped, 0); f.put({ mic: true, shut: 1 }); f.run(.1); assert.equal(stopped, 1); assert.equal(f.S.busy(), false); assert.ok(!f.acts.some(a => /voice|sound|mic/.test(a[0])));
  const js = readFileSync(new URL('../../backend/app/assets/live/g_crowd.js', import.meta.url), 'utf8'); assert.doesNotMatch(js, /MediaRecorder|captureStream/);
});
test('secret door: I turn only my own rings, and what is behind it shows only when it is open', () => {
  const D = (o = {}) => ({ at: [90, -90, 120, 70], mine: [true, false, true, false], who: ['Me', 'Out', 'Me', 'Out'], open: false, found: '', ...o }); const s = sheet('door', D(), { Out: 'XX' }); s.run(.2); assert.doesNotMatch(s.draw(), /XX/);
  let n = 0; const at = [90, -90, 120, 70]; for (let k = 0; k < 40; k++) { s.put(D({ at: [...at], cmd: [++n, 'left'] })); s.run(.1); const a = s.acts.filter(q => q[0] === 'set').at(-1); if (a) { const t = turnOf(a[1])!; at[t.ring] = t.at; } } assert.deepEqual(at, [0, -90, 0, 70]); assert.match(s.draw(), /Wait for the others/);
  s.put(D({ at: [0, 0, 0, 0], open: true, found: 'Lake house' })); s.run(3); assert.match(s.draw(), /Lake house/); assert.match(s.draw(), /The door is open/); assert.equal(s.S.busy(), false); assert.equal(turnOf('4,0'), null); assert.equal(turnOf('1,500'), null);
  assert.equal(ringOwner(['a', 'b'], 3), 'b'); assert.equal(ringOwner(['a'], 3), 'a');
});
test('light hockey: two phones agree on every goal and on who won', () => {
  let a = HOCKEY.start(true, 0), b = HOCKEY.start(false, 1); const pass = (from: 'a' | 'b', next: any) => { const was = from === 'a' ? a : b, ev = HOCKEY.event(was, next)!; assert.ok(ev && ev.every(Number.isInteger)); if (from === 'a') { a = next; b = HOCKEY.apply(b, ev); } else { b = next; a = HOCKEY.apply(a, ev); } };
  assert.equal(a.puck[1], 0); assert.equal(b.puck[1], 1); assert.equal(overOf(b, '1,2,3'), b, 'only whoever has the puck'); pass('a', overOf(a, '100,20,-300')); assert.deepEqual(b.puck.slice(1), [0, 260, 240, -20, 300]); assert.equal(a.puck[0], b.puck[0]);
  for (let k = 0; k < 7; k++) { pass('b', lostOf(b)); assert.deepEqual([a.a, a.b], [b.b, b.a]); if (k < 6) { pass('b', overOf(b, '180,0,-200')); pass('a', overOf(a, '180,0,-200')); } } assert.equal(a.winner, 0); assert.equal(b.winner, 1); assert.equal(lostOf(b), b);
  assert.deepEqual(HOCKEY.stand(standOf(a, '100,400')), [260, 80]);
  const s = sheet('hockey', { live: false }); s.run(1); assert.equal(s.S.busy(), false); s.run(.1, 'go'); for (let k = 0; k < 40 && s.S.busy(); k++) s.run(20); assert.match(s.draw(), /You win|The phone wins/);
  const l = sheet('hockey', { live: true, name: 'Out', a: 0, b: 0, puck: [2, 0, 225, 300, 0, 300], yo: null }, { Out: 'XX' }); l.p.x = 60; l.run(3); assert.equal(l.acts.filter(q => q[0] === 'lost').length, 1); assert.doesNotMatch(l.draw(), /XX/);
});
test('laser line: every day of three years has a puzzle that is not solved yet and can be', () => {
  const s = sheet('laser', { day: 1, to: '' });
  for (let day = 1; day <= 1100; day++) { const e = sheet0(s, day); assert.ok(e.made && !e.now && e.solved, `day ${day}`); }
  const press = cmds(s, () => ({ day: 1, to: '' })); press('next'); assert.match(s.say(), /Mirror 1 of/); press('turn'); assert.ok(s.acts.length > 0); assert.equal(puzzleOf(Date.parse('2026-12-26T00:00:00+05:30')), 1); assert.equal(puzzleOf(Date.parse('2026-12-25T23:59:59+05:30')), 0);
});
const sheet0 = (s: any, day: number) => vm.runInContext(`(()=>{const z=laserMake(${day});return z?{made:true,now:laserWay(z.M,z.start,z.end).hit,solved:laserWay({...z.M,...z.SOL},z.start,z.end).hit}:{made:false};})()`, s.Z);
test('a tower takes this week\'s photos, one of each person first, never a video or one that opens once', () => {
  const now = 1e12, m = (from: string, h: number, o: any = {}) => ({ from, at: now - h * 3600_000, attachment: { url: from + h, kind: 'image' }, ...o });
  assert.deepEqual(blocksOf([m('a', 1), m('a', 2), m('b', 3), m('c', 200), m('d', 1, { kind: 'snap' }), m('e', 1, { kind: 'viewonce' }), m('f', 1, { attachment: { url: 'v', kind: 'video' } })], now).map(q => q.url), ['a1', 'b3', 'a2']); assert.deepEqual(blocksOf([], now), []);
});
test('the light games are offered only with their own switch, and all their words are in the list', () => {
  assert.deepEqual(offered({ chatGames: true }), ['line3', 'guess', 'chain']); assert.ok(offered({ lightHockey: true }).includes('lightHockey')); const g: any = { game: 'secretDoor', status: 'open', players: ['a'], state: {} }; assert.equal(validMove(g, 'x'), false); assert.equal(validMove(g, { ring: 0, at: 0 }), true); assert.equal(waitingForPlayers(g), true);
  const js = readFileSync(new URL('../../backend/app/assets/live/g_crowd.js', import.meta.url), 'utf8').split('seven light games')[1]!, read = (f: string) => readFileSync(new URL('../src/components/engines/' + f, import.meta.url), 'utf8'), all = read('live27/crowdWords.ts') + read('LivePhoto.tsx');
  for (const [, w] of js.matchAll(/(?:cwSay|TR)\('([^']+)'/g)) assert.ok(all.includes(`'${w}':`) || all.includes(` ${w}: $t`), w!);
  for (const [, w] of js.matchAll(/T\(x,'([^']+)'/g)) assert.ok(all.includes(`'${w}':`) || all.includes(` ${w}: $t`), w!);
});
test('a game that waits for a player is joined, not started a second time', async () => {
  const { mayStart, waitsAlready } = await import('../src/lib/chatGames'); const g = (x: object) => [{ game: 'lightHockey', mine: false, players: ['a'], seats: 2, minPlayers: 2, ...x }] as any[];
  assert.equal(mayStart(g({}), 'lightHockey'), false); assert.equal(mayStart(g({}), 'line3'), true); assert.equal(mayStart(g({ mine: true }), 'lightHockey'), false);
  assert.equal(mayStart(g({ players: ['a', 'b'] }), 'lightHockey'), true); assert.equal(waitsAlready(g({ game: 'guess', seats: 1, minPlayers: 1 }), 'guess'), false); assert.equal(waitsAlready(g({ game: 'chess' }), 'chess'), true);
  assert.equal(mayStart(g({ game: 'ghostRun', seats: 12, minPlayers: 1 }), 'ghostRun'), false);
});
test('a ring of the secret door goes to the server where it stops, not at every tap', async () => {
  const { readFileSync } = await import('node:fs'); const s = readFileSync(new URL('../src/components/engines/live27/play.tsx', import.meta.url), 'utf8');
  assert.match(s, /if \(a === 'set'\) put\(t\)/); assert.match(s, /setTimeout\(flush, 450\)/); assert.match(s, /useEffect\(\(\) => flush, \[flush\]\)/);
});
test('a game without a free seat offers no Join', async () => {
  const { hasSeat } = await import('../src/lib/chatGames'); const { readFileSync } = await import('node:fs');
  assert.equal(hasSeat({ players: ['a'], seats: 1 }), false); assert.equal(hasSeat({ players: ['a'], seats: 2 }), true); assert.equal(hasSeat({ players: ['a', 'b'] }), false);
  assert.match(readFileSync(new URL('../src/chat/screens/ChatGames.tsx', import.meta.url), 'utf8'), /!g\.mine && g\.status === 'open' && hasSeat\(g\) \? <CBtn/);
});
test('games of a chat: places, a door begun with others, taking a run back', async () => {
  const { mayStart, placesUsed } = await import('../src/lib/chatGames'); const o = (...k: string[]) => k.map(game => ({ game, mine: false })) as any[];
  assert.equal(placesUsed(o('ghostRun', 'laserLine', 'chain')), 1); assert.equal(mayStart(o('ghostRun', 'laserLine', 'chain'), 'line3'), true); assert.equal(mayStart(o('chain', 'chain', 'four'), 'line3'), false); assert.equal(mayStart(o('chain', 'chain', 'four'), 'ghostRun'), true);
  assert.equal(mayStart([{ game: 'ghostRun', mine: true }], 'ghostRun'), false); assert.equal(mayStart(o('ghostRun', 'ghostRun', 'ghostRun'), 'ghostRun'), false);
  const door: any = { game: 'secretDoor', status: 'open', players: ['a'], state: { together: true } }; assert.equal(waitingForPlayers(door), false); assert.equal(waitingForPlayers({ ...door, state: {} }), true);
  const run: any = { game: 'ghostRun', status: 'done', players: ['a'], state: {} }; assert.equal(validMove(run, { drop: true }), true); assert.equal(validMove(run, { s: 1 }), false); assert.equal(validMove({ ...run, game: 'laserLine' }, { drop: true }), false);
  const room = readFileSync(new URL('../src/components/engines/live27/play.tsx', import.meta.url), 'utf8'); assert.match(room, /s\.maker === me/); assert.doesNotMatch(room, /g\.players\[0\] === me && !open/);
});

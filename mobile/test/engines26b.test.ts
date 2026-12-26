// The engines of batch 2 (owner yes 26 Dec 2026; every one OFF): the checks and rules that run on the phone, without a phone.
import test from 'node:test'; import assert from 'node:assert/strict'; import { createHash } from 'node:crypto'; import { readFileSync } from 'node:fs';
import { gameToken, parseEngine, seeded } from '../src/engines/core.ts';
import { chainOf, leftParts, numberOf, sha, verify, type Result } from '../src/engines/drawRules.ts';
import { cleanAsks, GROUND, H, HERO, jump, lacks, LIVES, MOST, newWorld, quizPoints, rivalAt, runTo, step, tapAt, W, type Kind } from '../src/engines/play.ts';
import { roomSay, type Room } from '../src/engines/roomRules.ts';
import { change, colourOf, corner, filled, inkOn, pathsOf, tileAt } from '../src/engines/wallRules.ts';
import { shortWords } from '../src/chat/shortWords.ts';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');

// ---------------------------------------------------------------- the free draw
const node = (s: string) => createHash('sha256').update(s).digest('hex');
/** A draw made the way the server makes it, with node's own sha256 (backend/app/fair_draw.py). */
function made(n: number, left: number[] = [], turns = 0): { r: Result; words: string[] } {
  const secret = 'ab'.repeat(32), code = node(secret), words = Array.from({ length: n }, (_, i) => node(`word ${i}`).slice(0, 32)); let chain = code; for (const w of words) chain = node(`${chain}:${w}`);
  const out: number[] = [], tries: Result['tries'] = []; let turn = 0, number: number | null = null;
  for (; out.length < n; turn++) { const no = Number(BigInt('0x' + node(`${secret}:${chain}:${turn}`)) % BigInt(n)) + 1; if (out.includes(no)) continue; if (left.includes(no) || turns-- > 0) { out.push(no); tries.push({ number: no, turn, why: left.includes(no) ? 'left' : 'no answer' }); continue; } number = no; break; }
  return { r: { code, secret, chain, n, number, turn, tries }, words };
}
test('the phone works out the same number as the server, with its own sums', () => {
  assert.equal(sha('LoopVib'), node('LoopVib')); assert.equal(sha(''), node(''));
  for (const n of [1, 2, 7, 500]) { const { r, words } = made(n); assert.equal(chainOf(r.code, words), r.chain); assert.equal(numberOf(r.secret, r.chain, r.turn, n), r.number); assert.equal(verify(r, words), 'ok'); assert.equal(verify(r, words, { number: 1, word: words[0], code: r.code }), 'ok'); }
});
test('every way to cheat is seen', () => {
  const { r, words } = made(20);
  assert.equal(verify({ ...r, number: r.number! % 20 + 1 }, words), 'number'); assert.equal(verify({ ...r, secret: 'cd'.repeat(32) }, words), 'secret'); assert.equal(verify(r, words.slice(1)), 'words'); assert.equal(verify(r, [...words].reverse()), 'words');
  assert.equal(verify(r, words, { number: 3, word: words[4], code: r.code }), 'mine', 'my word was changed'); assert.equal(verify(r, words, { number: 3, word: words[2], code: node('another code') }), 'secret', 'the code of the start was changed');
  assert.equal(verify({ ...r, turn: r.turn + 1 }, words), 'number', 'a turn was skipped to get a better number');
});
test('numbers that were passed over are checked too, and a draw nobody can win any more ends', () => {
  const first = made(6).r.number!; const a = made(6, [first]); assert.notEqual(a.r.number, first); assert.equal(verify(a.r, a.words), 'ok'); assert.equal(verify({ ...a.r, tries: [] }, a.words), 'number', 'why the first number did not win must be said');
  const quiet = made(6, [], 1); assert.equal(verify(quiet.r, quiet.words), 'ok'); const none = made(3, [1, 2, 3]); assert.equal(none.r.number, null); assert.equal(verify(none.r, none.words), 'ok'); assert.equal(verify({ ...none.r, tries: none.r.tries.slice(1) }, none.words), 'number');
});
test('the time left is said in two parts at most', () => {
  const say = (ms: number) => leftParts(ms).map(([n, u]) => n + u).join(' '); const m = 60_000, h = 60 * m, d = 24 * h;
  assert.equal(say(2 * d + 3 * h + 5 * m), '2d 3h'); assert.equal(say(d), '1d'); assert.equal(say(3 * h + 20 * m), '3h 20m'); assert.equal(say(2 * m + 5000), '2m 5s'); assert.equal(say(12 * m + 5000), '12m'); assert.equal(say(4000), '4s'); assert.equal(say(-5), '0s');
});

// ---------------------------------------------------------------- the game maker
const play = (kind: Kind, how: (w: ReturnType<typeof newWorld>) => void, seed = 3, speed = 2, secs = 30) => { const w = newWorld({ kind, speed, secs }), rnd = seeded(seed), cues: string[] = []; for (let i = 0; i < secs * 60 + 60 && !w.over; i++) { how(w); cues.push(...step(w, 1000 / 60, rnd)); assert.ok(w.things.length <= MOST); assert.equal(new Set(w.things.map(t => t.slot)).size, w.things.length, 'two things never share a place on the screen'); } return { w, cues }; };
test('a catch game: who runs to the good things gets points, who stands still gets few, and it ends in time', () => {
  const good = play('catch', w => { const t = w.things.filter(o => !o.bad && o.y < GROUND).sort((a, b) => b.y - a.y)[0]; const danger = w.things.some(o => o.bad && Math.abs(o.x - (t?.x ?? w.x)) < 14 && o.y > 60 && o.y < 125); if (t && !danger) runTo(w, t.x, 1 / 60); });
  const still = play('catch', () => {}); assert.ok(good.w.points > still.w.points + 5, `${good.w.points} against ${still.w.points}`); assert.ok(good.w.over && good.w.t <= 30.1); assert.equal(good.cues.at(-1), 'over');
});
test('the hero stays on the field and is never faster than its legs', () => {
  const w = newWorld({ kind: 'catch', speed: 1, secs: 20 }); runTo(w, 999, 1 / 60); assert.ok(w.x < W / 2 + 4); for (let i = 0; i < 120; i++) runTo(w, 999, 1 / 60); assert.equal(w.x, W - HERO / 2); for (let i = 0; i < 120; i++) runTo(w, -50, 1 / 60); assert.equal(w.x, HERO / 2);
});
test('a jump game can be won by jumping at the right moment at every speed, and is lost by doing nothing', () => {
  for (const speed of [1, 2, 3]) for (let seed = 1; seed <= 25; seed++) { const alive = play('jump', w => { if (w.things.some(o => o.bad && o.x > w.x - 9.5 && (o.x - w.x - 9.5) / -o.vx < 0.2)) jump(w); }, seed, speed, 45); assert.equal(alive.w.lives, LIVES, `speed ${speed}, game ${seed}: whoever jumps in time is never caught`); assert.ok(alive.w.points > 12, String(alive.w.points)); }
  const lazy = play('jump', () => {}, 5); assert.equal(lazy.w.lives, 0); assert.equal(lazy.cues.filter(c => c === 'bad').length, LIVES - 1);
  const w = newWorld({ kind: 'jump', speed: 1, secs: 30 }); assert.ok(jump(w)); step(w, 16, () => 0.5); assert.equal(jump(w), false, 'no second jump in the air'); let top = w.y; for (let i = 0; i < 90; i++) { step(w, 16, () => 0.99); top = Math.min(top, w.y); } assert.ok(top > 60 && top < 85, String(top)); assert.equal(w.y, GROUND - HERO / 2, 'back on the ground');
});
test('tap fast: the nearest thing under the finger counts once, a bad one costs a life, and a miss costs nothing', () => {
  const w = newWorld({ kind: 'tap', speed: 2, secs: 30 }), rnd = seeded(9); while (!w.things.some(t => t.bad) || !w.things.some(t => !t.bad)) step(w, 16, rnd);
  const a = w.things.find(t => !t.bad)!, b = w.things.find(t => t.bad)!; assert.equal(tapAt(w, a.x + 3, a.y - 3), 'good'); assert.equal(w.points, 1); assert.equal(tapAt(w, a.x + 3, a.y - 3), null); assert.equal(tapAt(w, b.x, b.y), 'bad'); assert.equal(w.lives, LIVES - 1); assert.equal(tapAt(w, 1, 1), null);
  const all = play('tap', x => { const t = x.things.find(o => !o.bad); if (t) tapAt(x, t.x, t.y); }, 9); assert.ok(all.w.points > 25 && all.w.lives === LIVES); for (const t of all.w.things) assert.ok(t.x > 0 && t.x < W && t.y > 0 && t.y < H);
});
test('a long gap (a call, another app) is one short step, and a finished game stands still', () => {
  const w = newWorld({ kind: 'catch', speed: 3, secs: 15 }); step(w, 600_000); assert.ok(w.t <= 0.05); w.over = true; assert.deepEqual(step(w, 16), []); assert.equal(tapAt(w, 5, 5), null);
});
test('a quiz: fast and right is worth more, and the other runner needs eleven seconds for each question', () => {
  assert.equal(quizPoints(true, 0), 10); assert.equal(quizPoints(true, 5000), 7); assert.equal(quizPoints(true, 60_000), 4); assert.equal(quizPoints(false, 0), 0); assert.equal(rivalAt(0, 3), 0); assert.equal(rivalAt(33_000, 3), 1); assert.equal(rivalAt(99_000, 3), 1);
  const ask = (q: string, options: string[], right = 0) => ({ q, options, right }); const ok = [ask('One?', ['1', '2']), ask('Two?', ['2', '3']), ask('Three?', ['3', '4'])];
  assert.equal(lacks({ title: 'Sums', kind: 'quiz', asks: ok }), ''); assert.equal(lacks({ title: '', kind: 'quiz', asks: ok }), 'title'); assert.equal(lacks({ title: 'Sums', kind: 'quiz', asks: ok.slice(1) }), 'asks'); assert.equal(lacks({ title: 'Sums', kind: 'quiz', asks: [...ok, ask('Four?', ['4', ' 4 '])] }), 'answers'); assert.equal(lacks({ title: 'Sums', kind: 'quiz', asks: [...ok, ask('Four?', ['4', '5', ''], 2)] }), 'answers'); assert.equal(lacks({ title: 'Run', kind: 'jump', asks: [] }), '');
  assert.deepEqual(cleanAsks([ask(' Four? ', ['', ' 4 ', '5'], 1), ask('', ['a', 'b'])]), [{ q: 'Four?', options: ['4', '5'], right: 0 }]);
});
test('a game in a chat is a number and nothing else, and its code is never shown as words', () => {
  const t = gameToken('mg_0123456789ab'); assert.deepEqual(parseEngine(t), { t: 'game', id: 'mg_0123456789ab' }); assert.equal(shortWords(t), 'Special card');
  for (const bad of ['[[game:mg_0123456789AB]]', '[[game:mg_01]]', '[[game:../../me]]', ' ' + t, t + 'x']) assert.equal(parseEngine(bad), null, bad);
});
test('the server knows the same figures, places and kinds as the phone', () => {
  const py = src('../backend/app/made_games.py'), tsx = src('src/engines/figures.tsx'); const list = (s: string, re: RegExp) => [...s.match(re)![1].matchAll(/['"](\w+)['"]/g)].map(m => m[1]);
  const figures = list(tsx, /export const FIGURES = \[([^\]]+)\]/); assert.deepEqual(figures, list(py, /^FIGURES = \(([^)]+)\)/m)); assert.equal(figures.length, 20); assert.deepEqual(list(tsx, /export const LOOKS = \[([^\]]+)\]/), list(py, /^LOOKS = \(([^)]+)\)/m));
  for (const f of figures) assert.match(tsx, new RegExp(`^  ${f}: <>`, 'm'), `a drawing for ${f}`);
});

// ---------------------------------------------------------------- the town wall
test('a wall of any size is drawn as one shape for each colour, and every tile is in exactly one', () => {
  const n = 5, tiles = 'aab..' + '.bb.c' + '.....' + 'ccccc' + 'a...a'; const p = pathsOf(tiles, n); assert.deepEqual(p.map(x => x[0]), ['a', 'b', 'c']);
  const back = Array(n * n).fill('.'); for (const [c, d] of p) for (const m of d.matchAll(/M(\d+) (\d+)h(\d+)v1h-(\d+)z/g)) { assert.equal(m[3], m[4]); for (let i = 0; i < +m[3]; i++) { assert.equal(back[+m[2] * n + +m[1] + i], '.'); back[+m[2] * n + +m[1] + i] = c; } } assert.equal(back.join(''), tiles); assert.equal(filled(tiles), 13);
  assert.equal(pathsOf('b'.repeat(120 * 120), 120)[0][1].match(/M/g)!.length, 120, 'one run for each row');
});
test('tiles of others are put in, and what is not on the wall is left out', () => {
  const t = '.'.repeat(9); assert.equal(change(t, 3, [[1, 1, 'a'], [2, 0, 'b'], [9, 9, 'c'], [-1, 0, 'c'], [0, 0, 'xx']]), '..b.a....'); assert.equal(change(t, 3, []), t); assert.equal(colourOf(['#111111', '#222222'], 'b'), '#222222'); assert.equal(colourOf(['#111111'], 'z'), null); assert.equal(colourOf([], '.'), null);
});
test('the magnifier never leaves the wall, and a finger at the edge still means a tile', () => {
  assert.equal(corner(0, 48, 4), 0); assert.equal(corner(24, 48, 4), 20); assert.equal(corner(47, 48, 4), 39); assert.equal(corner(3, 6, 4), 0); assert.equal(tileAt(-3, 300, 48), 0); assert.equal(tileAt(300, 300, 48), 47); assert.equal(tileAt(150, 300, 48), 24); assert.equal(inkOn('#FFC53D'), '#0E1838'); assert.equal(inkOn('#1B1B1F'), '#FFFFFF');
});

// ---------------------------------------------------------------- the waiting room
test('a person is told the right thing at each moment of a sale', () => {
  const r: Room = { open: true, from: 1000, until: 9000, started: false, opens: 500, price: 5000, left: 5, waiting: 3, atOnce: 1, minutes: 5, code: 'c', secret: null, state: 'none', turnUntil: null, ahead: null, again: 5 }; const say = (x: Partial<Room>, now: number) => roomSay({ ...r, ...x }, now);
  assert.equal(say({}, 100), 'soon'); assert.equal(say({}, 600), 'join'); assert.equal(say({}, 1200), 'join'); assert.equal(say({ state: 'wait' }, 600), 'early'); assert.equal(say({ state: 'wait' }, 1200), 'mix', 'the sale began, the order comes in a moment'); assert.equal(say({ state: 'wait', ahead: 2 }, 1200), 'line');
  assert.equal(say({ state: 'turn', turnUntil: 3000 }, 1200), 'turn'); assert.equal(say({ state: 'turn', turnUntil: 3000 }, 3001), 'missed'); assert.equal(say({ state: 'turn', turnUntil: 3000, left: 0 }, 1200), 'turn', 'the place is still theirs'); assert.equal(say({ state: 'wait', ahead: 2, left: 0 }, 1200), 'over'); assert.equal(say({ state: 'done', left: 0 }, 1200), 'done'); assert.equal(say({ state: 'missed' }, 9500), 'over');
});

// ---------------------------------------------------------------- how it sits in the app
test('the new parts are joined where people meet them, each behind its own switch', () => {
  const social = src('src/screens/Social.tsx'); for (const c of ['DrawCard', 'MadeGameCard']) assert.equal(social.match(new RegExp(`<${c} post=\\{p\\}`, 'g'))?.length, 2, `${c} in the feed and over a video`); assert.match(social, /features\?\.fairDraw === true \?/);
  assert.match(src('src/screens/shop/Product.tsx'), /<RoomCard pid=\{d\.id\} onTurn=\{load\} navigation=\{navigation\} \/>/); assert.match(src('src/engines/Room.tsx'), /return on && flash \? <Line/); assert.match(src('src/lib/sectionSwitches.ts'), /ShopFlash: \['shop', 'shopFlash'\]/); assert.match(src('src/shop/StoreHome.tsx'), /<StockAhead id=\{id\}/); assert.match(src('src/engines/Ahead.tsx'), /useSwitch\('stockForecast'\)/);
  const paths = src('src/components/PostPaths.tsx'); assert.match(paths, /if \(counts && online\(\) && post\?\.id\) call\('POST'/); assert.match(paths, /if \(!on \|\| rows\.length < 2\) return null;/);
});
test('the exact place is asked only for a tap, and only where the server says so', () => {
  const s = src('src/engines/Street.tsx'); assert.match(s, /\{d\.point \? <Btn/); assert.equal(s.match(/askPlace\(Location\)/g)?.length, 1); assert.doesNotMatch(s, /watchPosition|useEffect/);
});
test('everything other people make can be reported, in words the server knows', () => {
  const speak = src('../backend/app/routes_speakup.py'), kinds = speak.match(/^CATEGORIES = \(([^)]+)\)/m)![1]; let n = 0;
  for (const f of ['Games', 'Street', 'Wall']) for (const m of src(`src/engines/${f}.tsx`).matchAll(/speakUp\(call, me, \{ category: '(\w+)', targetType: '(\w+)'/g)) { n++; assert.ok(kinds.includes(`"${m[1]}"`), m[1]); const py = { Games: 'made_games', Street: 'street_issues', Wall: 'town_mural' }[f]; assert.match(src(`../backend/app/${py}.py`), new RegExp(`register_target\\("${m[2]}"`)); }
  assert.equal(n, 3);
});

// The pure rules of the chat engines (26 Dec 2026, all OFF): four in a row, voice wave, vanishing, flame, sky, drawing pens.
import test from 'node:test';
import assert from 'node:assert/strict';
import { COLS, ROWS, falls, fourOf, full, landing, newDisc, phonePlays, type Cells } from '../src/lib/fourRow';
import { STEPS, nextSpeed, packWave, readWave, saidAt, speeds, wavePath } from '../src/lib/voiceWave';
import { WAYS, between, crumb, grid, ringPart } from '../src/lib/crumbs';
import { flameSize, flameState, hoursLeft, tongue } from '../src/lib/flame';
import { LANDS, glassOf, landOf, landShapes, skyAt } from '../src/lib/sky';
import { offered, validMove, type ChatGame } from '../src/lib/chatGames';
import { NIGHT, cleanGlow, inkOn, isNight, makeMark, newBoard, openMark, rainbow, sealMark, stays } from '../src/chat/boardCore';

const empty = (): Cells => Array(COLS * ROWS).fill(null);
const drop = (b: Cells, x: number, who: number) => { const y = landing(b, x); assert.ok(y >= 0); b[y * COLS + x] = who; return b; };
const play = (moves: [number, number][]) => moves.reduce((b, [x, w]) => drop(b, x, w), empty());

test('four in a row: discs fall, and all four directions win', () => {
  const b = empty(); assert.equal(landing(b, 3), 5); drop(b, 3, 0); assert.equal(landing(b, 3), 4); for (let i = 0; i < 5; i++) drop(b, 3, i % 2); assert.equal(landing(b, 3), -1);
  assert.equal(fourOf(play([[0, 0], [1, 0], [2, 0]])), null);
  assert.deepEqual(fourOf(play([[0, 0], [1, 0], [2, 0], [3, 0]])), { who: 0, cells: [35, 36, 37, 38] });
  assert.equal(fourOf(play([[6, 1], [6, 1], [6, 1], [6, 1]]))?.who, 1);
  for (const f of [(x: number) => x, (x: number) => 3 - x]) { const m: [number, number][] = []; for (let x = 0; x < 4; x++) { for (let k = 0; k < x; k++) m.push([f(x), k % 2 ? 0 : 1]); m.push([f(x), 0]); } assert.equal(fourOf(play(m))?.who, 0); }
  const edge = empty(); [4, 5, 6, 7].forEach(i => { edge[i] = 0; }); assert.equal(fourOf(edge), null);      // the end of one row and the start of the next
  assert.equal(full(empty()), false); assert.equal(full(empty().map(() => 1)), true);
  assert.equal(newDisc(play([[2, 0]]), play([[2, 0], [2, 1]])), 30); assert.equal(newDisc(empty(), play([[1, 0], [2, 1]])), -1);
  assert.equal(falls(0), 0); assert.ok(Math.abs(falls(1) - 1) < 1e-9 && Math.abs(falls(0.7) - 1) < 1e-9);
});

test('the phone wins when it can, blocks when it must, and never plays a full column', () => {
  for (const skill of ['Easy', 'Good', 'Strong'] as const) {
    assert.equal(phonePlays(play([[0, 1], [0, 1], [0, 1], [5, 0], [6, 0]]), 1, skill, () => 0.9), 0, skill);      // wins
    if (skill !== 'Easy') assert.equal(phonePlays(play([[6, 0], [6, 0], [6, 0], [0, 1], [1, 1]]), 1, skill, () => 0.9), 6, skill);
  }
  const b = empty(); for (let i = 0; i < 6; i++) drop(b, 3, i % 2); for (let k = 0; k < 20; k++) assert.notEqual(phonePlays(b, 1, 'Easy', () => k / 20), 3);
  assert.equal(phonePlays(empty().map((_, i) => i % 2), 1, 'Good'), -1);
  const t = Date.now(); phonePlays(play([[3, 0]]), 1, 'Strong'); assert.ok(Date.now() - t < 1500);
});

test('the chat list offers the new game only when its switch is on', () => {
  assert.ok(!offered({}).includes('four')); assert.ok(offered({ fourInRow: true }).includes('four')); assert.ok(offered({}).includes('line3'));
  const g = { game: 'four', status: 'open', players: ['a', 'b'], turn: 'a', version: 1, state: { board: empty() } } as unknown as ChatGame;
  assert.ok(validMove(g, 0) && validMove(g, 6)); assert.ok(!validMove(g, 7) && !validMove(g, -1) && !validMove(g, 1.5) && !validMove(g, 'a'));
});

test('a voice note packs into 34 letters and opens again', () => {
  const w = packWave(Array.from({ length: 300 }, (_, i) => -40 + 38 * Math.abs(Math.sin(i / 20))))!; assert.match(w, /^[0-9a-z]{34}$/); assert.ok(w.includes('z'));
  const a = readWave(w)!; assert.equal(a.length, STEPS); assert.ok(a.every(v => v >= 0.08 && v <= 1));
  assert.equal(packWave([]), null); assert.equal(packWave([-160, -160]), null); assert.equal(packWave([-10])?.length, 34); assert.ok(packWave([NaN, -5, -Infinity]));
  for (const x of [null, '', 'abc', 'A'.repeat(34), w + '0', 5]) assert.equal(readWave(x), null);
  assert.deepEqual(speeds(200), [1, 1.5, 2, 0.5]); assert.deepEqual(speeds(100), [1, 0.5]); assert.equal(nextSpeed(0.5, 200), 1); assert.equal(nextSpeed(2, 200), 0.5); assert.equal(nextSpeed(3, 200), 1);
  const words = ['so', 'we', 'meet', 'tomorrow']; assert.equal(saidAt(words, 0), 0); assert.equal(saidAt(words, 1), 4); let n = 0; for (let u = 0; u <= 1; u += 0.05) { const k = saidAt(words, u); assert.ok(k >= n); n = k; }
  assert.ok(!/NaN/.test(wavePath(a, 150, 30)));
});

test('a bubble breaks into at most sixty squares that all finish in time', () => {
  for (const [w, h] of [[60, 34], [280, 40], [280, 700], [8, 8], [1, 1]]) { const g = grid(w, h); assert.ok(g.cols >= 1 && g.rows >= 1 && g.cols * g.rows <= 60, `${w}x${h}`); }
  for (const way of WAYS) for (const kx of [0, 0.5, 1]) for (const ky of [0, 1]) { const c = crumb(way, kx, ky, kx * 7 + ky); assert.ok(c.from >= 0 && c.from < c.to && c.to <= 1); assert.ok(c.at.every((v, i) => !i || v > c.at[i - 1])); assert.equal(c.alpha.at(-1), 0); assert.ok([...c.x, ...c.y, ...c.size].every(Number.isFinite)); }
  assert.equal(ringPart(2, 4), 0.5); assert.equal(ringPart(-1, 4), 0); assert.equal(ringPart(9, 4), 1); assert.equal(ringPart(1, 0), 0);
  assert.equal(between('#000000', '#ffffff', 0.5), '#808080'); assert.equal(between('red', '#ffffff', 0.5), 'red');
});

test('a flame knows how it is, and never hurries anyone without a time', () => {
  const now = 1e12, h = 3600_000; const f = (d: object) => flameState({ current: 5, todayDone: false, ...d }, now);
  assert.equal(f({ current: 0 }), 'out'); assert.equal(f({ todayDone: true, endsAt: now + h }), 'fed'); assert.equal(f({ frozen: true }), 'ice'); assert.equal(f({ endsAt: now + 3 * h }), 'warm'); assert.equal(f({ endsAt: now + 9 * h }), 'lit'); assert.equal(f({}), 'lit');
  assert.equal(hoursLeft(undefined, now), null); assert.equal(hoursLeft(now + 90 * 60_000, now), 2); assert.equal(hoursLeft(now - h, now), 0);
  assert.ok(flameSize(1) < flameSize(30) && flameSize(30) < flameSize(300) && flameSize(99999) <= 1.121); for (const t of [0, 1.7, 400]) assert.match(tongue(1, 2, t), /^M(-?[\d.]+ -?[\d.]+L?)+Z$/);
});

test('there is a sky for every hour', () => {
  for (let h = 0; h <= 24; h += 0.25) { const s = skyAt(h); assert.ok(s.colors.every(c => /^#[0-9a-f]{6}$/.test(c)), `${h}`); assert.ok(s.day >= 0 && s.day <= 1); for (const l of LANDS) for (const x of landShapes(l, s)) assert.ok(x.d.startsWith('M') && !/NaN|undefined/.test(x.d + x.f), `${l} ${h}`); }
  assert.ok(skyAt(12).sun && skyAt(12).day === 1 && !skyAt(12).moon); assert.ok(skyAt(0).moon && skyAt(0).day === 0 && !skyAt(0).sun); assert.deepEqual(skyAt(25), skyAt(1)); assert.deepEqual(skyAt(-1), skyAt(23));
  assert.equal(landOf('sky:Sea'), 'Sea'); assert.equal(landOf('sky:Moon'), null); assert.equal(landOf('plain'), null); assert.equal(landOf(null), null);
  assert.equal(glassOf('#102030', 60), '#10203099'); assert.equal(glassOf('#102030', 100), '#102030ff'); assert.equal(glassOf('rgba(1,2,3,1)', 60), 'rgba(1,2,3,1)');
});

test('a pen travels inside the sealed mark, and junk is left out', () => {
  const { id, key } = newBoard(); const p: [number, number][] = [[0.1, 0.1], [0.4, 0.5], [0.7, 0.2]];
  const m = makeMark('me', '#E4572E', 0.012, p, undefined, { k: 'neon', m: 6, f: 9, t: 1e12 })!; const back = openMark(id, key, { ref: m.ref, by: 'me', box: sealMark(id, key, m) })!;
  assert.deepEqual([back.k, back.m, back.f, back.t], ['neon', 6, 9, 1e12]); assert.equal(back.p.length, 3);
  assert.deepEqual(cleanGlow({ k: 'laser' as any, m: 99, f: 9 }), {}); assert.deepEqual(cleanGlow(null), {});
  assert.ok(stays(back, 1e12) > 9000 && stays(back, 1e12 + 11_000) < 0); assert.equal(stays({ ...back, f: undefined, t: undefined }, 0), Infinity);
  assert.ok(isNight([back]) && isNight([], 'neon') && !isNight([])); assert.equal(inkOn('#0E1838', true), '#FFFFFF'); assert.equal(inkOn('#FFFFFF', true), NIGHT); assert.equal(inkOn('#0E1838', false), '#0E1838');
  const r = rainbow(p, 0); assert.ok(r.length >= 1 && r.length <= 24 && r.every(x => x.p.length >= 2));
});

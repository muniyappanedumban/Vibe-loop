// R77 Carrom physics + rules.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { carromFrom, replay, OWN, carromNew, shoot, playOut, placeStriker, step, settle, moving, BASE, type Carrom } from '../src/lib/games16/carrom.ts';
test('19 coins + striker, none overlapping', () => {
  const s = carromNew(); assert.equal(s.discs.filter(d => d.kind === 'white').length, 9); assert.equal(s.discs.filter(d => d.kind === 'black').length, 9); assert.equal(s.discs.filter(d => d.kind === 'queen').length, 1);
  for (const a of s.discs) for (const b of s.discs) if (a !== b) assert.ok(Math.hypot(a.x - b.x, a.y - b.y) >= a.r + b.r - 1e-9, `${a.id}/${b.id}`);
});
test('a straight break moves coins and everything stops; energy never grows', () => {
  let s = shoot(carromNew(), -Math.PI / 2, 1); assert.ok(moving(s)); const after = playOut(s); assert.ok(!moving(after));
  assert.ok(after.discs.filter(d => d.kind !== 'striker').some(d => d.x !== 0.5 || d.y !== 0.5));
  let e0 = 0; s = shoot(carromNew(), -Math.PI / 2, 1); for (const d of s.discs) e0 += d.m * (d.vx ** 2 + d.vy ** 2);
  for (let i = 0; i < 300; i++) { s = step(s, 1 / 120).s; let e = 0; for (const d of s.discs) e += d.m * (d.vx ** 2 + d.vy ** 2); assert.ok(e <= e0 + 1e-9); e0 = e; }
});
test('no shooting backwards; striker stays on its line', () => {
  const s = carromNew(); assert.equal(shoot(s, Math.PI / 2, 1), s); const p = placeStriker(s, 0.95); assert.equal(p.discs.find(d => d.kind === 'striker')!.x, 0.8); assert.equal(p.discs.find(d => d.kind === 'striker')!.y, BASE[0]);
});
test('rules: own coin in = again; striker in = foul and a coin back; queen must be covered', () => {
  const s0 = carromNew(); const w = s0.discs.find(d => d.kind === 'white')!; const s1: Carrom = { ...s0, discs: s0.discs.map(d => (d.id === w.id ? { ...d, in: true } : d)) };
  const a = settle(s1, [{ ...w, in: true }]); assert.equal(a.score[0], 1); assert.equal(a.turn, 0);
  const st = s0.discs.find(d => d.kind === 'striker')!; const b = settle({ ...a }, [{ ...st, in: true }]); assert.equal(b.score[0], 0); assert.equal(b.turn, 1); assert.match(b.msg, /Foul/);
  const q = s0.discs.find(d => d.kind === 'queen')!; const c = settle({ ...s0, discs: s0.discs.map(d => (d.id === q.id ? { ...d, in: true } : d)) }, [{ ...q, in: true }]); assert.equal(c.queenPending, 0); assert.equal(c.turn, 0);
  const d = settle(c, []); assert.equal(d.queenPending, null); assert.equal(d.discs.find(x => x.kind === 'queen')!.in, false);
});
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('Carrom screen: switch exactly true, Reduce Motion plays out at once, registered', () => {
  const s = __RFS(new URL('../src/screens/games16/Carrom.tsx', import.meta.url), 'utf8'); assert.match(s, /game_carrom === true/); assert.match(s, /if \(rm\) done\(playOut\(shot\)\)/);
  assert.match((__RFS(new URL('../src/screens/GamesHub.tsx', import.meta.url), 'utf8') + __RFS(new URL('../src/lib/gameRoutes.ts', import.meta.url), 'utf8')), /carrom: 'GameCarrom'/); assert.match(__RFS(new URL('../src/lib/webTarget.ts', import.meta.url), 'utf8'), /'GameCarrom'/);
});
test('after a shot the striker is never placed on a coin', () => {
  const s0 = carromNew(); const blocked = { ...s0, discs: s0.discs.map(d => (d.kind === 'black' && d.id === 'o1' ? { ...d, x: 0.5, y: BASE[1] } : d)) };
  const after = settle(blocked, []); const st = after.discs.find(d => d.kind === 'striker')!; assert.equal(after.turn, 1);
  for (const d of after.discs) if (d.kind !== 'striker' && !d.in) assert.ok(Math.hypot(d.x - st.x, d.y - st.y) >= d.r + st.r - 1e-9);
});

test('the app shows the same shot as the server plays: same coins in, same places, same turn (backend/tests/carrom_shots.json)', () => {
  const shots = JSON.parse(readFileSync(new URL('../../backend/tests/carrom_shots.json', import.meta.url), 'utf8')); assert.ok(shots.length >= 10 && shots.some((x: any) => x.fell.length));
  const kind = Object.fromEntries(carromNew().discs.map(d => [d.id, d.kind]));
  for (const o of shots) {
    const ids = ['a', 'b'], by = ids[o.seat]; const v: any = { players: ids, turn: by, queen: o.queen == null ? null : ids[o.queen], pending: o.pending == null ? null : ids[o.pending], fouls: 0, discs: o.before.map(([id, x, y, gone]: any) => ({ id, kind: kind[id], x, y, in: !!gone })) };
    let st = replay(carromFrom(v), o.seat, { by, ...o.move, fell: [], note: [] }); const fell: any[] = []; while (moving(st)) { const r = step(st, 1 / 120); st = r.s; fell.push(...r.fell); }
    const end = settle(st, fell); assert.deepEqual(fell.map(d => d.id), o.fell); assert.equal(end.winner == null ? end.turn : null, o.turn);
    for (const [id, x, y, gone] of o.after) { const d = end.discs.find(z => z.id === id)!; assert.equal(d.in, !!gone, id); if (!gone) assert.ok(Math.hypot(d.x - x, d.y - y) < 1e-3, `${id} ${d.x},${d.y} / ${x},${y}`); }
  }
});
test("the other side's last coin is a foul and comes back; a coin that comes back never lies on another", () => {
  const s0 = carromNew(); const gone = { ...s0, discs: s0.discs.map(d => (d.kind === OWN[1] ? { ...d, in: true } : d)) }; const e = settle(gone, [gone.discs.find(d => d.id === 'r1')!]);
  assert.equal(e.score[1], 8); assert.equal(e.turn, 1); const on = e.discs.filter(d => !d.in && d.kind !== 'striker'); for (const a of on) for (const b of on) if (a !== b) assert.ok(Math.hypot(a.x - b.x, a.y - b.y) >= a.r + b.r - 1e-6);
});
import { moveStriker } from '../src/lib/games16/carrom.ts';
test('Move takes the striker past a coin lying on the line, and stops at the ends', () => {
  const s0 = carromNew(); const s = { ...s0, discs: s0.discs.map(d => (d.id === 'o1' ? { ...d, x: 0.6, y: BASE[0] } : d)) }; const x = (c: Carrom) => c.discs.find(d => d.kind === 'striker')!.x;
  let a: Carrom = s; for (let i = 0; i < 20; i++) a = moveStriker(a, 1); assert.equal(x(a), 0.8); for (let i = 0; i < 20; i++) a = moveStriker(a, -1); assert.equal(x(a), 0.2);
  const far = { ...s, discs: s.discs.map(d => (d.id === 'o1' ? { ...d, x: 0.79 } : d)) }; let b: Carrom = far; for (let i = 0; i < 9; i++) b = moveStriker(b, 1); assert.ok(x(b) > 0.65 && x(b) < 0.73);
});

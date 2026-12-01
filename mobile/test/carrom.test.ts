// R77 Carrom physics + rules.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { carromNew, shoot, playOut, placeStriker, step, settle, moving, BASE, type Carrom } from '../src/lib/games16/carrom.ts';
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
  const s = __RFS(new URL('../src/screens/games16/Carrom.tsx', import.meta.url), 'utf8'); assert.match(s, /game_carrom === true/); assert.match(s, /if \(rm\) \{ const end = playOut\(shot\)/);
  assert.match(__RFS(new URL('../src/screens/GamesHub.tsx', import.meta.url), 'utf8'), /carrom: 'GameCarrom'/); assert.match(__RFS(new URL('../src/lib/webTarget.ts', import.meta.url), 'utf8'), /'GameCarrom'/);
});
test('after a shot the striker is never placed on a coin', () => {
  const s0 = carromNew(); const blocked = { ...s0, discs: s0.discs.map(d => (d.kind === 'black' && d.id === 'o1' ? { ...d, x: 0.5, y: BASE[1] } : d)) };
  const after = settle(blocked, []); const st = after.discs.find(d => d.kind === 'striker')!; assert.equal(after.turn, 1);
  for (const d of after.discs) if (d.kind !== 'striker' && !d.in) assert.ok(Math.hypot(d.x - st.x, d.y - st.y) >= d.r + st.r - 1e-9);
});

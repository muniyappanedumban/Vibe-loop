// R77 Gilli-Danda: skill decides; same taps give the same result; fielders only catch what they can reach.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { hit, meter, matchNew, record, flightAt, FIELDERS, RUN } from '../src/lib/games16/gilli.ts';
test('meter goes 0→1→0', () => { assert.equal(meter(0), 0); assert.equal(meter(700), 1); assert.ok(meter(350) > 0.49 && meter(350) < 0.51); });
test('bad taps are out; a good pop + clean swing goes far', () => {
  assert.equal(hit(0.1, 0.5).why, 'no-pop'); assert.equal(hit(0.9, 0.98).why, 'missed');
  const good = hit(1, 0.5), weak = hit(0.4, 0.3); assert.ok(good.range > weak.range); assert.deepEqual(hit(0.8, 0.45), hit(0.8, 0.45));
});
test('a catch only when a fielder can run there in the flight time', () => {
  for (let p = 0.2; p <= 1; p += 0.05) for (let w = 0.1; w <= 0.9; w += 0.05) { const h = hit(p, w); if (h.why === 'caught') assert.ok(Math.abs(h.range - FIELDERS[h.catcher!]) <= RUN * h.flight + 1e-9); else if (!h.out) assert.ok(FIELDERS.every(f => Math.abs(h.range - f) > RUN * h.flight)); }
  const h = hit(0.6, 0.5); const end = flightAt(h, h.flight); assert.ok(Math.abs(end.x - h.range) < 1e-6); assert.equal(end.y, 0);
});
test('match: three strikes or out, then the other player; game over after both', () => {
  let m = matchNew(); const g = hit(1, 0.5); assert.ok(!g.out || g.why === 'caught');
  m = record(m, { ...g, out: false }); m = record(m, { ...g, out: false }); m = record(m, { ...g, out: false }); assert.equal(m.turn, 1); assert.ok(m.scores[0] > 0);
  m = record(m, hit(0.1, 0.5)); assert.ok(m.over);
});
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('Gilli-Danda screen: new id switch exactly true; old screen untouched; registered', () => {
  const s = __RFS(new URL('../src/screens/games16/GilliDanda.tsx', import.meta.url), 'utf8'); assert.match(s, /game_gillidanda2 === true/); assert.match(s, /if \(rm\) \{ const n = record\(m, h\)/);
  const hub = (__RFS(new URL('../src/screens/GamesHub.tsx', import.meta.url), 'utf8') + __RFS(new URL('../src/lib/gameRoutes.ts', import.meta.url), 'utf8')); assert.match(hub, /gillidanda: 'GameGilli'/); assert.ok(!hub.includes("gillidanda2: 'GameGilliDanda'"), 'R79: hidden');
});

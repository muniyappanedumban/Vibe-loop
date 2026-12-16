// R77/R79 Cricket: fixed fast deliveries, timing decides, never random.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { delivery, play, matchNew, record, ballNo, OVERS, WICKETS } from '../src/lib/games16/cricket.ts';
test('deliveries are fast and repeatable', () => { for (let n = 0; n < 24; n++) { const b = delivery(n); assert.ok(b.speed >= 34 && b.speed <= 40); assert.deepEqual(delivery(n), b); assert.ok(b.arriveMs > 400 && b.arriveMs < 700); } });
test('timing decides: perfect beats good beats edge beats miss', () => {
  const b = delivery(1); assert.equal(play(b, b.arriveMs).quality, 'perfect'); assert.equal(play(b, b.arriveMs + 50).quality, 'good'); assert.equal(play(b, b.arriveMs - 90).quality, 'edge'); assert.equal(play(b, b.arriveMs + 300).quality, 'miss');
  const wide = [...Array(24).keys()].map(delivery).find(x => x.line === 'wide')!; assert.equal(play(wide, null).out, false); const st = delivery(1); assert.equal(play(st, null).out, true);
});
test('a late edge outside off is caught', () => { const off = [...Array(24).keys()].map(delivery).find(x => x.line === 'off')!; const s = play(off, off.arriveMs + 80); assert.equal(s.how, 'caught'); });
test('innings end on wickets or overs; the chase stops when passed', () => {
  let m = matchNew(); for (let k = 0; k < WICKETS; k++) m = record(m, { runs: 0, out: true, kind: 'miss', dir: 0, quality: 'miss' }); assert.equal(m.batting, 1); assert.equal(ballNo(m), OVERS * 6);
  m = record(m, { runs: 6, out: false, kind: 'six', dir: 0, quality: 'perfect' }); assert.ok(m.over); assert.equal(m.winner, 1);
});
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('Cricket screen: switch exactly true, no difficulty UI, registered; hub hides retired games', () => {
  const s = __RFS(new URL('../src/screens/games16/Cricket.tsx', import.meta.url), 'utf8'); assert.match(s, /game_cricket === true/); assert.ok(!/[Dd]ifficulty|Level \d|level \d|Easy|Medium/.test(s.replace(/^\/\/.*$/gm, '')));
  const hub = (__RFS(new URL('../src/screens/GamesHub.tsx', import.meta.url), 'utf8') + __RFS(new URL('../src/lib/gameRoutes.ts', import.meta.url), 'utf8')); assert.match(hub, /cricket: 'GameCricket'/); assert.match(hub, /filter\(\(g: any\) => !g\.hidden\)/);
});

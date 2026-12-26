// Glow finds (audit B/59): strict switches, who may answer, the order of a trail, when a premiere's video jumps.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { askPath, FINDS, findsOn, hour, jumpTo, mayAnswer, toggle } from '../src/lib/glowFinds';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('nothing is shown unless a switch is exactly true', () => {
  for (const f of [undefined, {}, { loopTrails: 'on', timeBox: 1 }]) assert.deepEqual(findsOn(f), []);
  assert.deepEqual(findsOn({ timeBox: true }).map(x => x.route), ['TimeBox']);
});
test('the main switch discovery off: Pulse, TimeBox and Start fresh are not offered, the others stay', () => {
  const all = Object.fromEntries(FINDS.map(x => [x.key, true]));
  assert.equal(findsOn({ ...all, discovery: true }).length, FINDS.length);
  assert.deepEqual(findsOn({ ...all, discovery: false }).map(x => x.key), ['communityPremiere', 'dailyDigest', 'loopTrails', 'skillJourney', 'communityQuestions']);
});
test('every find opens a registered screen and has a server switch', () => {
  const reg = __RFS(new URL('../src/screens/extras/index.ts', import.meta.url), 'utf8').split('Audit B/59')[1]; const srv = __RFS(new URL('../../backend/app/feature_registry.py', import.meta.url), 'utf8');
  for (const x of FINDS) { assert.match(reg, new RegExp(`\\b${x.route}\\b`)); assert.ok(srv.includes(`"${x.key}"`), x.key); }
});
test('only the creator who was asked answers; never the author, never twice', () => {
  const a = { mine: false, answerPostId: null, creator: null };
  assert.equal(mayAnswer(a, 'me'), true); assert.equal(mayAnswer({ ...a, mine: true }, 'me'), false); assert.equal(mayAnswer({ ...a, answerPostId: 'p' }, 'me'), false);
  assert.equal(mayAnswer({ ...a, creator: { id: 'x' } }, 'me'), false); assert.equal(mayAnswer({ ...a, creator: { id: 'me' } }, 'me'), true);
});
test('a creator opens the requests sent to them, newest first', () => {
  assert.equal(askPath('request', undefined, 'me'), '/asks?kind=request&creatorId=me&sort=new'); assert.equal(askPath('request', 'u1', 'me'), '/asks?kind=request&creatorId=u1');
  assert.equal(askPath('question', undefined, 'me'), '/asks?kind=question'); assert.equal(askPath('request', undefined, null), '/asks?kind=request');
});
test('order of taps, small drift, hours', () => {
  assert.deepEqual(toggle(toggle(toggle([], 'b'), 'a'), 'b'), ['a']); assert.equal(jumpTo(10, 11), null); assert.equal(jumpTo(10, 40), 40);
  assert.deepEqual([0, 8, 12, 20].map(hour), ['12 am', '8 am', '12 pm', '8 pm']);
});

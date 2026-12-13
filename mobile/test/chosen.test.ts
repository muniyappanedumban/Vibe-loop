import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { asNumber, chosenBody, chosenFrom, chosenOn, chosenStop, NOBODY, toggled } from '../src/lib/chosenRules';
import { blinkAudience, blinkChoice, BLINK_NOT_YET } from '../src/lib/blinkAudience';
const A = { id: 'u1', name: 'Asha' };
test('OFF unless the switch for that kind is exactly on', () => {
  for (const f of [null, {}, { chosenPosts: 1, chosenFlicks: 'yes', blinkChoose: {} }]) for (const k of ['blink', 'video', 'drop'] as const) assert.equal(chosenOn(f as any, k), false);
  assert.equal(chosenOn({ chosenPosts: true }, 'drop'), true); assert.equal(chosenOn({ chosenPosts: true }, 'video'), false); assert.equal(chosenOn({ chosenPosts: true }, 'blink'), false);
});
test('nothing goes out without people or with the switch off, and the body says exactly who', () => {
  const c = toggled(NOBODY, A); assert.ok(chosenStop('chosen', NOBODY, true)); assert.ok(chosenStop('chosen', c, false)); assert.equal(chosenStop('chosen', c, true), null); assert.equal(chosenStop('public', NOBODY, false), null);
  assert.deepEqual(chosenBody('chosen', c), { chosen: { mode: 'only', ids: ['u1'] } }); assert.deepEqual(chosenBody('public', c), {}); assert.deepEqual(toggled(c, A).people, []);
  assert.deepEqual(chosenFrom({ mode: 'x', people: [null, { id: 5 }, A] }), { mode: 'only', people: [A] }); assert.deepEqual(chosenFrom(null), NOBODY);
});
test('a Blink for chosen people passes the outbox only while its switch is on', () => {
  for (const m of ['only', 'except']) { const b = blinkAudience('chosen', { mode: m, people: [A] }); assert.equal(blinkChoice('/sparks', b), BLINK_NOT_YET); assert.equal(blinkChoice('/sparks', b, true), null); }
  for (const b of [blinkAudience('chosen'), { audience: 'custom', include: [] }, { audience: 'close', include: ['u1'] }, { audience: 'custom', include: ['u1'], only: ['u2'] }]) assert.equal(blinkChoice('/sparks', b, true), BLINK_NOT_YET);
});
test('a typed number is told from a name', () => { assert.equal(asNumber('98000 00001'), '98000 00001'); for (const x of ['riya', '@u1', '123', 'room 1234567890']) assert.equal(asNumber(x), null); });
test('the composer refuses before it uploads', () => { const s = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8'); assert.match(s, /const publish = async \(\) => \{\n    const wait = chosenStop\(audience, chosen, chosenOk\); if \(wait\) return show/); });

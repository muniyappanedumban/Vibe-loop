import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { BOTH_SIDES, cleanAll, onlyOf, cleanPicks, modOf, motionLevel, pickShown, placeMoves } from '../src/lib/motionRules.ts';

const on = cleanPicks(null);
const row = (key: string, d = true) => ({ key, area: 'a', default: d });
const cfg = (o: any = {}) => ({ theme: o.theme ?? {}, motion: o.motion ?? {} });
const mine = (mod: string, v: string) => cleanPicks({ [mod]: v });

test('nothing configured: as designed', () => {
  for (const c of [undefined, null, {}, cfg()]) for (const m of ['social', 'chat'] as const) assert.equal(motionLevel(c, m, on, false), 'full');
});
test("the phone's Reduce Motion wins over every combination", () => {
  for (const en of [true, false, undefined]) for (const red of [true, false]) for (const uc of [true, false]) for (const v of ['on', 'reduced', 'off']) for (const m of ['social', 'chat'] as const) {
    const c = cfg({ theme: { [m]: { motion: { enabled: en } } }, motion: { reduced: { [m]: red }, userControl: { [m]: uc }, places: { 'glow.x': true, 'hush.x': true } } });
    assert.equal(motionLevel(c, m, mine(m, v), true), 'off');
    assert.equal(placeMoves(c, row(m === 'chat' ? 'hush.x' : 'glow.x'), mine(m, v), true), false);
  }
});
for (const [m, other] of [['social', 'chat'], ['chat', 'social']] as const) {
  test(`${m}: master, reduced and choice touch this side only`, () => {
    for (const c of [cfg({ theme: { [m]: { motion: { enabled: false } } } }), cfg({ motion: { reduced: { [m]: true } } })]) {
      assert.notEqual(motionLevel(c, m, on, false), 'full'); assert.equal(motionLevel(c, other, on, false), 'full');
    }
    const c = cfg({ motion: { userControl: { [m]: true } } });
    assert.equal(motionLevel(c, m, mine(m, 'off'), false), 'off');
    assert.equal(motionLevel(c, m, mine(m, 'reduced'), false), 'reduced');
    assert.equal(motionLevel(c, other, mine(m, 'off'), false), 'full');
    assert.ok(pickShown(c, m)); assert.ok(!pickShown(c, other));
  });
  test(`${m}: an earlier choice is not used once admin stops it`, () => assert.equal(motionLevel(cfg(), m, mine(m, 'off'), false), 'full'));
  test(`${m}: a person cannot undo admin's reduced or off`, () => {
    assert.equal(motionLevel(cfg({ motion: { reduced: { [m]: true }, userControl: { [m]: true } } }), m, on, false), 'reduced');
    const off = cfg({ theme: { [m]: { motion: { enabled: false } } }, motion: { userControl: { [m]: true } } });
    assert.equal(motionLevel(off, m, on, false), 'off'); assert.ok(!pickShown(off, m));
  });
}
test('only true lets people choose', () => { for (const v of [1, 'yes', {}, null]) assert.ok(!pickShown(cfg({ motion: { userControl: { social: v } } }), 'social')); });
test('places: area, place, default, unknown', () => {
  assert.ok(placeMoves(cfg(), row('glow.x'), on, false)); assert.ok(!placeMoves(cfg(), row('glow.x', false), on, false)); assert.ok(!placeMoves(cfg(), undefined, on, false));
  assert.ok(!placeMoves(cfg({ motion: { areas: { a: false }, places: { 'glow.x': true } } }), row('glow.x'), on, false));
  assert.ok(!placeMoves(cfg({ motion: { places: { 'glow.x': false } } }), row('glow.x'), on, false));
  assert.ok(placeMoves(cfg({ motion: { places: { 'glow.x': true } } }), row('glow.x', false), on, false));
  assert.ok(!placeMoves(cfg({ motion: { reduced: { social: true } } }), row('glow.x'), on, false));
});
test('shared places follow the side the person is in', () => {
  assert.equal(modOf('both.x', 'chat'), 'chat'); assert.equal(modOf('both.x', 'social'), 'social'); assert.equal(modOf('glow.x', 'chat'), 'social'); assert.equal(modOf('hush.x', 'social'), 'chat');
  const c = cfg({ motion: { reduced: { chat: true } } });
  assert.ok(!placeMoves(c, row('both.x'), on, false, 'chat')); assert.ok(placeMoves(c, row('both.x'), on, false, 'social'));
});
test('nothing saved is on, unreadable is reduced', () => {
  for (const v of [null, undefined, {}]) assert.deepEqual(cleanPicks(v), { social: 'on', chat: 'on' });
  for (const v of [3, 'x', [], { social: 7, chat: 'x' }, { social: null, chat: true }]) assert.deepEqual(cleanPicks(v), { social: 'reduced', chat: 'reduced' });
  assert.deepEqual(cleanPicks({ social: 7 }), { social: 'reduced', chat: 'on' });
});

test('before a side exists, and while it changes: the stricter side', () => {
  for (const k of BOTH_SIDES) for (const m of ['social', 'chat']) for (const here of ['social', 'chat'] as const)
    assert.ok(!placeMoves(cfg({ motion: { reduced: { [m]: true } } }), row(k), on, false, here), `${k} ${m} ${here}`);
  for (const k of BOTH_SIDES) assert.ok(placeMoves(cfg(), row(k), on, false, 'chat'));
});
test('the phone wins with a missing, old or unreadable config too', () => { for (const c of [undefined, null, 3, 'x', [], { motion: 'x' }, { theme: null }]) for (const m of ['social', 'chat'] as const) assert.equal(motionLevel(c, m, on, true), 'off'); });
test('unreadable values have today\'s effect', () => { for (const v of ['yes', 1, {}, [], null]) assert.equal(motionLevel(cfg({ motion: { reduced: { chat: v }, userControl: { chat: v } } }), 'chat', mine('chat', 'off'), false), 'full'); });
test('choices per account; signed-out ones leave', () => {
  const by = cleanAll({ a: { social: 'off' }, b: { chat: 'x' } });
  assert.deepEqual(by, { a: { social: 'off', chat: 'on' }, b: { social: 'on', chat: 'reduced' } });
  assert.deepEqual(Object.keys(onlyOf(by, ['b'])), ['b']); for (const v of [null, 'x', []]) assert.deepEqual(cleanAll(v), {});
});

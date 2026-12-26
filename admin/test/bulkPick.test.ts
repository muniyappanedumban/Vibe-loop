import { test } from 'node:test';
import assert from 'node:assert/strict';
import { alone, everyId, flipAll, flipOne, pctRule, still } from '../src/bulkPick.ts';
import { deskMany } from '../src/deskBulk.ts';
test('choosing: some, all, none, and never a row that has gone', () => {
  assert.deepEqual(still(['a', 'x'], ['a', 'b']), ['a']); assert.deepEqual(flipOne(['a'], 'b'), ['a', 'b']); assert.deepEqual(flipOne(['a', 'b'], 'a'), ['b']);
  assert.deepEqual(flipAll(['a'], ['a', 'b']), ['a', 'b']); assert.deepEqual(flipAll(['a', 'b'], ['a', 'b']), []); assert.deepEqual(flipAll([], []), []);
});
test('money, payouts, protection and Walk me home are never part of all; nor anything before the list is known', () => {
  const reg = [{ key: 'polls', default: true, sensitivity: 'normal' as const }, { key: 'tips', default: false, sensitivity: 'money' as const }, { key: 'safeCircle', default: true, sensitivity: 'protected' as const }];
  assert.deepEqual(['polls', 'tips', 'safeCircle', 'walkHome', 'payouts', 'unknown'].map(k => alone(k, reg)), [false, true, true, true, true, false]); assert.equal(alone('polls', null), true);
});
test('desks: every thing one of the rows can do, with how many; no paper and no name for all', () => {
  const f = (key: string, kind: 'number' | 'paper' | 'text') => ({ key, name: key, kind, value: null });
  assert.deepEqual(deskMany([{ id: '1', title: 'A', actions: [{ key: 'off', name: 'Switch off' }, { key: 'edit', name: 'Change', fields: [f('name', 'text'), f('most', 'number'), f('photo', 'paper')] }] }, { id: '2', title: 'B', actions: [{ key: 'edit', name: 'Change', danger: true, fields: [] }] }])
    .map(x => [x.key, x.n, x.danger, x.fields.map(y => y.key)]), [['off', 1, false, []], ['edit', 2, true, ['most']]]);
});
test('all that match: page after page, never twice, never more than the most', async () => {
  const pages: Record<string, { ids: string[]; next?: string }> = { '': { ids: ['a', 'b'], next: 'b' }, b: { ids: ['b', 'c'], next: 'c' }, c: { ids: ['d'], next: 'c' } };
  assert.deepEqual(await everyId(async a => pages[a]), { ids: ['a', 'b', 'c', 'd'], cut: false }); assert.deepEqual(await everyId(async a => pages[a], 2), { ids: ['a', 'b'], cut: true });
});
test('one per cent rule for many prices: wrong ones never go out', () => {
  assert.deepEqual(pctRule('10', ''), { pct: 10, states: [] }); assert.deepEqual(pctRule('-5', 'tn, KL,tn'), { pct: -5, states: ['TN', 'KL'] });
  for (const [p, s] of [['', ''], ['0', ''], ['1.5', ''], ['201', ''], ['-91', ''], ['ten', ''], ['10', 'Tamil Nadu']]) assert.equal(pctRule(p, s), null, `${p} ${s}`);
});

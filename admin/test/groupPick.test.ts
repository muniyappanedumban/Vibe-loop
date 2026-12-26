import { test } from 'node:test';
import assert from 'node:assert/strict';
import { canAll, groupWords, join, onlyAll, split } from '../src/groupPick.ts';

test('a group is chosen, never typed as a code', () => {
  assert.deepEqual([split('plan:plus'), split('my testers'), split('')], [['plan', 'plus'], ['list', 'my testers'], ['', '']]);
  assert.deepEqual([join('plan', 'plus'), join('plan', ''), join('list', 'my testers', true), join('list', 'testers'), join('plan', '*', true)], ['plan:plus', '', 'my testers', 'list:testers', 'plan:*']);
  assert.deepEqual([onlyAll('creator'), onlyAll('plan'), canAll('list'), canAll('plan'), canAll('')], [true, false, false, true, false]);
});

test('a saved group is shown in words; an unknown one stays as it is', () => {
  const kinds = [{ kind: 'plan', name: 'People with a plan', choices: true }];
  assert.deepEqual([groupWords('plan:*', kinds), groupWords('plan:plus', kinds), groupWords('plan:plus', kinds, { 'plan:plus': 'Plus' }), groupWords('gone:x', kinds), groupWords('plan:*', [])], ['People with a plan: all', 'People with a plan: plus', 'People with a plan: Plus', 'gone:x', 'plan:*']);
});

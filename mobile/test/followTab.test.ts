import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { followTab } from '../src/lib/followTab.ts';

test('only the two real lists are accepted', () => {
  assert.equal(followTab('following'), 'following');
  for (const v of ['followers', undefined, null, '', 'x', '../me', ['following'], 'Following']) assert.equal(followTab(v), 'followers');
});
test('the screen uses it', () => assert.match(readFileSync(new URL('../src/screens/FollowList.tsx', import.meta.url), 'utf8'), /followTab\(route/));

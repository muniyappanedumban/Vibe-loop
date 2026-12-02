import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { followTab } from '../src/lib/followTab.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

test('only the two real lists are accepted', () => {
  assert.equal(followTab('following'), 'following');
  for (const v of ['followers', undefined, null, '', 'x', '../me', ['following'], 'Following']) assert.equal(followTab(v), 'followers');
});
test('the screen uses it', () => assert.match(__RFS(new URL('../src/screens/FollowList.tsx', import.meta.url), 'utf8'), /followTab\(route/));

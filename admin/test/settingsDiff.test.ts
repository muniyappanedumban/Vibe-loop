import { test } from 'node:test';
import assert from 'node:assert/strict';
import { diff } from '../src/settingsDiff.ts';

test('only what differs, by its path', () => {
  assert.deepEqual(diff({ features: { polls: true, blog: false }, limits: { a: 1 } }, { features: { polls: false, blog: false }, limits: { a: 1, b: '' } }),
    [{ path: 'features › polls', a: 'ON', b: 'OFF' }, { path: 'limits › b', a: 'Not set', b: '(empty)' }]);
  assert.deepEqual(diff({ a: { b: 1 } }, { a: { b: 1 } }), []);
});
test('menu items are matched by key, so moving one does not mark them all', () => {
  const x = { nav: [{ key: 'home', label: 'Home' }, { key: 'me', label: 'Me' }] }, y = { nav: [{ key: 'me', label: 'Profile' }, { key: 'home', label: 'Home' }] };
  assert.deepEqual(diff(x, y), [{ path: 'nav › me › label', a: 'Me', b: 'Profile' }]);
});
test('a layer that was not there, and an emptied part', () => {
  assert.deepEqual(diff(null, { modules: { chat: false } }), [{ path: 'modules › chat', a: 'Not set', b: 'OFF' }]);
  assert.deepEqual(diff({ tags: ['a'] }, { tags: [] }), [{ path: 'tags', a: '["a"]', b: '[]' }]);
});

import { plainPath } from '../src/settingsDiff.ts';
test('the review list names a setting in plain words', () => {
  assert.equal(plainPath('features.mapZones'), 'Switch: Map zones');
  assert.equal(plainPath('limits.maxPhotosPerPost'), 'Limit: Max photos per post');
  assert.equal(plainPath('defaults.glow.privateProfile'), 'Starting value: Glow, Private profile');
  assert.equal(plainPath('somethingElse.value_here'), 'Something else, Value here');
  assert.equal(plainPath('Defaults › glow › private profile'), 'Starting value: Glow, Private profile');
});

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { starredAllPath } from '../src/chat/starRules.ts';

test('starredAllPath builds GET /me/starred with cursor and clamped limit', () => {
  assert.equal(starredAllPath(), '/me/starred');
  assert.equal(starredAllPath('1700:msg_a', 20), '/me/starred?before=1700%3Amsg_a&limit=20');
  assert.equal(starredAllPath(undefined, 500), '/me/starred?limit=100');
});

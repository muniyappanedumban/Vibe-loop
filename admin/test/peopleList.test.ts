import { test } from 'node:test';
import assert from 'node:assert/strict';
import { peopleQuery } from '../src/peopleList.ts';
test('only chosen filters are asked for; words are safe in the address', () => {
  assert.equal(peopleQuery('', {}, 0), '/admin/users?more=true&limit=100&offset=0');
  assert.equal(peopleQuery(' a&b ', { status: 'suspended', kind: '', state: 'KL', odd: 'x' }, 100), '/admin/users?more=true&limit=100&offset=100&q=a%26b&status=suspended&state=KL');
});

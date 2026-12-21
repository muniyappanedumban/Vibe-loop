import { test } from 'node:test';
import assert from 'node:assert/strict';
import { countText, entries, normalise, sha256 } from '../src/customerListModel.ts';

test('normalises like the server and never keeps raw junk', () => {
  assert.equal(normalise(' Asha@Mail.IN '), 'asha@mail.in');
  assert.equal(normalise('+91 98765-43210'), '9876543210');
  assert.equal(normalise('12345'), null);
  assert.deepEqual(entries('a@b.in\n+919876543210, 9876543210;bad'), { ok: ['a@b.in', '9876543210'], bad: 1 });
});
test('hashes with SHA-256 and shows counts only', async () => {
  assert.equal(await sha256('abc'), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  assert.match(await sha256('x'), /^[0-9a-f]{64}$/);
  assert.equal(countText({ id: 'l', name: 'n', matched: null, fewerThan: 100, deletesAt: 0 }), 'Fewer than 100 matched');
});

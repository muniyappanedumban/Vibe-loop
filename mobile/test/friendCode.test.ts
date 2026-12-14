import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cleanFriendCode, friendCodeLive, friendCodeReady, showFriendCode } from '../src/lib/friendCode';
test('typed codes are read like the server reads them', () => {
  assert.equal(cleanFriendCode(' abcd-efgh '), 'ABCDEFGH');
  assert.equal(cleanFriendCode('ab0o1i'), 'AB');
  assert.equal(friendCodeReady('abcd efgh'), true);
  assert.equal(friendCodeReady('abcdefg'), false);
});
test('shown in two halves', () => {
  assert.equal(showFriendCode('ABCDEFGH'), 'ABCD-EFGH');
});
test('a code is shown until its time is up', () => {
  assert.equal(friendCodeLive({ code: 'ABCDEFGH', until: 2000 }, 1000), true);
  assert.equal(friendCodeLive({ code: 'ABCDEFGH', until: 500 }, 1000), false);
  assert.equal(friendCodeLive(null, 1000), false);
});

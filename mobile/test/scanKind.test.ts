import { test } from 'node:test';
import assert from 'node:assert/strict';
import { scanKind } from '../src/lib/scanKind';

test('join codes stay joins whatever the switch', () => {
  for (const on of [false, true]) {
    assert.deepEqual(scanKind('vibeloop://qr/tok_test_0001', on), { kind: 'join', token: 'tok_test_0001' });
    assert.deepEqual(scanKind('https://vibeloop.app/qr/tok_test_0001', on), { kind: 'join', token: 'tok_test_0001' });
    assert.deepEqual(scanKind('tok_test_0001', on), { kind: 'join', token: 'tok_test_0001' });
  }
});

test('post links open only with postQr ON, and are never read as a join token', () => {
  assert.equal(scanKind('https://vibeloop.app/p/post_abcdefghij', false), null);
  assert.deepEqual(scanKind('https://vibeloop.app/p/post_abcdefghij', true), { kind: 'link', url: 'https://vibeloop.app/p/post_abcdefghij' });
  assert.equal(scanKind('', true), null);
  assert.equal(scanKind('hello world', true), null);
});

test('a sign-in pairing code is read only with qrPair ON, and never as a join or a link', () => {
  const qr = 'vibeloop://pair/otp_abc123.n0nce_ABCDEFG';
  assert.equal(scanKind(qr, true, false), null);
  assert.deepEqual(scanKind(qr, false, true), { kind: 'pair', id: 'otp_abc123', n: 'n0nce_ABCDEFG' });
});

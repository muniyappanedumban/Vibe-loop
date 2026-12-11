import { test } from 'node:test';
import assert from 'node:assert/strict';
import { scanKind } from '../src/lib/scanKind';

test('join codes stay joins whatever the switch', () => {
  for (const on of [false, true]) {
    assert.deepEqual(scanKind('vibeloop://qr/abcDEF_123-x', on), { kind: 'join', token: 'abcDEF_123-x' });
    assert.deepEqual(scanKind('https://vibeloop.app/qr/abcDEF_123-x', on), { kind: 'join', token: 'abcDEF_123-x' });
    assert.deepEqual(scanKind('abcDEF_123-x', on), { kind: 'join', token: 'abcDEF_123-x' });
  }
});

test('post links open only with postQr ON, and are never read as a join token', () => {
  assert.equal(scanKind('https://vibeloop.app/p/post_abcdefghij', false), null);
  assert.deepEqual(scanKind('https://vibeloop.app/p/post_abcdefghij', true), { kind: 'link', url: 'https://vibeloop.app/p/post_abcdefghij' });
  assert.equal(scanKind('', true), null);
  assert.equal(scanKind('hello world', true), null);
});

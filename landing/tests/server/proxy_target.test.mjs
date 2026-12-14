import { test } from 'node:test';
import assert from 'node:assert/strict';
import { proxyTarget } from '../../server/index.mjs';

test('proxyTarget keeps requests on the API origin', () => {
  assert.equal(proxyTarget('/auth/login?x=1', 'https://api.example.com').href, 'https://api.example.com/auth/login?x=1');
  assert.equal(proxyTarget('//evil.com/auth/login', 'https://api.example.com'), null);
  assert.equal(proxyTarget('http://evil.com/x', 'https://api.example.com'), null);
  assert.equal(proxyTarget('/x', 'file:///etc'), null);
  assert.equal(proxyTarget('/x', 'not a url'), null);
});

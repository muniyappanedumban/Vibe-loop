// The landing server's own Content-Security-Policy: every protective directive is present (a comment once swallowed four of them,
// and a browser check can't see a missing directive: it produces no violation). bg vibeloop2, after bg vibeloop3's read.
import test from 'node:test';
import assert from 'node:assert/strict';
import { csp, _resetCsp } from '../../server/index.mjs';

const parts = s => Object.fromEntries(s.split(';').map(x => x.trim()).filter(Boolean).map(x => [x.split(' ')[0], x]));

test('every protective directive is there', async () => {
  _resetCsp(); const p = parts(await csp({ dist: '/nonexistent', apiOrigin: '' }));
  for (const d of ['default-src', 'script-src', 'style-src', 'img-src', 'font-src', 'connect-src', 'frame-ancestors', 'base-uri', 'form-action', 'object-src'])
    assert.ok(p[d], `missing ${d}`);
  assert.equal(p['frame-ancestors'], "frame-ancestors 'none'"); assert.equal(p['object-src'], "object-src 'none'"); assert.equal(p['base-uri'], "base-uri 'self'");
  assert.equal(p['connect-src'], "connect-src 'self'");
});

test('a full API origin is allowed for calls and images, and nothing else is widened', async () => {
  _resetCsp(); const p = parts(await csp({ dist: '/nonexistent', apiOrigin: 'https://api.example.test/some/path' }));
  assert.equal(p['connect-src'], "connect-src 'self' https://api.example.test"); assert.equal(p['img-src'].split(' ').at(-1), 'https://api.example.test');
  assert.equal(p['script-src'], "script-src 'self'"); _resetCsp();
});

test('the inner name of the API never reaches a browser', async () => {
  _resetCsp(); assert.ok(!(await csp({ dist: '/nonexistent', apiOrigin: 'http://api:8000' })).includes('api:8000')); _resetCsp();
});

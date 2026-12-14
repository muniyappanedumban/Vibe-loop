import { test } from 'node:test'; import assert from 'node:assert/strict';
import { awayOk, backFrom } from '../src/ssoModel.ts';
test('only the answer to this tab’s own sign-in is taken', () => {
  assert.deepEqual(backFrom('?code=c1&state=s1', 's1'), { code: 'c1', state: 's1' });
  for (const [q, s] of [['?code=c1&state=s2', 's1'], ['?code=c1&state=s1', null], ['?code=c1', 's1'], ['', null]] as const) assert.equal(backFrom(q, s), null);
  assert.deepEqual(backFrom('?error=access_denied&state=s1', 's1'), { failed: true });
});
test('the page is left only for a safe address', () => {
  assert.ok(awayOk('https://login.nila.in/a?b=1', 'ads.x.in')); assert.ok(awayOk('http://127.0.0.1:9/a', '127.0.0.1'));
  for (const u of ['http://login.nila.in', 'javascript:alert(1)', 'nonsense', 'http://127.0.0.1:9/a']) assert.ok(!awayOk(u, 'ads.x.in'));
});

import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pastedLink } from '../src/lib/pastedLink.ts';
import { parseIncoming } from '../src/lib/incoming.ts';
const T = 'abcDEF123_-xyz4567890', CALL = `vibeloop://open/CallLinkOpen?t=${T}`, GROUP = 'vibeloop://open/JoinCode?group=cv_1a2b';

test('a pasted call link or group code link opens its screen, also inside a message', () => {
  assert.deepEqual(pastedLink(`Call me on VibeLoop Hush: ${CALL}\nSee you`), { route: 'CallLinkOpen', params: { t: T } });
  assert.deepEqual(pastedLink(` ${GROUP} `), { route: 'JoinCode', params: { group: 'cv_1a2b' } });
});
test('nothing else does', () => {
  for (const x of ['', T, `vibeloop://qr/${T}`, 'vibeloop://open/Call?peer=u1', 'vibeloop://open/GroupCall?convId=cv_1', 'vibeloop://open/CallLinkOpen?t=short', `vibeloop://open/CallLinkOpen?t=${'x'.repeat(65)}`, 'vibeloop://open/JoinCode?group='])
    assert.equal(pastedLink(x), null, x);
});
test('a tap outside the app still opens neither', () => { assert.equal(parseIncoming(CALL), null); assert.equal(parseIncoming(GROUP), null); });
test('the invite screen uses it, and no shared message carries a link that cannot open', () => {
  const rd = (f: string) => readFileSync(new URL(`../src/chat/screens/${f}.tsx`, import.meta.url), 'utf8');
  assert.match(rd('QrJoin'), /pastedLink\(raw\)/); assert.doesNotMatch(rd('GroupInfo'), /open\/GroupCall/);
});

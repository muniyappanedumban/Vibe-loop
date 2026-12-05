import test from 'node:test';
import assert from 'node:assert/strict';
import { ACCENTS, identityOn, okAccent } from '../src/lib/hoodIdentity';

test('hood identity: strict switch, and every accent is one the server accepts', () => {
  assert.equal(identityOn({ townIdentity: 'true' }), false); assert.equal(identityOn({ townIdentity: true }), true);
  assert.ok(ACCENTS.every(okAccent)); assert.equal(okAccent('red'), false);
});

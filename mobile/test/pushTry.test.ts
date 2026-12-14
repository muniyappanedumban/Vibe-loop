import { test } from 'node:test';
import assert from 'node:assert/strict';
import { FAILED_WAIT, OK_FOR, mayTry, permitted, type Try } from '../src/lib/pushTry.ts';

test('a registration that failed is not tried again each time the app comes to the front', () => {
  let last: Try = null, tries = 0;
  for (let t = 0; t < 60_000; t += 100) if (mayTry(last, 'a', t)) { tries++; last = { of: 'a', at: t, state: 'failed' }; }      // the loop on the owner's phone
  assert.equal(tries, 1);
  assert.equal(mayTry({ of: 'a', at: 0, state: 'busy' }, 'a', 500), false);
  assert.equal(mayTry({ of: 'a', at: 0, state: 'failed' }, 'a', FAILED_WAIT), true);
  assert.equal(mayTry({ of: 'a', at: 0, state: 'ok' }, 'a', OK_FOR - 1), false);
  assert.equal(mayTry({ of: 'a', at: 0, state: 'ok' }, 'b', 1), true);      // another account: at once
});
test('an allowed permission never opens the phone window again', async () => {
  let asked = 0; const api = (granted: boolean) => ({ getPermissionsAsync: async () => ({ granted }), requestPermissionsAsync: async () => { asked++; return { granted: true }; } });
  assert.equal(await permitted(api(true)), true); assert.equal(asked, 0);
  assert.equal(await permitted(api(false)), true); assert.equal(asked, 1);
});

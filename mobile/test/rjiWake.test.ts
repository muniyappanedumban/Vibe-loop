// Audit row 13: the wake-word rule and the "may it listen" rule. Every yes is needed; any no stops it.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { afterWake, mayListen } from '../src/lib/rjiWakeCore';

const W = ['hello raji', 'hey raji', 'raji', 'rajee', 'hello rji', 'hey rji', 'rji', 'rj', 'rjj', 'r j'];   // owner 13 Dec: the name is RAJI; the old spellings still wake it
test('the command after the wake word, only when the text starts with it', () => {
  assert.equal(afterWake('Hello RAJI, set an alarm for 6 am', W), 'set an alarm for 6 am');
  assert.equal(afterWake('  hey rji   open maps', W), 'open maps');
  assert.equal(afterWake('RAJI', W), '');
  assert.equal(afterWake('rajee play a song', W), 'play a song'); assert.equal(afterWake('rajiv called', W), null);
  assert.equal(afterWake('rjj call amma', W), 'call amma');
  assert.equal(afterWake('please tell rji to stop', W), null);
  assert.equal(afterWake('rjiabc do it', W), null);          // a longer word that only starts the same is not the wake word
  assert.equal(afterWake('', W), null);
});
test('listening needs the admin switch, the opt-in, the mic switch, the app in front and battery not low', () => {
  const yes = { adminOn: true, optedIn: true, micOn: true, appActive: true, batteryLow: false };
  assert.equal(mayListen(yes), true);
  for (const k of ['adminOn', 'optedIn', 'micOn', 'appActive'] as const) assert.equal(mayListen({ ...yes, [k]: false }), false);
  assert.equal(mayListen({ ...yes, batteryLow: true }), false);
});

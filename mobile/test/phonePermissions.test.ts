import { test } from 'node:test'; import assert from 'node:assert/strict';
import { PERM_KINDS, PERM_WORDS, needsSettings, orderPerms, permLine } from '../src/lib/phonePermissions';

test('every permission has plain words and the phone state becomes one line', () => {
  for (const k of PERM_KINDS) assert.ok(PERM_WORDS[k].title && PERM_WORDS[k].why);
  assert.equal(permLine({ status: 'granted' }).tone, 'ok');
  assert.equal(permLine({ status: 'undetermined' }).tone, 'ask');
  assert.equal(permLine({ status: 'denied', canAskAgain: true }).words, 'Off. LoopVib asks again when you use it.');
  assert.equal(permLine({ status: 'denied', canAskAgain: false }).tone, 'off');
  assert.equal(permLine(null).tone, 'none');
});

test('off ones first, then unasked, allowed, missing; settings only when the phone will not ask again', () => {
  const o = orderPerms({ camera: { status: 'granted' }, mic: { status: 'denied', canAskAgain: false }, notifications: null, location: { status: 'undetermined' }, photos: { status: 'granted' }, contacts: { status: 'denied', canAskAgain: true } });
  assert.deepEqual(o, ['mic', 'contacts', 'location', 'camera', 'photos', 'notifications']);
  assert.equal(needsSettings({ status: 'denied', canAskAgain: false }), true);
  assert.equal(needsSettings({ status: 'denied', canAskAgain: true }), false);
  assert.equal(needsSettings(null), false);
});

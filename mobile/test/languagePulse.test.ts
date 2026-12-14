import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pulseLangs, pulsePath, mergePulse, PULSE_LANGS } from '../src/lib/languagePulse';

test('langs follow the server list when given', () => {
  assert.equal(pulseLangs(null).length, PULSE_LANGS.length);
  assert.deepEqual(pulseLangs(['ta', 'en', 'zz']).map(l => l.code), ['en', 'ta']);
});
test('path caps the limit and adds the cursor', () => {
  assert.equal(pulsePath('ta'), '/discover/by-language?lang=ta&limit=20');
  assert.equal(pulsePath('hi', 'a b', 99), '/discover/by-language?lang=hi&limit=50&before=a%20b');
});
test('merge drops repeats', () => {
  assert.deepEqual(mergePulse([{ id: 'a' }], [{ id: 'a' }, { id: 'b' }, { id: 'b' }]).map(p => p.id), ['a', 'b']);
});

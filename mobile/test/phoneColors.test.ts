// Curated 060: own colours kept on this phone only.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { readPals, shownPals } from '../src/lib/phoneColorsRule.ts';
const A = { bg: '#FFFFFF', surface: '#F4F6FA', ink: '#111827', primary: '#1E4C80', accent: '#0E7C86' }, B = { ...A, bg: '#EEEEEE' };
test('the phone\u2019s colours win, each module by itself', () => assert.deepEqual(shownPals({ glow: A, hush: A }, { glow: B }, true), { glow: B, hush: A }));
test('switch off: only the account\u2019s colours', () => assert.deepEqual(shownPals({ hush: A }, { glow: B }, false), { hush: A }));
test('nothing on the account', () => assert.deepEqual(shownPals(null, { glow: B }, true), { glow: B }));
test('a broken or unfinished set is left out', () => { assert.deepEqual(readPals(null), {}); assert.deepEqual(readPals('{x'), {}); assert.deepEqual(readPals('null'), {});
  assert.deepEqual(readPals(JSON.stringify({ glow: A, hush: { ...A, ink: 'red' } })), { glow: A }); });

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { matches, findWords } from '../src/adminFind.ts';

test('admin search drops action words', () => { assert.equal(matches('disable Flicks', 'Flicks switch'), true); assert.deepEqual(findWords('turn off'), []); });
test('admin search knows plain synonyms', () => { assert.equal(matches('money', 'Finance home'), true); assert.equal(matches('driver suspension', 'Rider ban rules'), true); });
test('admin search forgives one wrong letter', () => { assert.equal(matches('refnd', 'Refund policy'), true); assert.equal(matches('maintenence', 'Maintenance mode'), true); });
test('admin search does not match unrelated text', () => { assert.equal(matches('payouts', 'Sticker packs'), false); assert.equal(matches('', 'x'), false); });

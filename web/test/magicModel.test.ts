import { test } from 'node:test';
import assert from 'node:assert/strict';
import { boxOf, fontPath, magicOn, ready, usable, wordBody, type Word } from '../src/magicModel.ts';

test('off unless the server says exactly true', () => { assert.equal(magicOn(undefined), false); assert.equal(magicOn({ magicEdit: 'true' }), false); assert.equal(magicOn({ magicEdit: true }), true); assert.equal(ready(null, 'fonts'), false); });
test('a box stays inside the photo and a click is not a box', () => { assert.deepEqual(boxOf([0.5, 0.5], [-1, 0.25]), { x: 0, y: 0.25, w: 0.5, h: 0.25 }); assert.equal(boxOf([0.5, 0.5], [0.501, 0.9]), null); });
test('empty words are not sent and unused looks are left out', () => {
  const w: Word = { kind: 'text', value: ' Sale ', x: 0.5, y: 0.5, scale: 1, color: '#FFFFFF', font: null };
  assert.deepEqual(usable([w, { ...w, value: '  ' }]).map(wordBody), [{ kind: 'text', value: 'Sale', x: 0.5, y: 0.5, scale: 1, color: '#FFFFFF' }]);
});
test('own fonts come from the signed-in address', () => { assert.equal(fontPath('own:ab'), '/text-styles/fonts/ab'); assert.equal(fontPath('poster'), '/text-styles/files/poster.ttf'); });

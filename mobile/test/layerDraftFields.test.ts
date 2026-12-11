// R187 (vibeloop1, 11 Dec): `hidden` and `name` are draft-only. A hidden layer isn't drawn and isn't posted; a name is never sent.
import test from 'node:test';
import assert from 'node:assert/strict';
import { layerBody, postedLayers, shownLayers, type Layer } from '../src/lib/layers.ts';

const L = (p: Partial<Layer>): Layer => ({ kind: 'text', value: 'hi', x: 0.5, y: 0.5, ...p } as Layer);

test('a hidden layer is not shown and not posted', () => {
  const list = [L({ value: 'a' }), L({ value: 'b', hidden: true })];
  assert.deepEqual(shownLayers(list, 0, true).map(l => l.value), ['a']);
  assert.deepEqual(postedLayers(list).map(l => l.value), ['a']);
});

test('a layer name is never in what is sent', () => {
  const body = layerBody(L({ name: 'my label' })) as Record<string, unknown>;
  assert.equal('name' in body, false); assert.equal('hidden' in body, false);
});

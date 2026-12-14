import test from 'node:test';
import assert from 'node:assert/strict';
import { trackLine, mmss } from '../src/lib/captionTrack';

const c = { text: 'chai time', at: 0.5, align: 'center', style: 'clean' };
test('a saved track shows the translation with the original under it', () => {
  assert.deepEqual(trackLine({ captions: [{ text: 'चाय टाइम', at: 0.5 }] }, c), { ...c, text: 'चाय टाइम', alt: 'chai time' });
});
test('a machine track, no track, another time or an empty line keep the original', () => {
  assert.equal(trackLine({ captions: [{ text: 'चाय', at: 0.5 }], machine: true }, c), c);
  assert.equal(trackLine(null, c), c);
  assert.equal(trackLine({ captions: [{ text: 'चाय', at: 1 }] }, c), c);
  assert.equal(trackLine({ captions: [{ text: ' ', at: 0.5 }] }, c), c);
});
test('mmss', () => { assert.equal(mmss(134), '2:14'); assert.equal(mmss(3725), '1:02:05'); assert.equal(mmss(5.9), '0:05'); });

import test from 'node:test';
import assert from 'node:assert/strict';
import { allowedMarks, markStyle } from '../src/lib/statusMarks';

test('round status marks: OFF = classic ticks; admin allows styles; the person picks one or keeps ticks', () => {
  assert.equal(markStyle({}, 'rings'), 'ticks');
  assert.equal(markStyle({ msgMarks: true }, 'rings'), 'ticks');                                   // master on, no style allowed
  const f = { msgMarks: true, msgMarksRings: true, msgMarksWords: true };
  assert.deepEqual(allowedMarks(f), ['rings', 'words']);
  assert.equal(markStyle(f, undefined), 'rings');                                                    // admin's first allowed style
  assert.equal(markStyle(f, 'words'), 'words');
  assert.equal(markStyle(f, 'face'), 'rings');                                                       // not allowed: falls back
  assert.equal(markStyle(f, 'ticks'), 'ticks');                                                      // the person switched it off
});

import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as E from '../src/lib/studioEdit';
import { switchAngle } from '../src/lib/studioAngles';

const A: E.File = { url: '/media/a.mp4', name: 'Front', kind: 'video', dur: 30 }, B: E.File = { url: '/media/b.mp4', name: 'Back', kind: 'video', dur: 40 };
test('switching angle plays the same moment from the other camera', () => {
  const p = E.addFiles(E.blank(), [A]);
  const q = switchAngle(p, 10, { a: A, b: B, offset: 1.5 });
  assert.equal(q.clips.length, 2); assert.equal(q.clips[1].url, B.url); assert.equal(q.clips[1].start, 11.5); assert.equal(q.clips[0].url, A.url);
  assert.equal(switchAngle(p, 10, { a: A, b: B, offset: -20 }), p);       // B wasn't filming yet
});

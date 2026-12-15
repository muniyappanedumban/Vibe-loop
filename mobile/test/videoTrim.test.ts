// CALLS_15DEC #13: what the chat asks the server for when a video is trimmed before sending.
import test from 'node:test';
import assert from 'node:assert/strict';
import { clipBody } from '../src/chat/videoTrim';

test('nothing changed: sent as it is', () => { assert.equal(clipBody('/media/a.mp4', 10, 0, 10, false, false), null); });
test('ends pulled in, rounded to a tenth', () => { assert.deepEqual(clipBody('/media/a.mp4', 10, 1.234, 6.78, false, false), { url: '/media/a.mp4', start: 1.2, end: 6.8, mute: false }); });
test('mute alone counts as a change', () => { assert.deepEqual(clipBody('/media/a.mp4', 10, 0, 10, true, false), { url: '/media/a.mp4', start: 0, end: 10, mute: true }); });

import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { VOICES, voiceFailed, voiceOf, voiceStop, waitsForVoice } from '../src/lib/voiceFx.ts';
const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const HOLD = 253_402_300_799_000 - 1000; const held = { scheduled: true, publishAt: HOLD, edit: { voice: 'deep' } };

test('the app knows the server’s effects and its waiting time', () => {
  const py = read('../../backend/app/voice_effects.py'); for (const v of VOICES) assert.match(py, new RegExp(`"${v}": `));
  assert.match(py, /HOLD = ARCHIVED - 1000/); assert.match(read('../../backend/app/routes_archive.py'), /ARCHIVED = 253_402_300_799_000/);
});
test('a Drop that waits for its voice isn’t shown as scheduled for a date', () => {
  assert.ok(waitsForVoice(held)); assert.ok(!waitsForVoice({ ...held, publishAt: 1 }) && !waitsForVoice({ ...held, scheduled: false }) && !waitsForVoice({ ...held, edit: { voice: 'off' } }) && !waitsForVoice(null));
  assert.ok(!voiceFailed(held) && !voiceFailed({ ...held, edit: { voice: 'deep', render: 'queued' } }) && voiceFailed({ ...held, edit: { voice: 'deep', render: 'failed' } }) && voiceFailed({ ...held, edit: { voice: 'deep', render: 'skipped' } }));
});
test('a chosen voice is never dropped quietly', () => {
  const ok = { mode: 'post', items: 1, collab: '' }, e = { voice: 'robot' };
  assert.equal(voiceOf({ voice: 'off' }), null); assert.equal(voiceStop({}, { ...ok, mode: 'story' }), null); assert.equal(voiceStop(e, ok), null);
  assert.equal(voiceStop(e, { ...ok, mode: 'story' }), 'blink'); assert.equal(voiceStop(e, { ...ok, items: 2 }), 'one'); assert.equal(voiceStop(e, { ...ok, collab: '@riya' }), 'collab');
  const s = read('../src/screens/Studio.tsx'); assert.match(s, /if \(stop\) return show\(stopText\(stop\)/); assert.match(s, /v\.voice \? \{ voice: v\.voice \}/);      // another file keeps the choice
  assert.match(s, /voice: voiceOf\(b\) \?\? v\.voice/); assert.match(s, /voiceOf\(vEdit\) \? \{ voice/);      // and so does a saved draft
});
test('strictly OFF', () => assert.match(read('../src/components/VoiceFx.tsx'), /voiceEffects === true/));

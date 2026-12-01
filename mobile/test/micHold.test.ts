import { test } from 'node:test';
import assert from 'node:assert/strict';
import { micHold } from '../src/lib/micHold.ts';
import { audioSession } from '../src/lib/audioSession.ts';

const mk = () => { const log: string[] = []; let go: any, gate: Promise<void> | null = null, fail = false;
  return { log, hold() { gate = new Promise(r => { go = r; }); }, go: () => go(), failNext() { fail = true; },
    m: micHold({ begin: async () => { log.push('begin'); if (gate) await gate; if (fail) { fail = false; throw new Error('no mic'); } }, end: async () => { log.push('end'); } }) }; };

test('taken and given back once', async () => { const s = mk(); assert.equal(await s.m.take(), true); s.m.release(); s.m.release(); s.m.leave(); assert.deepEqual(s.log, ['begin', 'end']); });
test('left while taking: given back, no recording', async () => { const s = mk(); s.hold(); const p = s.m.take(); s.m.leave(); s.go(); assert.equal(await p, false); assert.deepEqual(s.log, ['begin', 'end']); });
test('left while recording: given back', async () => { const s = mk(); await s.m.take(); s.m.leave(); assert.deepEqual(s.log, ['begin', 'end']); assert.equal(await s.m.take(), false); });
test('a second tap while taking or recording does not take it twice', async () => { const s = mk(); s.hold(); const a = s.m.take(); assert.equal(await s.m.take(), false); s.go(); await a; assert.equal(await s.m.take(), false); assert.deepEqual(s.log, ['begin']); });
test('failing to take it leaves nothing held and can be tried again', async () => { const s = mk(); s.failNext(); await assert.rejects(s.m.take()); s.m.release(); assert.equal(await s.m.take(), true); assert.deepEqual(s.log, ['begin', 'begin']); });
test('with the real audio session: sound plays again after leaving in the middle', async () => {
  let go: any; const gate = new Promise(r => { go = r; }); const modes: any[] = []; const a = audioSession(async m => { if (m.allowsRecording) await gate; modes.push(m); });
  const m = micHold({ begin: a.beginRecording, end: a.endRecording }); const p = m.take(); m.leave(); go(); await p; await new Promise(r => setImmediate(r));
  assert.equal(modes.at(-1).allowsRecording, false); assert.equal(await a.playback(), true);
});

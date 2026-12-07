import { test } from 'node:test';
import assert from 'node:assert/strict';
import { allowed, lengthProblem } from '../src/safetyDesk.ts';
import { DEFAULT, perDayProblem, toolRows } from '../src/studioTools.ts';

test('R132 safety: a locked rule never offers a looser action', () => {
  const r = { actions: ['block', 'block_alert', 'block_urgent', 'block_suspend'], locked: { csam: 'block_suspend', gambling: 'block_alert' } };
  assert.deepEqual(allowed(r, 'csam'), ['block_suspend']); assert.deepEqual(allowed(r, 'gambling'), ['block_alert', 'block_urgent', 'block_suspend']);
  assert.notEqual(lengthProblem('short', 10), null); assert.equal(lengthProblem('long enough now', 10), null);
});

test('R132 studio: saved values over the server defaults', () => {
  const t = toolRows({ export: { maxQuality: '1080p' } });
  assert.deepEqual(t.export, { ...DEFAULT, maxQuality: '1080p' }); assert.deepEqual(t.tts, DEFAULT);
  assert.equal(perDayProblem(20), null); assert.notEqual(perDayProblem(1.5), null); assert.notEqual(perDayProblem(1001), null);
});

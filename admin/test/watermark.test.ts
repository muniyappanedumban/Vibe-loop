import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { MARK, markParts, markProblem } from '../src/watermark.ts';
test('what can be saved', () => {
  assert.equal(markProblem(MARK), null); assert.equal(markProblem({ ...MARK, name: 'மை பிராண்ட்' }), null);
  for (const bad of [{ name: '' }, { name: 'x'.repeat(31) }, { name: 'hi 🙂' }, { place: 'admin' }, { placeText: '<b>' }, { from: '2026-02-02', to: '2026-02-01' }]) assert.ok(markProblem({ ...MARK, ...bad }), JSON.stringify(bad));
});
test('the preview says the parts in the server\'s order, and the settings are the server\'s', () => {
  assert.deepEqual(markParts({ ...MARK, date: 'date', place: 'admin', placeText: 'Chennai' }), ['@creator', 'LoopVib', '16 Dec 2026', 'Chennai']);
  const py = readFileSync(new URL('../../backend/app/entitlements.py', import.meta.url), 'utf8'); for (const k of Object.keys(MARK)) assert.ok(py.slice(py.indexOf('WATERMARK = {')).includes(`"${k}":`), k);
});

// The Avatars card (pages/AvatarDesk.tsx): values in their limits, the words of each state, and the next step of a workshop that isn't installed.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { KINDS, NOW, RIGHTS, VALUES, WAITS, filedWords, jobState, nextStep, rightsOf, size, sums, valueOf, waiting } from '../src/avatarDesk';
const py = (f: string) => readFileSync(new URL(`../../backend/app/${f}`, import.meta.url), 'utf8');

test('a value is a whole number inside its limits', () => {
  assert.deepEqual(valueOf('A day', '10', [1, 100]), { v: 10 }); for (const x of ['', ' ', '0', '101', '2.5', 'ten']) assert.match(valueOf('A day', x, [1, 100]).bad ?? '', /1 to 100/);
  const desk = py('studio_desk.py'); for (const [k] of VALUES) assert.ok(desk.includes(`"${k}": (`), k);
});
test('every state has words, and each reason to wait of the server has a sentence', () => {
  assert.deepEqual(['queued', 'running', 'failed', 'cancelled'].map(s => jobState({ status: s, look: null })[0]), ['Waiting', 'Being drawn', 'Did not work', 'Stopped']); assert.match(jobState({ status: 'done', look: 'checking' })[0], /eye/); assert.equal(jobState({ status: 'done', look: 'ok' })[0], 'Good');
  for (const w of py('people3d.py').match(/def why_waiting[\s\S]*?\n\n\n/)![0].matchAll(/(?:return|and) "(\w+)"|return "(\w+)" if/g)) assert.ok(WAITS[w[1] ?? w[2]], w[0]);
  assert.match(rightsOf(null)[0], /No rights record/); for (const s of py('rights.py').match(/STATUSES = \(([^)]+)\)/)![1].match(/\w+/g)!) assert.ok(RIGHTS[s], s); assert.equal(Object.keys(NOW).length, 3);
});
test('the kinds of the registry are those of the server', () => assert.deepEqual(KINDS.map(k => k[0]).sort(), py('rights.py').match(/\nTYPES = \(([^)]+)\)/)![1].match(/\w+/g)!.sort()));
test('the next step, in order', () => {
  const s = { installed: false, registered: false, ready: false, on: false, test: null }; assert.match(nextStep(s)!, /Not installed/); assert.match(nextStep({ ...s, registered: true })!, /not there/); assert.match(nextStep({ ...s, registered: true, installed: true })!, /test picture/); assert.match(nextStep({ ...s, registered: true, installed: true, ready: true })!, /switched on/); assert.match(nextStep({ ...s, registered: true, installed: true, test: { ok: true, looked: null, at: 1, device: 'cpu' } })!, /press Good/); assert.match(nextStep({ ...s, registered: true, installed: true, test: { ok: true, looked: false, at: 1, device: 'cpu' } })!, /Make the test/); assert.equal(nextStep({ ...s, on: true, registered: true, installed: true, ready: true }), null);
});
test('days are added up and what needs a look comes first', () => {
  const d = (n: number) => ({ day: `2026-12-0${n}`, kinds: { film: { size: [1, 0] as [number, number], black: [0, 2] as [number, number] } } });
  assert.deepEqual(sums([d(1), d(2)]), [{ kind: 'Films', key: 'black', fine: 0, look: 4 }, { kind: 'Films', key: 'size', fine: 2, look: 0 }]); assert.deepEqual(sums([]), []); assert.equal(size(0), '0 KB'); assert.equal(size(3 * 1048576), '3.0 MB');
});
test('a waiting test picture says its own reason, and what was filed is named', () => {
  const s = { waits: 'off', testWaits: 'memory', jobs: [{ do: 'test', status: 'queued' }] as any }; assert.equal(waiting(s), WAITS.memory); assert.equal(waiting({ ...s, jobs: [] }), WAITS.off); assert.equal(waiting({ ...s, waits: null, jobs: [] }), null);
  assert.equal(filedWords({ sound: 0, preset: 0, retired: 1 }), 'Records: 1 retired, no longer shipped.'); assert.match(filedWords({ sound: 0 }), /already/);
});
test('what the minutes cost comes from the price that was typed, and without one it is not known', async () => {
  const { costOf } = await import('../src/avatarDesk'); assert.equal(costOf(90, 4000), '₹60.00'); assert.equal(costOf(12, null), 'Not known'); assert.equal(costOf(12, 0), 'Not known'); assert.equal(costOf(0, 4000), '₹0.00'); assert.equal(costOf(0.1, 10), 'Under ₹0.01');
});

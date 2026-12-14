import test from 'node:test';
import assert from 'node:assert/strict';
import { include, keepChat, missed, nextDay, retime, shouldAuto, tick, validTime, withPlanReminder, without, type Slot } from '../src/lib/myDayRaji';

const P: Slot[] = [{ time: '06:00', text: 'Wake up', kind: 'wake' }, { time: '07:00', text: 'Walk', kind: 'walk' }, { time: '09:00', text: 'School run', kind: 'own', fixed: true }, { time: '20:00', text: 'Dinner', kind: 'meal' }];

test('times, days and edits', () => {
  assert.ok(validTime('23:59')); assert.ok(!validTime('24:00')); assert.ok(!validTime('7:00'));
  assert.equal(nextDay('2026-12-31'), '2027-01-01'); assert.equal(nextDay('2026-12-14'), '2026-12-15');
  assert.deepEqual(retime(P, 1, '21:00').map(s => s.text), ['Wake up', 'School run', 'Dinner', 'Walk']); assert.equal(retime(P, 1, 'soon'), P);
  assert.equal(without(P, 0).length, 3); assert.equal(tick(P, 1)[1].done, true); assert.equal(P[1].done, undefined);
  assert.equal(missed(P, '10:00'), 2); assert.equal(missed(tick(P, 1), '10:00'), 1);
});

test('only what the person chose is sent', () => {
  const off = include({ wake: '06:00', want: ['walk', 'spy'] }, P, '10:00', false);
  assert.deepEqual(off, { wake: '06:00', want: ['walk'], now: '10:00' });                 // plan not shared: no slots, no missed count
  const on = include({ sleep: 'late' }, P, '10:00', true);
  assert.equal(on.today?.length, 4); assert.equal(on.missed, 2); assert.deepEqual(on.fixed, [{ time: '09:00', text: 'School run' }]); assert.ok(!('sleep' in on));
  assert.ok(!JSON.stringify(on).includes('done'));
});

test('plan reminder, automatic plan and chat length', () => {
  const old = [{ id: 'x', kind: 'water' as const, text: 'w', times: ['10:00'], on: true }, { id: 'raji-plan', kind: 'own' as const, text: 'old', times: ['05:00'], date: '2026-12-14', on: true }];
  const l = withPlanReminder(old, P, '2026-12-15', 'Your plan');
  assert.equal(l.length, 2); assert.deepEqual(l[1], { id: 'raji-plan', kind: 'own', text: 'Your plan', times: ['06:00', '07:00', '09:00', '20:00'], date: '2026-12-15', on: true });
  assert.deepEqual(withPlanReminder(old, [], '2026-12-15', 'x').map(r => r.id), ['x']);
  assert.ok(shouldAuto('auto', false, 19)); assert.ok(!shouldAuto('auto', true, 19)); assert.ok(!shouldAuto('auto', false, 9)); assert.ok(!shouldAuto('ask', false, 19)); assert.ok(!shouldAuto(undefined, false, 19));
  assert.equal(keepChat(Array.from({ length: 50 }, (_, i) => ({ who: 'me' as const, text: String(i) }))).length, 40);
});

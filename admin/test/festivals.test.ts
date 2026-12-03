// C/30: the festival theme schedule's own rules (the server checks colours and times again).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { FESTIVALS, dayIST, festRow, showDay } from '../src/festivals.ts';

test('days are India days, and only real ones', () => {
  assert.equal(new Date(dayIST('2027-01-14')!).toISOString(), '2027-01-13T18:30:00.000Z'); assert.equal(showDay(dayIST('2027-01-14')!), '2027-01-14');
  for (const d of ['', '2027-02-30', '14-01-2027']) assert.equal(dayIST(d), null);
});
test('a new festival starts switched off, covers its last day, and never reuses a key', () => {
  const r = festRow('pongal', '2027-01-14', '2027-01-16', ['IN-SOUTH'], ['pongal-2027']); assert.ok(typeof r !== 'string');
  assert.equal(r.enabled, false); assert.equal(r.endAt - r.startAt, 3 * 86_400_000); assert.equal(showDay(r.endAt - 1), '2027-01-16'); assert.equal(r.key, 'pongal-2027-2');
  for (const f of FESTIVALS) assert.match((festRow(f[0], '2027-01-01', '2027-01-01', [], []) as any).key, /^[a-z0-9_-]{2,30}$/);
});
test('dates that cannot be used are refused in words', () => {
  assert.match(festRow('holi', '2027-03-05', '2027-03-01', [], []) as string, /before/); assert.match(festRow('holi', '', '', [], []) as string, /Choose/);
  assert.match(festRow('holi', '2027-01-01', '2027-03-15', [], []) as string, /60 days/); assert.equal(typeof festRow('holi', '2027-01-01', '2027-03-01', [], []), 'object');
});

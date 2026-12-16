import test from 'node:test';
import assert from 'node:assert/strict';
import { datesOn, indiaDay, meanSleep, monthGrid, sakaOf, sleptMinutes } from '../src/lib/myDayRest';
test('a night goes over midnight; nights without a note are left out of the mean', () => { assert.equal(sleptMinutes({ from: '23:00', to: '06:30' }), 450); assert.equal(sleptMinutes({ from: '01:00', to: '07:00' }), 360); assert.equal(meanSleep([null, { from: '23:00', to: '06:00' }, undefined, { from: '22:00', to: '06:00' }]), 450); assert.equal(meanSleep([]), null); });
test('a month starts on its own weekday, Monday first', () => { const g = monthGrid(2026, 11); assert.deepEqual(g[0], [null, 1, 2, 3, 4, 5, 6]); assert.equal(g.flat().filter(Boolean).length, 31); assert.equal(monthGrid(2028, 1).flat().filter(Boolean).length, 29); });
test('the national calendar on days fixed by law', () => {
  assert.deepEqual(sakaOf(2026, 2, 22), { day: 1, month: 0, year: 1948 }); assert.deepEqual(sakaOf(2028, 2, 21), { day: 1, month: 0, year: 1950 }); assert.deepEqual(sakaOf(1957, 2, 22), { day: 1, month: 0, year: 1879 });
  assert.deepEqual(sakaOf(2026, 0, 26), { day: 6, month: 10, year: 1947 }); assert.deepEqual(sakaOf(2026, 7, 15), { day: 24, month: 4, year: 1948 }); assert.deepEqual(sakaOf(2026, 11, 22), { day: 1, month: 9, year: 1948 }); assert.deepEqual(sakaOf(2026, 2, 21), { day: 30, month: 11, year: 1947 });
});
test('own dates come back each year, 29 February too', () => { const a = [{ id: '1', name: 'A', date: '2024-02-29', yearly: true }, { id: '2', name: 'B', date: '2026-12-14', yearly: false }];
  assert.equal(datesOn(a, '2026-02-28').length, 1); assert.equal(datesOn(a, '2028-02-28').length, 0); assert.equal(datesOn(a, '2028-02-29').length, 1); assert.equal(datesOn(a, '2027-12-14').length, 0); assert.equal(datesOn(a, '2023-02-28').length, 0); });
test('a moment late in the evening UTC is the next day in India', () => assert.deepEqual(indiaDay(Date.UTC(2026, 11, 31, 20)), { y: 2027, m: 0, d: 1 }));
test('Tamil months (Thirukanitha) start on the published days: Puthandu and Pongal', async () => {
  const { tamilOf } = await import('../src/lib/myDayRest'); const { SunPosition } = await import('astronomy-engine'); const f = (ms: number) => SunPosition(new Date(ms)).elon;
  assert.deepEqual(tamilOf(2026, 3, 14, f), { day: 1, month: 0 }); assert.deepEqual(tamilOf(2026, 3, 13, f), { day: 30, month: 11 }); assert.deepEqual(tamilOf(2025, 3, 14, f), { day: 1, month: 0 });
  assert.deepEqual(tamilOf(2026, 0, 14, f), { day: 1, month: 9 }); assert.deepEqual(tamilOf(2027, 0, 15, f), { day: 1, month: 9 }); assert.deepEqual(tamilOf(2027, 0, 14, f), { day: 30, month: 8 });
});

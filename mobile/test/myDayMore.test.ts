import test from 'node:test';
import assert from 'node:assert/strict';
import { briefLines, curve, dayIn, energyPlan, growth, habitPart, inARow, inJar, jarPct, minutesOf, rupees, sortHead, yearDays } from '../src/lib/myDayMore';
const b = (s: string) => [...s].map(c => c === '1');
test('days in a row: today may still be open, one rest day in seven, two missed days end it', () => {
  assert.equal(inARow(b('111')), 3); assert.equal(inARow(b('1110')), 3); assert.equal(inARow(b('1101')), 3); assert.equal(inARow(b('11001')), 1); assert.equal(inARow(b('110110111')), 5); assert.equal(inARow(b('000')), 0); assert.equal(inARow(b('0001')), 1); assert.equal(inARow([]), 0);
});
test('a habit can be a tick or a count', () => { assert.equal(habitPart(true, 8), 1); assert.equal(habitPart(4, 8), 0.5); assert.equal(habitPart(9, 8), 1); assert.equal(habitPart(undefined), 0); assert.equal(habitPart(false), 0); });
test('the year has all its days', () => { assert.deepEqual([yearDays('2026-12-16').days.length, yearDays('2026-12-16').come], [365, 350]); assert.equal(yearDays('2028-01-01').days.length, 366); assert.equal(yearDays('2028-01-01').come, 1); });
test('the friend only grows', () => { assert.deepEqual(growth(0), { stage: 0, next: 1, pct: 0 }); assert.equal(growth(5).stage, 2); assert.deepEqual(growth(500), { stage: 6, next: null, pct: 100 }); });
test('jars: whole rupees, never under zero', () => { assert.equal(rupees('₹1,500'), 1500); assert.equal(rupees('0'), null); assert.equal(rupees('-5'), null); assert.equal(rupees('12.5'), null); assert.equal(inJar({ moves: [{ at: 1, amount: 100 }, { at: 2, amount: -500 }, { at: 3, amount: 50 }] }), 50); assert.equal(jarPct(150, 100), 100); assert.equal(jarPct(5, 0), 0); });
test('words of a day', () => { const t = '2026-12-16'; assert.equal(dayIn('on Friday', t), '2026-12-18'); assert.equal(dayIn('wednesday', t), t); assert.equal(dayIn('tomorrow', t), '2026-12-17'); assert.equal(dayIn('5 January', t), '2027-01-05'); assert.equal(dayIn('18/12', t), '2026-12-18'); assert.equal(dayIn('31 February', t), null); assert.equal(dayIn('some day', t), null); });
test('empty my head sorts the owner’s own example', () => {
  const r = sortHead('Call the dentist, amma’s birthday is on Friday, an idea for a reel about street food, buy milk and rice, and tell Arjun I will be late.', '2026-12-16');
  assert.deepEqual(r.map(x => [x.kind, x.text]), [['todo', 'Call the dentist'], ['date', 'Amma’s birthday'], ['idea', 'A reel about street food'], ['shop', 'Milk'], ['shop', 'Rice'], ['message', 'I will be late']]); assert.equal(r[1].date, '2026-12-18'); assert.equal(r[5].to, 'Arjun');
});
test('a list of things to buy goes on; a task keeps its day; nothing is lost', () => {
  assert.deepEqual(sortHead('buy eggs, bread and jam, pay the rent tomorrow', '2026-12-16').map(x => [x.kind, x.text, x.date]), [['shop', 'Eggs', undefined], ['shop', 'Bread', undefined], ['shop', 'Jam', undefined], ['todo', 'Pay the rent tomorrow', '2026-12-17']]);
  assert.deepEqual(sortHead('அம்மாவை அழைக்கணும்', '2026-12-16'), [{ kind: 'todo', text: 'அம்மாவை அழைக்கணும்' }]); assert.deepEqual(sortHead('  ', '2026-12-16'), []);
});
test('hard work in the strong hours; what does not fit comes back', () => {
  const j = (id: string, hard: boolean, min: number) => ({ id, text: id, hard, min }); const r = energyPlan([j('mail', false, 30), j('report', true, 90)], 'morning');
  assert.deepEqual(r.slots.map(s => [s.time, s.text]), [['09:00', 'report'], ['13:30', 'mail']]); assert.deepEqual(energyPlan([j('big', true, 600)], 'evening').left.map(x => x.id), ['big']); assert.deepEqual(energyPlan([j('a', true, 30)], 'morning', 23 * 60).left.length, 1);
  assert.ok(curve('morning')[4] > curve('morning')[12]); assert.ok(curve('evening').every(x => x >= 0 && x <= 1)); assert.equal(minutesOf({ steps: [{ id: 'a', name: 'a', min: 4 }, { id: 'b', name: 'b', min: 6 }] }), 10);
});
test('the brief says only what is there', () => {
  const w = { morning: 'Good morning', day: 'Hello', evening: 'Good evening', plan: 'Your plan:', none: 'Nothing is planned today.', dates: 'Today:', slept: 'You slept {h} hours {m} minutes.' }; const none = { name: '', hour: 7, say: [], plan: [], dates: [], today: '2026-12-16', sleep: null };
  assert.deepEqual(briefLines(none, w), ['Good morning.', 'Nothing is planned today.']);
  assert.deepEqual(briefLines({ ...none, name: 'Riya', hour: 18, plan: [{ time: '19:00', text: 'Walk', kind: 'own' }, { time: '09:00', text: 'x', kind: 'own', done: true }], dates: [{ id: '1', name: 'Meera’s birthday', date: '2020-12-16', yearly: true }], sleep: 430 }, w), ['Good evening, Riya.', 'Your plan: 19:00, Walk.', 'Today: Meera’s birthday.', 'You slept 7 hours 10 minutes.']);
});

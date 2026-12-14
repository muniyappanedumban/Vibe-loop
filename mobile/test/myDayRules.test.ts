import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { addToBuy, fits, LIKES, plannedLeft, lowForDays, mealAt, parseDate, parseTime, planned, timeLabel, tipsFor, MAX_TIMES, type Reminder } from '../src/lib/myDayRules.ts';
const rd = (f: string) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');
test('a time is read the way it is written, and an unclear one is not guessed', () => {
  for (const [s, t] of [['8:30 pm', '20:30'], ['8 pm', '20:00'], ['8.30PM', '20:30'], ['20:30', '20:30'], ['12 am', '00:00'], ['12:15 pm', '12:15'], ['8 a.m.', '08:00'], ['0:05', '00:05']]) assert.equal(parseTime(s), t, s);
  for (const s of ['8', '', '25:00', '13 pm', '8:75', 'noon', '0 am']) assert.equal(parseTime(s), null, s);
  assert.equal(timeLabel('20:30'), '8:30 PM'); assert.equal(timeLabel('00:00'), '12 AM');
});
test('a date is day first and must exist', () => { assert.equal(parseDate('20/12/2026'), '2026-12-20'); assert.equal(parseDate('1-2-27'), '2027-02-01'); assert.equal(parseDate('31/2/2027'), null); assert.equal(parseDate('12/20/2026'), null); });
test('reminders: off and past ones never ring, a double time rings once, and the phone is never overfilled', () => {
  const r = (x: Partial<Reminder>): Reminder => ({ id: 'a', kind: 'medicine', text: 'x', times: ['08:00'], on: true, ...x }), now = new Date(2026, 11, 14, 12).getTime();
  assert.equal(planned([r({ on: false })], now).length, 0); assert.equal(planned([r({ times: ['08:00', '08:00'] })], now).length, 1);
  assert.equal(planned([r({ date: '2026-12-14' })], now).length, 0); assert.equal(planned([r({ date: '2026-12-15' })], now)[0].date, new Date(2026, 11, 15, 8).getTime());
  const many = Array.from({ length: 60 }, (_, i) => r({ id: `r${i}` })); assert.equal(planned(many, now).length, MAX_TIMES);
  assert.ok(!('text' in planned([r({})], now)[0]));      // what it is for never reaches the notice
});
test('low for many days: three in a row or four of seven; a few empty days say nothing', () => {
  assert.ok(lowForDays([null, null, null, null, 2, 1, 2])); assert.ok(lowForDays([1, 2, 4, 2, 1, 4, 5])); assert.ok(!lowForDays([null, null, null, null, null, 1, 1])); assert.ok(!lowForDays([1, 1, 4, 3, 3, 4, 5])); assert.ok(!lowForDays([]));
});
test('two tips at most, the "not yet" ones first', () => { assert.deepEqual(tipsFor({ sleep: 1, water: 0, move: 0, food: 0 }), ['water', 'move']); assert.deepEqual(tipsFor({ sleep: 2 }), []); });
test('food: the meal of the hour, and nothing to buy twice', () => {
  assert.deepEqual([8, 13, 17, 21].map(mealAt), ['breakfast', 'lunch', 'snack', 'dinner']);
  let n = 0; const l = addToBuy([{ id: 'x', text: 'Rice', got: false }, { id: 'y', text: 'dal', got: true }], 'rice, dal,, Milk, milk', () => `n${n++}`); assert.deepEqual(l.map(b => b.text), ['Rice', 'dal', 'dal', 'Milk']);
});
// The meal plan reads the whole recipe list: a fixed address, so nothing about the person is in it.
test('nothing of it is sent: the only server calls are the switches, the count of one use and the whole recipe list', () => {
  for (const f of ['src/screens/MyDayCare.tsx', 'src/screens/MyDayFood.tsx', 'src/lib/myDayReminders.ts', 'src/lib/myDayRules.ts']) assert.doesNotMatch(rd(f).replace(/^import .*$/gm, '').replace(/\buseGet<[^(]*>\('\/myday\/recipes'\)/, ''), /\bcall\(\s*'(GET|POST|PUT|PATCH|DELETE)'|fetch\(|useGet/, f);
  const c = rd('src/components/MyDayPart.tsx'); assert.deepEqual(c.match(/\bcall\([^)]*\)/g), ["call('POST', `/myday/use/${part}`)"]);
  assert.match(rd('src/lib/myDayReminders.ts'), /body: body\(r\.kind\)/); assert.doesNotMatch(rd('src/lib/myDayReminders.ts'), /\.text/);
});
test('recipe ideas fit what the person eats', () => {
  const got = (l: any) => LIKES.filter(d => fits(d, l));
  assert.deepEqual(got('veg'), ['veg', 'jain']); assert.deepEqual(got('egg'), ['veg', 'egg', 'jain']); assert.deepEqual(got('jain'), ['jain']); assert.deepEqual(got('nonveg'), [...LIKES]);
});
test('a planned dish is offered until it is noted for that meal', () => {
  assert.equal(plannedLeft({ lunch: 'Curd rice' }, 'lunch', []), 'Curd rice'); assert.equal(plannedLeft({ lunch: 'Curd rice' }, 'dinner', []), null); assert.equal(plannedLeft(undefined, 'lunch', []), null);
  assert.equal(plannedLeft({ lunch: 'Curd rice' }, 'lunch', [{ meal: 'lunch', text: 'curd rice ' }]), null); assert.equal(plannedLeft({ lunch: 'Curd rice' }, 'lunch', [{ meal: 'dinner', text: 'Curd rice' }]), 'Curd rice');
});

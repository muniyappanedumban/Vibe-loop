import { test } from 'node:test';
import assert from 'node:assert/strict';
import { actsIn, listLine, whenIn } from '../src/lib/chatActs.ts';
const now = new Date(2026, 11, 16, 12).getTime(); const at = (...x: [number, number, number, number?, number?]) => new Date(...(x as [number, number])).getTime(); const kinds = (t: string) => actsIn(t, now).map(a => a.kind).join(); const when = (t: string) => whenIn(t, now)?.at ?? null;
test('days and hours in plain words', () => {
  assert.equal(when('see you tomorrow at 6 pm'), at(2026, 11, 17, 18)); assert.equal(when('by Friday'), at(2026, 11, 18, 9)); assert.equal(when('on wednesday'), at(2026, 11, 23, 9)); assert.equal(when('tonight'), at(2026, 11, 16, 20)); assert.equal(when('3 Jan'), at(2027, 0, 3, 9)); assert.equal(when('05/01/27 10:30'), at(2027, 0, 5, 10, 30)); assert.equal(when('at 9 am'), at(2026, 11, 17, 9));
  for (const x of ['31 feb', 'hello', '45/13/2026', 'may I come', '13 pm', 'the sun is up', 'I sat there']) assert.equal(when(x), null, x);
});
test('a message becomes cards only for clear things', () => {
  assert.deepEqual(actsIn('My flight tomorrow is 6E 6214, can you pick me up?', now).map(a => [a.kind, a.text]), [['flight', '6E 6214'], ['date', 'tomorrow']]); assert.equal(actsIn('call me on 98401 23456', now)[0].number, '+919840123456');
  assert.equal(kinds('Plot 12, Gandhi Street, Anna Nagar, Chennai 600040'), 'address'); assert.equal(actsIn('you owe me Rs. 1,250', now)[0].amount, 1250);
  for (const x of ['hi', 'order 123456', 'I have 12 AI ideas', 'yesterday was fun', 'code 600040', '']) assert.equal(kinds(x), '', x);
});
test('a line of a list finds its person and its day', () => {
  const p = [{ id: 'a', name: 'Arjun Rao' }, { id: 'm', name: 'Meera' }, { id: 'me', name: 'Riya' }];
  assert.deepEqual(listLine('Power bank, for Arjun, by Friday', p, 'me', now), { title: 'Power bank', who: 'a', dueAt: at(2026, 11, 18, 9), asks: null }); assert.deepEqual(listLine('book the stay for me tomorrow at 5 pm', p, 'me', now), { title: 'book the stay', who: 'me', dueAt: at(2026, 11, 17, 17), asks: null });
  assert.equal(listLine('gift, for Kabir', p, 'me', now).asks, 'Kabir'); assert.equal(listLine('Sweets for two people', p, 'me', now).title, 'Sweets for two people'); assert.equal(listLine('x, for Arjun', [...p, { id: 'b', name: 'Arjun K' }], 'me', now).asks, 'Arjun');
});

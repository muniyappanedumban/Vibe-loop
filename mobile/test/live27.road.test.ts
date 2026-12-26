import test from 'node:test';
import assert from 'node:assert/strict';
import { clockOf, hoursOf, onlineNow, plainLines, spotOf, stepsOf, withSteps } from '../src/lib/live27/roadReal';

const room = { members: [{ id: 'a', name: 'Asha', hue: 20 }] }, me = { name: 'P', hue: 200 }, m = (x: object) => ({ id: '1', from: 'a', kind: 'text', text: 'Hello', ...x }) as any;
test('only plain words that stay in the chat are taken', () => {
  assert.deepEqual(plainLines([m({}), m({ from: 'me', enc: {}, plain: 'Sealed words', text: 'x' })], room, me, 6), [{ name: 'Asha', hue: 20, text: 'Hello' }, { name: 'P', hue: 200, me: true, text: 'Sealed words' }]);
  for (const x of [{ deleted: true }, { expiresAt: 5 }, { sendAt: 5 }, { sealedOnce: true }, { failed: 'no' }, { kind: 'viewonce' }, { kind: 'snap' }, { text: '  ' }, { enc: {}, text: 'x' }, { from: 'gone' }]) assert.equal(plainLines([m(x)], room, me, 6).length, 0, JSON.stringify(x));
  for (const c of [{ vanish: {} }, { secretMode: {} }, { privateMode: {} }, { fadeSec: 60 }]) assert.equal(plainLines([m({})], { ...room, ...c }, me, 6).length, 0);
  assert.equal(plainLines([1, 2, 3].map(n => m({ text: String(n) })), room, me, 2)[0].text, '2');
});
test('online: only who lets it be seen', () => {
  const f = [{ id: '1', name: 'A', lastSeen: 1000 }, { id: '2', name: 'B', lastSeen: null }, { id: '3', name: 'C', lastSeen: 1000 }];
  assert.deepEqual(onlineNow(f, {}, 60_000).map(x => x.id), ['1', '3']); assert.deepEqual(onlineNow(f, { 1: { online: false }, 2: { online: true } }, 60_000).map(x => x.id), ['3']); assert.equal(onlineNow(f, {}, 200_000).length, 0);
});
test('free hours and the steps of the evening', () => {
  assert.deepEqual(hoursOf('1080-1440'), { start: 1080, end: 1440 }); for (const x of ['1080-1090', '900-1200', '1080-1600', '1081-1440', 'x', null]) assert.equal(hoursOf(x), null);
  assert.deepEqual(stepsOf('dinner:1140,film:1200,x:3,ride:9999'), [{ what: 'dinner', at: 1140 }, { what: 'film', at: 1200 }]); assert.deepEqual(stepsOf('none'), []); assert.equal(clockOf(1530), '1:30');
  const w = (x: string) => ({ dinner: 'Dinner', film: 'Film', ride: 'Ride home' } as any)[x];
  assert.deepEqual(withSteps([{ id: 'a', text: 'Dinner 18:00' }, { id: 'b', text: 'Dinner table for six' }], [{ what: 'dinner', at: 1140 }], w), [{ text: 'Dinner 19:00' }, { id: 'b', text: 'Dinner table for six' }]);
});
test('a finger on the glass', () => { assert.deepEqual(spotOf('0.5,0.25,1'), { x: 0.5, y: 0.25, on: true }); for (const x of ['2,0,1', 'a,b,1', '1,1', '']) assert.equal(spotOf(x), null); });

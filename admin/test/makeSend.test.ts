import test from 'node:test'; import assert from 'node:assert/strict';
import { bodyOf, EMPTY, firstTo, limitOf, may, problem, toEveryone, type Make, type Place } from '../src/makeSend.ts';
const pic = { url: '/media/a.jpg', kind: 'image' }; const P = (id: string, on = true, ready = true): Place => ({ id, name: id, on, ready });

test('what is missing is said in plain words', () => {
  const f = { ...EMPTY, title: 'Pongal shop' }; assert.equal(problem(f), '');
  for (const bad of [{ title: ' ' }, { kind: 'video' }, { kind: 'picture' }, { kind: 'moving', media: [pic] }, { label: 'See' }, { label: 'See', link: 'http://x.in' }, { to: [] }, { surfaces: [] }, { pins: '63670' }, { start: '2026-12-20T10:00', end: '2026-12-19T10:00' }, { from: '9', till: '9' }, { perDay: '0' }, { to: ['glow'], every: 'day', times: '61' }]) assert.notEqual(problem({ ...f, ...bad }), '', JSON.stringify(bad));
});
test('the form becomes an ordinary promotion', () => {
  const b = bodyOf({ ...EMPTY, kind: 'moving', title: ' Pongal ', media: [pic, pic], label: 'Open', link: 'vibeloop://open/shop', people: 'buyers', states: ['TN'], days: [5, 0], from: '9', till: '21', start: '2027-01-10T09:00' }, 'b1');
  assert.equal(b.format, 'carousel'); assert.equal(b.media, null); assert.equal(b.style.frames?.length, 2); assert.deepEqual(b.cta, { label: 'Open', deepLink: 'vibeloop://open/shop' });
  assert.deepEqual(b.segment, { people: 'buyers', days: [0, 5], hours: [9, 21] }); assert.deepEqual(b.zone, { strict: true, states: ['TN'], districts: [], pins: [] }); assert.equal(b.startAt, Date.UTC(2027, 0, 10, 3, 30)); assert.equal(b.endAt, null);
  const all = bodyOf({ ...EMPTY, title: 'x', every: 'week' }, 'b1'); assert.equal(all.zone.strict, false); assert.equal(all.style.repeat, null);      // what is only shown isn't sent again
  assert.deepEqual(bodyOf({ ...EMPTY, title: 'x', to: ['notice'], every: 'week', times: '4' }, 'b1').style.repeat, { every: 'week', times: 4 });
});
test('a place that is off or not ready is never chosen for you; roles limit', () => {
  assert.deepEqual(firstTo('poster', [P('glow'), P('hoods', false)]), ['glow']); assert.deepEqual(firstTo('notice', [P('notice', true, false)]), []); assert.deepEqual(firstTo('banner', [P('shown')]), ['shown']);
  const m = (roles: string[]) => ({ mine: { roles, areas: [] } }) as unknown as Make; assert.ok(may(m([]), 'sender')); assert.ok(!may(m(['writer']), 'sender'));
  assert.ok(toEveryone(EMPTY)); assert.ok(!toEveryone({ ...EMPTY, states: ['TN'] }));
});
test('a limit is a number from 1 to 100; an empty box takes it away again', () => {
  assert.deepEqual(['', ' ', '1', '100', '0', '101', 'null', '2.5'].map(limitOf), [null, null, 1, 100, undefined, undefined, undefined, undefined]);
});

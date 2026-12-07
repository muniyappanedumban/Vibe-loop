// Official meetings on the phone (features.meetingPages)
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { canJoin, handles, istDay, istTime, link, over, soon, started } from '../src/lib/meetings';
import { sectionOn } from '../src/lib/sectionSwitches';
const M = 60_000, m = (x: object = {}): any => ({ status: 'confirmed', myResponse: 'accepted', startsAt: 100 * M, durationMin: 30, ...x });
test('a typed date and time is India time; an impossible one is refused', () => {
  assert.equal(istTime('25-12-2026', '15:30'), Date.UTC(2026, 11, 25, 10, 0)); assert.equal(istDay(Date.UTC(2026, 11, 25, 20, 0)), '26-12-2026');
  for (const [d, t] of [['31-02-2027', '10:00'], ['25-12-2026', '24:00'], ['25-13-2026', '10:00'], ['2026-12-25', '10:00'], ['', '']]) assert.equal(istTime(d, t), null, `${d} ${t}`);
});
test('joining is open from 15 minutes before the start to the end', () => {
  assert.ok(!canJoin(m(), 84 * M)); assert.ok(canJoin(m(), 85 * M)); assert.ok(canJoin(m(), 130 * M)); assert.ok(!canJoin(m(), 131 * M));
  assert.ok(!canJoin(m({ myResponse: 'declined' }), 100 * M)); assert.ok(!canJoin(m({ status: 'cancelled' }), 100 * M)); assert.ok(!started(m({ status: 'cancelled' }), 200 * M));
  assert.ok(!over(m(), 130 * M)); assert.ok(over(m(), 131 * M)); assert.ok(!soon(4 * M, 0)); assert.ok(soon(5 * M, 0));
});
test('only an https address opens; usernames are read once each', () => {
  assert.equal(link(' https://meet.example.com/a '), 'https://meet.example.com/a'); for (const x of ['http://a.com', 'javascript:alert(1)', 'tel:100', 'Room 4', 'https://a.com b']) assert.equal(link(x), null, x);
  assert.deepEqual(handles('@riya, arjun  riya'), ['riya', 'arjun']);
});
test('closed unless the admin turned it on', () => { for (const r of ['MeetingNew', 'MeetingView']) { assert.equal(sectionOn(r, undefined), false); assert.equal(sectionOn(r, {}), false); assert.equal(sectionOn(r, { meetingPages: true }), true); } });

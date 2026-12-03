// A Hood's events (audit A HD2, features.hoodPlus)
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { eventBody } from '../src/chat/hoodEvents';
import { sectionOn } from '../src/lib/sectionSwitches';
const now = Date.UTC(2026, 11, 3), f = { title: ' Diwali meet ', day: '25-12-2026', time: '18:30', hours: '', place: ' ', about: '' };
test('what the form sends: India time, an end only when a length is given', () => {
  const at = Date.UTC(2026, 11, 25, 13, 0);
  assert.deepEqual(eventBody(f, now), { title: 'Diwali meet', at, about: '' });
  assert.deepEqual(eventBody({ ...f, hours: '2', place: 'Park' }, now), { title: 'Diwali meet', at, endAt: at + 7_200_000, place: 'Park', about: '' });
});
test('what is wrong is named', () => {
  assert.equal(eventBody({ ...f, title: 'ab' }, now), 'title'); for (const day of ['01-12-2026', '25-12-2028', '31-02-2027', '']) assert.equal(eventBody({ ...f, day }, now), 'time', day);
  for (const hours of ['0', '169', '1.5', 'x']) assert.equal(eventBody({ ...f, hours }, now), 'hours', hours);
});
test('closed unless the admin turned it on', () => { assert.equal(sectionOn('HoodEvents', {}), false); assert.equal(sectionOn('HoodEvents', undefined), false); assert.equal(sectionOn('HoodEvents', { hoodPlus: true }), true); });

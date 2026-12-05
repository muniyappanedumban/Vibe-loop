import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { NEW_FORMATS, formatOn, ctaFor, eventProblem, bannerProblem, formatLabel } from '../src/adFormats.ts';
const apiSrc = readFileSync(new URL('../src/api.ts', import.meta.url), 'utf8');   // api.ts imports browser modules; read its lists as text
const list = (name: string) => new RegExp(`export const ${name} = \\[([^\\]]*)\\]`).exec(apiSrc)![1].match(/'([^']+)'/g)!.map(s => s.slice(1, -1));
const FORMATS = list('FORMATS'), CTAS = list('CTAS');

test('the web offers every server format, and the new ones are the server OFF_UNTIL_ON list', () => {
  const cr = readFileSync(new URL('../../backend/app/routes_ad_creatives.py', import.meta.url), 'utf8');
  const server = /^FORMATS = \(([^)]*)\)/m.exec(cr)![1].match(/"([a-z_]+)"/g)!.map(s => s.slice(1, -1));
  assert.deepEqual([...FORMATS], server);
  const ps = readFileSync(new URL('../../backend/app/promo_settings.py', import.meta.url), 'utf8');
  assert.deepEqual(/OFF_UNTIL_ON = \(([^)]*)\)/.exec(ps)![1].match(/"([a-z_]+)"/g)!.map(s => s.slice(1, -1)), [...NEW_FORMATS]);
  assert.ok(CTAS.includes('Join group'));
  assert.equal(formatLabel('banner_ad'), 'Banner'); assert.equal(formatLabel('carousel'), 'Carousel');
});

test('new formats are OFF until switched on; older ones stay ON unless switched off', () => {
  for (const f of NEW_FORMATS) { assert.equal(formatOn({}, f), false); assert.equal(formatOn(null, f), false); assert.equal(formatOn({ [f]: true }, f), true); }
  assert.equal(formatOn({}, 'image'), true); assert.equal(formatOn({ image: false }, 'image'), false);
});

test('buttons: group invites always Join group, click-to-chat always Message us, neither leaks to other formats', () => {
  assert.equal(ctaFor('group_invite', 'Shop now'), 'Join group');
  assert.equal(ctaFor('click_to_chat', 'Shop now'), 'Message us');
  assert.equal(ctaFor('event', 'Join group'), 'Learn more'); assert.equal(ctaFor('image', 'Message us'), 'Learn more');
  assert.equal(ctaFor('event', 'Book now'), 'Book now');
  assert.equal(ctaFor('job_ad', 'Shop now'), 'See the job'); assert.equal(ctaFor('image', 'See the job'), 'Learn more');   // gap L331
});

test('event and banner checks match the server', () => {
  const now = 1_800_000_000_000, D = 86_400_000;
  assert.equal(eventProblem({ name: 'Dosa fest', place: 'Dharmapuri', startAt: now + D }, now), null);
  assert.match(eventProblem({ name: 'Do', place: 'Dharmapuri', startAt: now + D }, now)!, /name/);
  assert.match(eventProblem({ name: 'Dosa fest', place: '', startAt: now + D }, now)!, /where/);
  assert.match(eventProblem({ name: 'Dosa fest', place: 'Online', startAt: now - 1 }, now)!, /12 months/);
  assert.match(eventProblem({ name: 'Dosa fest', place: 'Online', startAt: now + 366 * D }, now)!, /12 months/);
  assert.equal(bannerProblem('Hot dosa, 7–10 am', ''), null);
  assert.ok(bannerProblem('x'.repeat(41), '')); assert.ok(bannerProblem('x', '')); assert.ok(bannerProblem('ok line', 'y'.repeat(91)));
});

test("R169: the owner's campaign status names; an approved campaign that hasn't started is Scheduled", async () => {
  const src = readFileSync(new URL('../src/ui.tsx', import.meta.url), 'utf8');
  for (const w of ['Draft', 'Under review', 'Approved', 'Scheduled', 'Active', 'Paused', 'Rejected', 'Completed', 'Suspended', 'Cancelled']) assert.ok(src.includes(`'${w}'`), w);
  const statusOf = (c: { status: string; startAt?: number | null }, now: number) => c.status === 'approved' && c.startAt != null && c.startAt > now ? 'scheduled' : c.status;
  assert.ok(/export const statusOf = \(c: \{ status: string; startAt\?: number \| null \}, now = Date\.now\(\)\) => c\.status === 'approved' && c\.startAt != null && c\.startAt > now \? 'scheduled' : c\.status;/.test(src));
  assert.equal(statusOf({ status: 'approved', startAt: 2 }, 1), 'scheduled'); assert.equal(statusOf({ status: 'approved', startAt: 1 }, 2), 'approved');
});

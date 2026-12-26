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
import { filmOf, globeOf, heading, seatOf, wayTime } from '../src/lib/live27/roadReal';
import { sun } from '../src/engines/astro';
const kochi = { name: 'Fort Kochi', lat: 9.96, lng: 76.24, kind: 'beach' }, trip = { title: 'Kerala', starts: '2027-01-31', days: [{ label: 'Day 1', items: [{ title: 'Sea', place: kochi }, { title: 'Tea', place: null }] }, { label: 'Day 2', items: [{ title: 'Walk', place: null }] }, { label: 'Day 3', items: [] }] };
test('a trip on the globe: only stops with a place', () => { assert.deepEqual(globeOf([trip, { ...trip, days: [trip.days[1]] }], x => x), [{ title: 'Kerala', when: '2027-01-31', stops: [{ name: 'Fort Kochi', lat: 9.96, lng: 76.24 }] }]); });
test('a trip as a film: days with stops, their own dates', () => { const f = filmOf(trip, x => x)!; assert.deepEqual(f.days.map(d => [d.label, d.date, d.land, d.stops.length]), [['Day 1', '2027-01-31', 'sea', 2], ['Day 2', '2027-02-01', '', 1]]); assert.equal(filmOf({ ...trip, days: [] }, x => x), null); });
test('the golden seat: going north in the evening the sun is on the left, going south on the right, at midday on neither', () => {
  const a = { name: 'Chennai', lat: 13, lng: 80.2 }, b = { name: 'Delhi', lat: 28.6, lng: 77.1 }, eve = Date.parse('2027-01-10T16:00:00+05:30'), noon = Date.parse('2027-01-10T11:30:00+05:30');
  assert.ok(Math.abs(heading({ lat: 0, lng: 0 }, { lat: 0, lng: 9 }) - 90) < 1e-6); assert.equal(seatOf(a, b, eve, 160, sun)!.side, 'left'); assert.equal(seatOf(b, a, eve, 160, sun)!.side, 'right'); assert.equal(seatOf(a, b, noon, 60, sun)!.side, ''); assert.equal(seatOf(a, a, eve, 160, sun), null);
  assert.equal(seatOf(a, b, eve, 160, sun)!.path[0].m, 960);
});
test('day, hour and length', () => { assert.deepEqual(wayTime('2027-01-10', '16:00', '2:40'), { start: Date.parse('2027-01-10T10:30:00Z'), mins: 160 }); for (const x of [[null, '16:00', '2'], ['2027-01-10', '25:00', '2'], ['2027-01-10', '16:00', ''], ['2027-01-10', '16:00', '0']] as const) assert.equal(wayTime(...x), null); });
import { brightWays, findCode, headingOf, hudOf, loadOf, metresTo, nearLine, rideOf, togetherOf } from '../src/lib/live27/roadReal';
/** The other way round from decodeLine: a line of points for a way. */
const enc = (p: number[][]) => { let a = 0, b = 0; const one = (v: number) => { let n = v < 0 ? ~(v << 1) : v << 1, s = ''; while (n >= 32) { s += String.fromCharCode((32 | (n & 31)) + 63); n >>= 5; } return s + String.fromCharCode(n + 63); }; return p.map(q => { const y = Math.round(q[0] * 1e6), x = Math.round(q[1] * 1e6), s = one(y - a) + one(x - b); a = y; b = x; return s; }).join(''); };
const st = (text: string, turn: any, m: number, at: number) => ({ text, turn, m, at, s: 0, toll: false }), way = { km: 2.2, min: 10, toll: false, ferry: false, highway: false, line: enc([[12, 78], [12.01, 78], [12.01, 78.01]]), steps: [st('Go north', 'start', 1100, 0), st('Turn right', 'right', 1080, 1), st('You are there', 'end', 0, 2)] };
test('the ride home: known minutes, else a rough way, else nothing', () => { const to = { name: 'Home', lat: 12.01, lng: 78 }; assert.deepEqual(rideOf({ to, live: null }, 14), { to: 'Home', mins: 14, km: -1 }); assert.equal(rideOf({ to, live: { lat: 12, lng: 78 } }, null)!.km, 1.4); assert.equal(rideOf({ to, live: null }, null), null); });
test('two phones, one code; metres and direction', () => { assert.equal(findCode('b', 'a'), findCode('a', 'b')); const m = metresTo({ lat: 12, lng: 78 }, { lat: 12.01, lng: 78 }); assert.ok(m > 1100 && m < 1120); assert.equal(headingOf({ lat: 12, lng: 78 }, { lat: 12, lng: 78.01 }), 90); });
test('bags and people: the smallest ride that takes them', () => {
  const v = (bag: number, suitcase: number, parcel: number, p = 1) => loadOf({ bag, suitcase, parcel }, p).v; assert.equal(v(1, 0, 1), 0); assert.equal(v(0, 1, 0), 1); assert.equal(v(1, 0, 0, 2), 1); assert.equal(v(0, 0, 0, 4), 2); assert.equal(v(0, 5, 0), 2); assert.equal(v(0, 7, 0), -1); assert.equal(loadOf({ bag: 0, suitcase: 7, parcel: 0 }, 1).kg, 140);
});
test('broken lights belong to a way only when they are beside it', () => {
  const other = { ...way, min: 12, line: enc([[12, 78], [12, 78.01], [12.01, 78.01]]) }, dark = [{ lat: 12.005, lng: 78.0002, state: 'open' }, { lat: 12.005, lng: 78.005, state: 'open' }, { state: 'open' }], d = brightWays([way, other], dark, 'Home')!;
  assert.deepEqual(d.ways.map(w => w.dark.length), [1, 0]); assert.equal(d.best, 1); assert.ok(d.ways.every(w => w.line.every(q => q[0] >= 0 && q[0] <= 1 && q[1] >= 0 && q[1] <= 1))); assert.ok(d.ways[0].line[0][1] > d.ways[0].line[2][1]); assert.equal(brightWays([{ ...way, line: '' }], [], 'x'), null);
});
test('the next turn follows the place, and without a place the chosen one', () => {
  const a = hudOf(way, { lat: 12.005, lng: 78 }, 1, 'Home')!; assert.equal(a.text, 'Turn right'); assert.ok(a.m > 540 && a.m < 570); assert.equal(a.then, 'You are there'); assert.equal(a.live, true);
  const late = { lat: 12.01, lng: 78.005 }, b = hudOf(way, late, 1, 'Home')!; assert.equal(b.text, 'You are there'); assert.ok(b.m > 500 && b.m < 570); const c = hudOf(way, null, 1, 'Home')!; assert.deepEqual([c.text, c.m, c.live, c.min], ['Turn right', 1100, false, 10]); assert.equal(hudOf(way, null, 9, 'Home')!.text, 'You are there'); assert.ok(nearLine([{ lat: 12, lng: 78 }, { lat: 12.01, lng: 78 }], { lat: 12, lng: 78.01 }).m > 1000);
  const old = hudOf(way, late, 1, 'Home', false)!; assert.deepEqual([old.text, old.m, old.live], [b.text, b.m, false]);      // a reading that failed: the last turn stays, and it says the place isn't known
});
test('the minutes that are left follow the metres, not the number of points', () => {
  const near = Array.from({ length: 21 }, (_, i) => [12 + i * 0.00001, 78]), w = { ...way, min: 30, line: enc([...near, [12.1, 78]]), steps: [st('Go', 'start', 1, 0), st('There', 'end', 0, 21)] }; assert.ok(hudOf(w, { lat: 12.0002, lng: 78 }, 1, 'x')!.min >= 29); assert.ok(Math.abs(hudOf(w, { lat: 12.05, lng: 78 }, 1, 'x')!.min - 15) <= 1);
});
test('ways that run together: the share is counted by length', () => {
  const p = { tripId: 't1', name: 'Meera', km: 9, leaveAt: 5 }, d = togetherOf([{ ...p, way: { line: [[12, 78], [12.1, 78], [12.4, 78]], a: 1, b: 2 } }, { ...p, tripId: 't2' }], 'A', 'B', x => String(x))!; assert.equal(d.ways.length, 1); assert.equal(d.ways[0].pct, 75); assert.equal(togetherOf([p], 'A', 'B', String), null);
});
import { readFileSync } from 'node:fs';
import { tableSpeaker } from '../src/chat/speakerRule';
import { FITS } from '../src/handy/lib/core';
const file = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
test('a message sent hidden stays hidden until it is opened here; my own words are mine', () => {
  const c = { members: [{ id: 'u2', name: 'Asha', hue: 20 }] }, me = { name: 'P', hue: 1 }, L = [{ id: 'a', from: 'u2', kind: 'text', text: 'Secret', effect: 'foggy' }, { id: 'b', from: 'me', kind: 'text', text: 'Mine', effect: 'foggy' }, { id: 'c', from: 'u2', kind: 'text', text: 'Party', effect: 'confetti' }];
  assert.deepEqual(plainLines(L, c, me, 9).map(x => x.text), ['Mine', 'Party']); assert.equal(plainLines(L, c, me, 9, id => id === 'a').length, 3);
});
test('round table: I am heard too, and nobody is said only when it is sure', () => {
  assert.deepEqual(tableSpeaker([['u2', 0.01]], 'me', 0.4, false), { by: 'me', sure: true }); assert.deepEqual(tableSpeaker([], 'me', 0.4, true), { by: null, sure: true }); assert.deepEqual(tableSpeaker([], 'me', null, false), { by: null, sure: false }); assert.equal(tableSpeaker([['u2', 0.6]], 'me', 0.4, false).by, 'u2');
});
test('the pictures use the limits and the rain rule of Handy', () => {
  assert.equal(loadOf({ bag: 0, suitcase: 0, parcel: 2 }, 1).most, FITS.Bike[0]); assert.match(file('src/handy/lib/shop.ts'), /const L: any = FITS/); const k = /\{ ?Dry: ?1, ?'Light rain': ?([\d.]+), ?'Heavy rain': ?([\d.]+), ?'Water on the road': ?([\d.]+)/, n = (p: string) => k.exec(file(p))!.slice(1).map(Number); assert.deepEqual(n('../backend/app/assets/live/g_road.js'), n('src/handy/lib/shop.ts'));
});
test('doors: the invitation stands by the message box, an old way is never shown under a new place, a hold follows the friend', () => {
  const c = file('src/chat/screens/Chats.tsx'), r = file('src/components/engines/live27/roadRide.tsx'), t = file('src/components/engines/live27/roadChat.tsx'); assert.ok(c.indexOf('<TouchInvite') > c.lastIndexOf('</ScrollView>', c.indexOf('<BoardBar')) && c.indexOf('<TouchInvite') < c.indexOf('<BoardBar'));
  assert.match(r, /const clear = \(\) => \{ n\.current\+\+; setBusy\(false\)/); assert.match(t, /if \(mine && at && !covered\) tell/);
});

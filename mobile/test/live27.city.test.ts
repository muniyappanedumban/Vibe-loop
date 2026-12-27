import test from 'node:test';
import assert from 'node:assert/strict';
import { ageOf, asksLock, asSaid, laterOf, laterWait, withAge, reached, remembered, sayAt, due, forPicture, heart, isMine, keyFor, lineOf, minsOf, minuteChoices, partOf, pickFriend, showOf, stateOf, BEAT_MS, AGAIN_MS, type Walk } from '../src/lib/live27/cityReal';
const w = (x: Partial<Walk> = {}): Walk => ({ id: 'a:1', mine: true, clock: true, needs: false, lock: false, secs: 15, proof: false, fine: false, leftMs: 600_000, hold: true, n: 1, askMs: null, restMs: 0, told: null, heard: null, place: true, there: false, friends: [], ...x });
test('a line of the window: only figures, whole points, not too many', () => {
  assert.deepEqual(lineOf('000999'), [[0, 1]]); assert.equal(lineOf('0009990005')?.length ?? 0, 0);
  for (const x of ['', '12345', 'abcdef', 5, null, '0'.repeat(246)]) assert.equal(lineOf(x), null);
  const h = heart(); assert.equal(h.length, 2); assert.deepEqual(h[0].at(-1), h[1][0]); assert.ok(h.flat().every(p => p.every(v => v >= 0 && v <= 1)) && h.every(l => l.length <= 40));
});
test('how the walk stands: the server decides, and without a connection the phone claims nothing', () => {
  assert.equal(stateOf(null, false, true), 'before'); assert.equal(stateOf(w(), true, true), 'hold'); assert.equal(stateOf(w(), false, true), 'rest');
  assert.equal(stateOf(w({ hold: false }), true, true), 'rest');      // the server has not heard of the finger yet
  assert.equal(stateOf(w({ askMs: 5000 }), false, true), 'ask'); assert.equal(stateOf(w({ told: 'letgo', askMs: null }), false, true), 'told'); assert.equal(stateOf(w({ told: 'lost' }), true, true), 'lost');
  for (const x of [w(), w({ askMs: 5 }), w({ told: 'letgo' })]) assert.equal(stateOf(x, true, false), 'net');
});
test('our own clock is down: said before anything else that sounds as if somebody was reached', () => { for (const x of [w({ clock: false }), w({ clock: false, told: 'letgo' }), w({ clock: false, askMs: 5 })]) assert.equal(stateOf(x, true, true), 'down'); });
test('what is known of an alarm: nobody, until a message was taken or somebody opened it', () => { assert.equal(reached(null), 0); assert.equal(reached({ asked: 3, sent: 0, opened: 0 }), 0); assert.equal(reached({ asked: 3, sent: 1, opened: 2 }), 2); });
test('the countdown is read aloud at its start, at ten and at five seconds', () => {
  let was: number | null = null; const said: number[] = []; for (let i = 15; i >= 0; i--) { if (sayAt(was, i)) said.push(i); was = i; } assert.deepEqual(said, [15, 10, 5]);
  assert.equal(sayAt(12, 9), true); assert.equal(sayAt(9, 8), false); assert.equal(sayAt(1, 0), false);
});
test('a place has the age the server gave, not the clock of this phone', () => { assert.deepEqual(ageOf(40_000, 1000, 6000), { n: 45, min: false }); assert.deepEqual(ageOf(100_000, 0, 85_000), { n: 3, min: true }); });
test('the walk this phone remembers', () => { assert.equal(remembered(JSON.stringify({ id: 'a:1', until: 10 }), 5), 'a:1'); assert.equal(remembered(JSON.stringify({ id: 'a:1', until: 10 }), 11), null); for (const x of [null, '', '{', '{"id":5}']) assert.equal(remembered(x, 1), null); });
test('when the phone speaks: at once on a change, again soon after a failure', () => {
  const s = { now: 100_000, tried: 100_000 - 1000, ok: true, changed: false, busy: false };
  assert.equal(due(s), false); assert.equal(due({ ...s, changed: true }), true); assert.equal(due({ ...s, tried: s.now - BEAT_MS }), true); assert.equal(due({ ...s, ok: false, tried: s.now - AGAIN_MS }), true);
  assert.equal(due({ ...s, busy: true, tried: s.now - BEAT_MS }), false); assert.equal(due({ ...s, busy: true, tried: 0 }), true); assert.equal(due({ ...s, busy: true, changed: true, tried: 0 }), true);      // a finger that let go does not wait for a message that hangs
});
test('the drawn way: metres when a place was named, else the time; it never arrives by itself', () => {
  assert.equal(partOf(w({ leftMs: 300_000 }), { metres: null, leftMs: 600_000 }), 0.5); assert.equal(partOf(w({ metres: 250 }), { metres: 1000, leftMs: 600_000 }), 0.75);
  assert.equal(partOf(w({ metres: 0 }), { metres: 1000, leftMs: 1 }), 0.97); assert.equal(partOf(w({ metres: 5000 }), { metres: 1000, leftMs: 1 }), 0); assert.equal(minsOf(60_001), 2); assert.equal(minsOf(-5), 0);
});
test('friends: up to the admin number; what the picture is told', () => {
  assert.deepEqual(pickFriend(['a'], 'b', 2), ['a', 'b']); assert.deepEqual(pickFriend(['a', 'b'], 'c', 2), ['a', 'b']); assert.deepEqual(pickFriend(['a', 'b'], 'a', 2), ['b']); assert.deepEqual(minuteChoices(60), [15, 30, 60]);
  const f = forPicture([{ id: '1', name: 'Asha Rao', yes: true }, { id: '2', name: 'Dev', yes: null }]); assert.equal(f[0].name, 'Asha'); assert.equal(f[0].yes, true); assert.ok(!('yes' in f[1]));
  assert.equal(isMine('u1:ab', 'u1'), true); assert.equal(isMine('u11:ab', 'u1'), false); assert.equal(isMine('u1:ab', null), false);
});
test('a key only for my own agreed stay that is not over; a show without a place', () => {
  const r = { side: 'mine', kind: 'stay', state: 'yes', until: 10 }; assert.equal(keyFor(r, 5), true); for (const x of [{ side: 'shop' }, { kind: 'tour' }, { state: 'asked' }, { until: 4 }]) assert.equal(keyFor({ ...r, ...x }, 5), false);
  const s = showOf({ id: 'l', title: 'T', host: 'Bala', hood: 'Mylapore', lights: 3, mine: false }, true); assert.deepEqual([s.name, s.lights, s.over], ['Bala', 3, true]); assert.ok(!('lat' in s));
});

test('the lock: always to end a walk that began with it, and for "I am fine" while we ask or after an alarm', () => {
  const x = w({ lock: true }); assert.equal(asksLock(x, true), true); assert.equal(asksLock(x, false), false); assert.equal(asksLock({ ...x, askMs: 9 }, false), true); assert.equal(asksLock({ ...x, needs: true }, false), true); assert.equal(asksLock(w({ lock: false }), true), false); assert.equal(asksLock(null, true), false);
});
test('said with the second PIN without a net: kept, shown as done, and only the server ends it', () => {
  const l = { of: 'u1', id: 'u1:a', path: '/me/walk-home/stop', body: { by: 'second', id: 'u1:a' } }; assert.deepEqual(laterOf(JSON.stringify(l)), l); for (const x of [null, '', '{', '{"of":1}', '{"of":"a","id":"b","path":"c"}']) assert.equal(laterOf(x), null);
  const d: any = { restSecs: 120, last: 'time', walk: w({ id: 'u1:a', told: 'letgo', askMs: 5 }) }; assert.equal(asSaid(d, l).walk, null); assert.equal(asSaid(d, l).last, null); assert.equal(asSaid({ ...d, walk: null }, l).last, null);
  const f = asSaid(d, { ...l, path: '/me/walk-home/fine' }).walk!; assert.equal(f.told, null); assert.equal(f.askMs, null); assert.equal(f.fine, true); const n = { ...d, walk: w({ id: 'u1:b' }) }; assert.equal(asSaid(n, l), n);
  assert.equal(laterWait(200), null); for (const s of [0, 500, 503]) assert.equal(laterWait(s), 5000); for (const s of [400, 401, 403, 404, 409, 422, 429]) assert.equal(laterWait(s), 60_000);
});
test('a place goes out with its age, and not at all after ten minutes', () => { assert.deepEqual(withAge({ lat: 1, lng: 2, t: 1000 }, 41_000), { lat: 1, lng: 2, age: 40_000 }); assert.deepEqual(withAge({ lat: 1, lng: 2, t: 9000 }, 1000), { lat: 1, lng: 2, age: 0 }); assert.deepEqual(withAge({ lat: 1, lng: 2, t: 0 }, 600_001), {}); assert.deepEqual(withAge(null, 5), {}); });
test('the time is over: shown as an alarm', () => { assert.equal(stateOf(w({ told: 'time' }), true, true), 'told'); });
test('on the dark page of a call no button has the dark words of a light page', async () => {
  const { readFileSync } = await import('node:fs'), read = (f: string) => readFileSync(new URL(f, import.meta.url), 'utf8');
  const looks = read('../src/components/engines/live27/city.tsx').split('function useCallLooks')[1].split('// ---- the street stage')[0], points = read('../src/chat/NextParts.tsx').split('function CallAgenda')[1].split('\nexport ')[0];
  for (const part of [looks, points]) { assert.match(part, /<C?Btn /); assert.doesNotMatch(part, /kind="ghost"/); }
});

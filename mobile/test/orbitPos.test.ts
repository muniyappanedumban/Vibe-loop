import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { allPrecise, coarse, mixed, outgoing } from '../src/lib/orbitPos.ts';
const P = { lat: 12.127654, lng: 78.158912 }, C = { lat: 12.13, lng: 78.16 }; const s = (...x: any[]) => x.map(precision => ({ precision }));
test('about 1.1 km', () => assert.deepEqual(coarse(P), C));
test('southern and western places too', () => assert.deepEqual(coarse({ lat: -12.127654, lng: -78.158912 }), { lat: -12.13, lng: -78.16 }));
for (const [n, r, w] of [['one approximate', s('approx'), C], ['all precise', s('precise', 'precise'), P], ['one of each', s('precise', 'approx'), C], ['the other order', s('approx', 'precise'), C], ['unreadable', s('precise', undefined), C], ['odd word', s('PRECISE'), C]] as any) test(`sent: ${n}`, () => assert.deepEqual(outgoing(P, r), w));
test('no share: nothing is sent', () => assert.equal(outgoing(P, []), null));
for (const p of [{ lat: NaN, lng: 1 }, { lat: 1, lng: Infinity }]) test('a place that isn’t one isn’t sent', () => assert.equal(outgoing(p, s('precise')), null));
test('mixed is only both kinds', () => { assert.equal(mixed(s('precise', 'approx')), true); for (const r of [s('precise'), s('approx'), [], s('precise', 'precise')]) assert.equal(mixed(r as any), false); assert.equal(allPrecise([]), false); });
const src = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
/** The calls themselves, run with stand-ins: what is in the body that leaves the phone. */
test('both places that send ask the rule; the raw coordinates are in no body', () => {
  const o = src('screens/Orbit.tsx'); assert.match(o, /const out = outgoing\(\{ lat: pos\.coords\.latitude, lng: pos\.coords\.longitude \}, running\.current\); if \(!out\) return; call\('PUT', '\/orbit\/me\/location', out\)/);
  assert.match(o, /const out = outgoing\(pos, \[\.\.\.running\.current, \{ precision: precise \? 'precise' : 'approx' \}\]\);/); assert.match(o, /precision: precise \? 'precise' : 'approx', \.\.\.out \}/); assert.doesNotMatch(o, /\.\.\.pos \}/); assert.equal([...o.matchAll(/pos\.coords\.latitude/g)].length, 1);
});
test('the running shares the watcher looks at are today’s, not those of when it began', () => assert.match(src('screens/Orbit.tsx'), /running\.current = st\?\.mine\.shares \?\? \[\];/));
test('"Sponsored" on a full-screen ad has a dark ground behind it, whatever the picture', () => assert.match(src('components/Sponsored.tsx'), /st\.scrim/));
test('before the first use: whose service looks the place up', () => { const w = 'Your position goes to your phone maker’s map service to find the place’s name.'; assert.ok(src('components/LocationPicker.tsx').includes(w)); assert.ok(src('chat/screens/Chats.tsx').includes(w)); });

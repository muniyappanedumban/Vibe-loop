import { test } from 'node:test';
import assert from 'node:assert/strict';
import { vibeIdOn, constellationOn, stars } from '../src/lib/vibeModules.ts';
test('a switch is on only when it is true', () => { assert.equal(vibeIdOn({ vibeId: true }), true); assert.equal(vibeIdOn({ vibeId: 'true' }), false); assert.equal(constellationOn(undefined), false); });
test('stars groups the people under each interest', () => {
  const g = { nodes: [{ id: 'me', kind: 'me' as const }, { id: 'i:a', kind: 'interest' as const, label: 'Art' }, { id: 'p:u2', kind: 'person' as const, person: { id: 'u2', name: 'Two', handle: 'two' } }], edges: [{ from: 'me', to: 'i:a' }, { from: 'i:a', to: 'p:u2' }, { from: 'i:a', to: 'p:gone' }] };
  assert.deepEqual(stars(g), [{ id: 'i:a', label: 'Art', people: [{ id: 'u2', name: 'Two', handle: 'two' }] }]);
});
import { byDay, nextStep, vibeFlowOn } from '../src/lib/vibeModules.ts';
test('byDay groups newest first', () => { const a = new Date(2026, 0, 2, 10).getTime(), b = new Date(2026, 0, 2, 9).getTime(), c = new Date(2026, 0, 1).getTime(); assert.deepEqual(byDay([{ at: c }, { at: b }, { at: a }]).map(g => g.items.length), [2, 1]); });
test('nextStep is the first not done', () => { assert.equal(nextStep([{ id: 'a', done: true }, { id: 'b', done: false }])?.id, 'b'); assert.equal(nextStep([{ done: true }]), null); assert.equal(vibeFlowOn({ vibeFlow: 1 }), false); });
import { within } from '../src/lib/vibeModules.ts';
test('within: near and far', () => { assert.equal(within({ lat: 13.05, lng: 80.28 }, { lat: 13.0505, lng: 80.2805 }), true); assert.equal(within({ lat: 13.05, lng: 80.28 }, { lat: 12.97, lng: 77.59 }), false); });
import { linkCodeReady, showLinkCode, vibeCircleOn, vibeLinkOn, vibeRoomsOn, vibeSphereOn, vibeBridgeOn } from '../src/lib/vibeModules.ts';
import { readFileSync } from 'node:fs';
test('a link code is ready at ten letters, however it is typed', () => { assert.equal(showLinkCode('ABCDEFGH23'), 'ABCDE-FGH23'); assert.equal(linkCodeReady('abcde-fgh23'), true); assert.equal(linkCodeReady('ABCDE-FGH2'), false); assert.equal(linkCodeReady('ABCDE-FGH20'), false); });
test('the five module screens are strict: off unless the switch is true', () => {
  for (const [on, k] of [[vibeCircleOn, 'vibeCircle'], [vibeLinkOn, 'vibeLink'], [vibeRoomsOn, 'vibeRooms'], [vibeSphereOn, 'vibeSphere'], [vibeBridgeOn, 'vibeBridge']] as const) { assert.equal(on({}), false); assert.equal(on({ [k]: 1 }), false); assert.equal(on({ [k]: true }), true); }
});
const src = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
test('an archived Drop is never listed by its raw id, and an Echo can be answered', () => {
  assert.doesNotMatch(src('screens/VibeArchive.tsx'), /title=\{id\}/); assert.match(src('screens/EchoChain.tsx'), /\/replies`/);
});
test('my own edited photo and the original are offered apart', () => { const s = src('components/SaveMedia.tsx'); assert.match(s, /it\?\.edited \? row/); assert.match(s, /it\.original !== false/); assert.match(s, /edited=1/); });

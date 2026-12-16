// A game while an order is on its way: the part closest to the door is on top, and it is never shown as on its way when it isn't.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { lookEvery, waitingPart } from '../src/shop/waitRules';
const o = (...s: string[]) => ({ parts: s.map(state => ({ state })) }) as any;
test('the part closest to the door', () => { assert.equal(waitingPart(o('placed', 'picked_up', 'packed'))?.state, 'picked_up'); assert.equal(waitingPart(o('delivered', 'accepted'))?.state, 'accepted'); });
test('nothing on its way', () => { assert.equal(waitingPart(o('delivered', 'cancelled', 'refused', 'came_back')), null); assert.equal(waitingPart(null), null); });
test('looked at more often when it is close', () => { assert.ok(lookEvery(waitingPart(o('picked_up'))) < lookEvery(waitingPart(o('placed')))); });
test('every game and the list of games keep the order on top, without competitions', () => {
  const gate = readFileSync(new URL('../src/components/MyGameGate.tsx', import.meta.url), 'utf8'), hub = readFileSync(new URL('../src/screens/GamesHub.tsx', import.meta.url), 'utf8');
  assert.match(gate, /<OrderOnTop><Game/); assert.match(hub, /<OrderOnTop>/); assert.match(hub, /comps && !waiting/);
});

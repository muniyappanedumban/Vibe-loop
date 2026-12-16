import test from 'node:test'; import assert from 'node:assert/strict'; import { storyRoom } from '../src/lib/storyRoom';
const base = { screen: 800, top: 120, bottom: 84, middle: 200, rows: 100 };
test('a Story with room stays where it is', () => assert.deepEqual(storyRoom(base), { up: 0, tight: false }));
test('a tall poll moves up, just above the rows', () => { const r = storyRoom({ ...base, middle: 350, rows: 180 }); assert.equal(r.tight, false); assert.ok(240 + 350 - r.up + 12 <= 800 - 84 - 180); });
test('no room even at the top: never over the header, comments fold', () => assert.deepEqual(storyRoom({ ...base, screen: 640, middle: 350, rows: 180 }), { up: 72, tight: true }));
test('nothing measured yet: no movement', () => assert.deepEqual(storyRoom({ ...base, rows: 0 }), { up: 0, tight: false }));

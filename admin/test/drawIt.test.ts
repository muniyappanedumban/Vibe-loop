import test from 'node:test'; import assert from 'node:assert/strict';
import { COLOURS, drawBody, fileOf, secs, type Draw } from '../src/drawIt.ts';
const d: Draw = { size: 'wide', colour: 'sky', price: ' ', photo: null, sec: '99' };
test('only what was written is sent, and a picture does not move', () => { assert.deepEqual(drawBody(d, ' Pongal ', '', false), { title: 'Pongal', text: '', price: '', photo: null, size: 'wide', colour: 'sky' }); assert.equal((drawBody(d, 'Pongal', '', true) as any).sec, 15); });
test('seconds stay between 5 and 15', () => { assert.deepEqual(['', '3', '7', 'x'].map(secs), [6, 5, 7, 6]); });
test('a film and a picture get their own file', () => { const x = btoa('abc'); assert.equal(fileOf({ mp4: x }).type, 'video/mp4'); assert.equal(fileOf({ png: x }).size, 3); });
test('no green', () => { assert.ok(!COLOURS.some(([k]) => /green|mint/.test(k))); });

import test from 'node:test'; import assert from 'node:assert/strict';
import { enough, move, places, type Card } from '../src/lib/studioTemplates.ts';
const s = (key: string, when: any, y: number) => ({ key, when, y, x: 0.5, scale: 1, color: '#fff' });
const t: Card = { id: 'x', name: 'X', use: '', shape: '9:16', least: 2, most: 4, sec: 3, asks: [{ key: 'a', label: 'Title', hint: '' }, { key: 'b', label: 'Day', hint: '' }], texts: [s('b', 'end', 0.3), s('a', 'start', 0.28), s('a', 'end', 0.6)] };
test('clips still missing', () => { assert.equal(enough(t, 0), 2); assert.equal(enough(t, 5), 0); });
test('the picture shows the first words, never two on one height', () => assert.deepEqual(places(t).map(p => [p.key, p.label]), [['a', 'Title']]));
test('a clip goes one place earlier', () => { assert.deepEqual(move([1, 2, 3], 2), [1, 3, 2]); assert.deepEqual(move([1, 2], 0), [1, 2]); });

import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { TOUR, clamp, step, label } from '../src/adminTour.ts';

test('every stop is a real page, once', () => {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  for (const s of TOUR) assert.match(app, new RegExp(`\\n  ${s.page}: [A-Z]\\w+,`), s.page);
  assert.equal(new Set(TOUR.map(s => s.page)).size, TOUR.length);
  for (const s of TOUR) assert.ok(s.title && s.text.length > 20 && !/lorem|todo|tbd/i.test(s.text));
});

test('the tour moves one stop and ends past either end', () => {
  assert.equal(step(0, 1), 1); assert.equal(step(0, -1), null); assert.equal(step(TOUR.length - 1, 1), null);
  assert.equal(clamp(null), null); assert.equal(clamp(99), null); assert.equal(label(0, 9), 'Stop 1 of 9');
});

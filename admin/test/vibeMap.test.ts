import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { budgetBuys, helpFor, paise, limitProblem, state } from '../src/vibeMap.ts';
const p = (on: boolean) => ({ key: 'k', name: 'K', on });
test('on is said only when what it needs is there', () => {
  assert.equal(state({ id: 'road', ready: false, switches: [p(true), p(false)] }).word, 'on, not complete');
  assert.equal(state({ id: 'road', ready: true, switches: [p(true), p(false)] }).word, 'on');
  assert.equal(state({ id: 'map', ready: true, switches: [p(true), p(false)] }).word, 'off');
});
test('the limit is a whole number', () => { for (const v of ['', '-1', '1.5', 'x', '12345678']) assert.ok(limitProblem(v), v); for (const v of ['0', '500']) assert.equal(limitProblem(v), ''); });
test('every link goes to a page of the panel', () => {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8') + readFileSync(new URL('../src/pages/VibeMap.tsx', import.meta.url), 'utf8');
  const to = [...['map', 'address', 'live', 'track', 'zones', 'road'].flatMap(i => helpFor(i).map(x => x[0])), ...[...app.matchAll(/href="(#\/(?:switches|plugs|connect|audit))"/g)].map(m => m[1])];
  for (const h of to) assert.match(app, new RegExp(`\\['${h.slice(2)}', '`), h);
});
test('money is typed in rupees and kept in paise', () => { assert.equal(paise('0.5'), 50); assert.equal(paise('2000'), 200000); for (const v of ['', '-1', '1.234', 'x']) assert.equal(paise(v), null, v); assert.equal(budgetBuys(200000, 270), 740); assert.equal(budgetBuys(5, 0), 0); });

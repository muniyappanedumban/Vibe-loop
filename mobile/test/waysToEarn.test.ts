import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { WAYS, waysFor } from '../src/lib/waysToEarn';
const on = () => true, ids = (f: any, s = on, n: any[] = []) => waysFor(f, s, n).map(w => w.id);
test('only work whose own switch is on is offered', () => {
  assert.deepEqual(ids({}), []); assert.deepEqual(ids(undefined), []); assert.deepEqual(ids({ shopDrivers: true }), []);      // drivers need the shop
  assert.deepEqual(ids({ shop: true }), ['store']); assert.deepEqual(ids({ shop: true, shopDrivers: true, lift: true }), ['store', 'driver', 'lift']);
  assert.deepEqual(ids({ shop: true, lift: true }, () => false), []); assert.deepEqual(ids({ shop: true, lift: true }, on, ['store']), ['lift']);
});
test('every way opens a page that is there', () => {
  const s = readFileSync(new URL('../src/navigation/routes.ts', import.meta.url), 'utf8'), app = ['../App.tsx', '../src/screens/extras/index.ts'].map(f => readFileSync(new URL(f, import.meta.url), 'utf8')).join();
  for (const w of WAYS) assert.ok(s.includes(`name: '${w.route}'`) || app.includes(w.route), w.route);
});

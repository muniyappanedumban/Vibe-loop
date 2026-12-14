// A Me section's own page is a root-stack screen, the Me page a tab: both must see every route, or rows vanish on one of them (vibeloop9 device check, 13 Dec).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { reachableRoutes, rowShown } from '../src/lib/meGate.ts';

const nav = (names: string[], parent?: any) => ({ getState: () => ({ routeNames: names }), getParent: () => parent });
const root = nav(['Main', 'MeSection', 'CreatorHub', 'RjiAi', 'LiveCamera']);
const row = { route: 'RjiAi', needs: 'rji' };

test('a tab sees the root stack above it', () => {
  const names = reachableRoutes(nav(['Home', 'Me'], root));
  assert.ok(names.includes('RjiAi') && names.includes('Me') && rowShown(row, { rji: true }, {}, names));
});
test('a root-stack screen under an outer navigator still sees its own stack', () => {
  const names = reachableRoutes(nav(root.getState().routeNames, nav(['Root', 'LiveCamera'])));   // the case that dropped the rows: only the outer list was read
  assert.ok(names.includes('RjiAi') && names.includes('CreatorHub') && rowShown(row, { rji: true }, {}, names));
});
test('nothing known hides nothing; a broken navigator does not throw', () => {
  assert.deepEqual(reachableRoutes(undefined), []); assert.deepEqual(reachableRoutes({ getState: () => { throw new Error('x'); } }), []);
  assert.ok(rowShown(row, { rji: true }, {}, []) && !rowShown(row, { rji: false }, {}, ['RjiAi']));
});

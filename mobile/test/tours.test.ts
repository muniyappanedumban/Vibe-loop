// Tours: each module's screens find their module by route name, and the server and the app list the same modules.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { moduleOfRoute, moduleOfStore, TOUR_MODULES } from '../src/lib/tourRoutes.ts';

test('routes find their module; others show no tour', () => {
  for (const [r, m] of [['LiftDrive', 'lift'], ['PetCorner', 'pets'], ['GamesHub', 'games'], ['WatchParty', 'party'], ['SafetyCentre', 'safety'], ['Business', 'business'], ['AdsReports', 'ads'], ['Chats', 'hush'], ['StudioHub', 'studio'], ['TravelGuide', 'travel']]) assert.equal(moduleOfRoute(r), m, r);
  assert.equal(moduleOfRoute('SignIn'), null); assert.equal(moduleOfRoute(null), null);
});
test('the app and the server know the same modules', () => {
  const py = readFileSync(new URL('../../backend/app/app_tours.py', import.meta.url), 'utf8');
  const keys = [...py.matchAll(/^ {4}"([a-z]+)": \{"name"/gm)].map(m => m[1]);
  assert.deepEqual([...keys].sort(), [...TOUR_MODULES].sort());
});
test('a store inside Shop shows the Food or Quick store tour by its kind; every step has its own button name', () => {
  assert.equal(moduleOfStore('Restaurant'), 'food'); assert.equal(moduleOfStore('kirana'), 'quickstore'); assert.equal(moduleOfStore('Tailor'), null); assert.equal(moduleOfStore(undefined), null);
  const py = readFileSync(new URL('../../backend/app/app_tours.py', import.meta.url), 'utf8'); assert.ok(!py.includes('S("", '));
  const ids = [...py.matchAll(/S\("([a-z]+)\.([a-z]+)"/g)]; assert.ok(ids.length >= 44); assert.equal(new Set(ids.map(m => m[0])).size, ids.length);
});

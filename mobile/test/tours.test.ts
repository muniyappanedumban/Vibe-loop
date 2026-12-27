// Tours: each module's screens find their module by route name, and the server and the app list the same modules.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runs, moduleOfRoute, moduleOfStore, TOUR_MODULES } from '../src/lib/tourRoutes.ts';
import { claim, holdCall, quiet, release, useRoute } from '../src/lib/guard.ts';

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
test('the tips wait for their turn: after every notice, and never over a call, a sign-in or a payment', () => {
  const show = (o: string | null, name = 'Home') => useRoute.setState({ overlay: o, name });
  show('announcement'); assert.equal(claim('tour'), false); assert.equal(useRoute.getState().overlay, 'announcement');
  show('inapp'); assert.equal(claim('tour'), false);
  show(null); assert.equal(claim('tour'), true); assert.equal(claim('announcement'), true); release('tour'); assert.equal(useRoute.getState().overlay, 'announcement');      // a notice takes the screen; the tips let go only of their own turn
  show(null); assert.equal(quiet(), false); const hangUp = holdCall(); assert.equal(quiet(), true); hangUp(); assert.equal(quiet(), false);
  show(null, 'Payments'); assert.equal(quiet(), true); show(null, 'Home');
  const src = readFileSync(new URL('../src/components/Tour.tsx', import.meta.url), 'utf8');
  assert.match(src, /want = !!d\?\.show && !gone && !!s && !quiet\(\), mine = want && overlay === 'tour'/); assert.match(src, /if \(!mine \|\| !ready \|\| !s\) return null;/);
});
test('no tour and no RAJI button over a game or a call that is running', () => {
  for (const r of ['GameChess', 'GameBadminton', 'ChatGameRoom', 'Call', 'GroupCall']) { assert.equal(runs(r), true); assert.equal(moduleOfRoute(r), null); }
  for (const r of ['GamesHub', 'GameConsole', 'ChatGamesList', 'CallLog', 'Home']) assert.equal(runs(r), false);
});

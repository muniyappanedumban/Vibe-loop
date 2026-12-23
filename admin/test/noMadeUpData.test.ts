// R151 (owner): no made-up people, numbers or charts in the admin panel, and no page that saves what nobody reads.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { defaultSettings, DEFAULT_FLAGS } from '../src/store.ts';
import { HIDDEN_PAGES } from '../src/nav.ts';

const app = readFileSync('src/App.tsx', 'utf8');
test('no made-up staff, chart or flagged accounts', () => {
  assert.deepEqual(defaultSettings.admins.staff, []);
  assert.doesNotMatch(app + readFileSync('src/store.ts', 'utf8'), /Riya Thomas|@omarh|@maradraws|trend chart is demo|<LineChart data=\{\[/);
  assert.match(app, /\/admin\/analytics\/active\?days=7/);
});
test('only emergency stops are left on the Switchboard', () => assert.ok(DEFAULT_FLAGS.length && DEFAULT_FLAGS.every(f => f.kill)));
test('the feature catalogue and Country pricing (India-only) are out of the menu, the guides and the address bar', () => {
  assert.deepEqual([...HIDDEN_PAGES], ['features', 'countries']);
  assert.equal(app.match(/!HIDDEN_PAGES\.includes/g)?.length, 7);      // Learn Route, menu, search, address bar, guides, the page list staff can hide from (AdminPages) and the "Pages you use most" block
});

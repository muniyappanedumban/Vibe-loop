import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { adsManagerOff, WEB_HOOKS } from '../src/configHooks.ts';
test('Ads Manager is off only when the server says false', () => {
  assert.equal(adsManagerOff(undefined), false); assert.equal(adsManagerOff({}), false); assert.equal(adsManagerOff({ adsManager: true }), false); assert.equal(adsManagerOff({ adsManager: false }), true);
});
test('the off page wins over every screen, and a 403 from the account also shows it', () => {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  assert.match(app, /else if \(offByVibeLoop\) body = /); assert.ok(app.indexOf('if (offByVibeLoop') < app.indexOf('isNoAccount(acc.error)'));
  assert.match(app, /offByVibeLoop && seg\[0\] === 'invoices'/);   // billing records stay reachable
  assert.match(app, /acc\.error\.status === 403/);
  assert.ok(WEB_HOOKS.length >= 5);
});

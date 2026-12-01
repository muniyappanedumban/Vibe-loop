import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { adsManagerOff, offAnswer, WEB_HOOKS } from '../src/configHooks.ts';
test('Ads Manager is off only when the server says false', () => {
  assert.equal(adsManagerOff(undefined), false); assert.equal(adsManagerOff({}), false); assert.equal(adsManagerOff({ adsManager: true }), false); assert.equal(adsManagerOff({ adsManager: false }), true);
});
test('the off page wins over every screen, and a 403 from the account also shows it', () => {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  assert.match(app, /else if \(offByVibeLoop\) body = /); assert.ok(app.indexOf('if (offByVibeLoop') < app.indexOf('isNoAccount(acc.error)'));
  assert.match(app, /offByVibeLoop && seg\[0\] === 'invoices'/);   // billing records stay reachable
  assert.match(app, /offAnswer\(acc\.error\)/); assert.match(app, /offByVibeLoop && seg\[0\] === 'support'/);
  assert.ok(WEB_HOOKS.length >= 5);
});
test('only a switched-off 403 counts, not any 403', () => {
  const e = (status: number, message: string) => Object.assign(new Error(message), { status });
  assert.equal(offAnswer(e(403, 'This feature is switched off')), true); assert.equal(offAnswer(e(403, 'Ads Manager is turned off by VibeLoop')), true);
  assert.equal(offAnswer(e(403, 'Not your account')), false); assert.equal(offAnswer(e(500, 'switched off')), false); assert.equal(offAnswer(null), false);
});

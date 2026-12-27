// R94 J3 (vibeloop9): All Switches showed unset features as ON (F1: money, ads, chatExport… are OFF on the server) and missed keys the
// server knows (F2: savedSearches could not be turned on anywhere). The registry rows below are the J3 keys as the server registry gives them
// (backend tests/test_r94_j3_switch_registry.py holds the server to these defaults).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { featureKeys, featureOn, type RegRow } from '../src/switchState.ts';

const J3_OFF = ['chatBubble', 'money', 'subscriptions', 'store', 'tips', 'ads', 'platformFees', 'chatExport', 'showNotReady', 'autoCaptions', 'rtlLayout', 'gifLibrary', 'orbit', 'savedSearches'];
const reg: RegRow[] = [...J3_OFF.map(key => ({ key, default: false })), { key: 'someDefaultOn', default: true }];
const app = readFileSync('src/App.tsx', 'utf8');
const own = [...app.slice(app.indexOf('const FEATURE_KEYS = ['), app.indexOf('];', app.indexOf('const FEATURE_KEYS = ['))).matchAll(/'([A-Za-z0-9_]+)'/g)].map(m => m[1]);

test('the page list was read', () => { assert.ok(own.length > 50); });

test('F1: an unset feature shows its server default, so a default-OFF one is never shown ON', () => {
  for (const k of ['chatExport', 'money', 'ads', 'savedSearches']) {
    assert.equal(featureOn(undefined, k, reg), false, `${k} shown ON while unset`);
  }
  for (const r of reg) assert.equal(featureOn(undefined, r.key, reg), r.default, r.key);
  assert.equal(featureOn(true, 'money', reg), true); assert.equal(featureOn(false, 'money', reg), false);
  assert.equal(featureOn(undefined, 'notAKey', reg), false);
});

test('F2: every server feature key is listed (savedSearches included), no duplicates', () => {
  const keys = featureKeys(own, reg);
  for (const r of reg) assert.ok(keys.includes(r.key), `${r.key} missing from All Switches`);
  assert.equal(new Set(keys).size, keys.length);
  assert.ok(!featureKeys(own, [{ key: 'glow.x', default: false }]).includes('glow.x'));   // sides live on Switch Desk
});

test('the page uses them (not eff !== false)', () => {
  const page = readFileSync('src/pages/UserAppSettings.tsx', 'utf8');
  assert.ok(page.includes("useApi<RegRow[]>('/admin/features/registry')") && page.includes('featureKeys(') && page.includes('featureOn('));
  assert.ok(!/isOn = \(r: Row\) => e\.eff\[r\.sec\]\?\.\[r\.k\] !== false;/.test(page));
});

// R94 J3v2 (vibeloop9): the helper was right but the page never reached it: App.tsx CFG_DEFAULTS seeded every feature true, and
// useLayerEditor inherits from it, so eff.features.chatExport was true on a fresh DB. These read the real App.tsx.
import { registryDefaults } from '../src/switchState.ts';
test('J3v2: the admin config defaults never seed a feature ON; base inherits the registry defaults', () => {
  const block = app.slice(app.indexOf('const CFG_DEFAULTS: J = {'), app.indexOf('};', app.indexOf('const CFG_DEFAULTS: J = {')));
  assert.match(block, /features: \{\},/);
  assert.ok(!/features: Object\.fromEntries\(FEATURE_KEYS\.map\(k => \[k, true\]\)\)/.test(app));
  assert.ok(app.includes("features: registryDefaults(reg.data)") && app.includes("layer === 'base' ? defaults : cfgMerge(defaults,"));
  const d = registryDefaults(reg);                          // a fresh DB: nothing saved, no draft
  for (const k of J3_OFF) { assert.equal(d[k], false, k); assert.equal(featureOn(d[k], k, reg), false, k); }
  assert.equal(d.someDefaultOn, true);
});

test('J3v2: no admin page reads an unset feature as ON', () => {
  const page = readFileSync('src/pages/UserAppSettings.tsx', 'utf8');
  for (const [name, src] of [['App.tsx', app], ['UserAppSettings.tsx', page]] as const)
    assert.ok(!/features(\?\.)?\[[a-zA-Z.]+\] !== false/.test(src), `${name} still treats an unset feature as ON`);
});

test('R114: switches nothing reads are marked and locked on All Switches', async () => {
  const { DEAD } = await import('../src/switchState.ts');
  assert.ok(DEAD.size > 0 && DEAD.has('focusSwitch') && !DEAD.has('swipeWorlds') && !DEAD.has('chatBubble') && !DEAD.has('worthit'));
  const page = readFileSync('src/pages/UserAppSettings.tsx', 'utf8');
  assert.ok(page.includes("DEAD.has(r.k)") && page.includes('not connected'));
});

test('the Games filter finds game switches only', async () => {
  const { isGameSwitch } = await import('../src/switchState.ts');
  for (const k of ['games', 'Games', 'game_chess', 'gameRewards', 'chatGames', 'brandGames']) assert.ok(isGameSwitch(k), k);
  for (const k of ['gamerTag', 'money', 'gameplan', 'endgame']) assert.ok(!isGameSwitch(k), k);
});

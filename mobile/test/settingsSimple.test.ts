import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { SIMPLE_GROUPS, PLAIN, simpleGroups, simpleSettingsOn } from '../src/lib/settingsSimple';
import { entryShown } from '../src/lib/settingsSearch';
import { ROUTE_NEEDS } from '../src/lib/meGate';

const src = fs.readFileSync(new URL('../src/screens/SettingsFinder.tsx', import.meta.url), 'utf8');
const ids = [...src.matchAll(/\{ id: '([a-z0-9-]+)', t: '[^']*', d: '[^']*', route: '([A-Za-z]+)'/g)].map(m => ({ id: m[1], t: m[1], d: '', route: m[2], side: (m[2].startsWith('Hush') ? 'hush' : 'glow') as 'hush' | 'glow' }));

test('at most 8 groups; every row is a real settings page, listed once, with a plain name', () => {
  assert.ok(SIMPLE_GROUPS.length <= 8);
  const all = SIMPLE_GROUPS.flatMap(g => g.ids); assert.equal(new Set(all).size, all.length);
  for (const id of all) { assert.ok(ids.some(e => e.id === id), id); assert.ok(PLAIN[id], id); }
});
test('a row whose page is switched off is left out, and so is a group left with no row', () => {
  const on = simpleGroups(ids as any, {}); assert.ok(on.length <= 8 && on.length >= 6);
  const off = simpleGroups(ids as any, { hushSettings: false, clearSound: false });
  assert.ok(!off.some(g => g.key === 'chats')); assert.ok(!off.flatMap(g => g.rows).some(r => r.e.route.startsWith('Hush')));
  assert.ok(off.find(g => g.key === 'privacy')!.rows.length >= 2);
});
test('no settings row leads to a page that says it is switched off', () => {
  const own = ids.filter(e => ROUTE_NEEDS.has(e.route)); assert.ok(own.some(e => e.route === 'ElderMode') && own.some(e => e.route === 'InviteLink') && own.some(e => e.route === 'SendToDevices'));
  for (const e of own) assert.equal(entryShown(e as any, { [ROUTE_NEEDS.get(e.route)!]: false }), false, e.route);
  assert.ok(!simpleGroups(ids as any, { elderMode: false }).flatMap(g => g.rows).some(r => r.e.id === 'elder')); assert.ok(simpleGroups(ids as any, { elderMode: true }).flatMap(g => g.rows).some(r => r.e.id === 'elder'));
});
test('the simple page shows only while Simple is on for the person, and never when the full page is asked for', () => {
  assert.equal(simpleSettingsOn({ simpleMode: true }, {}), true); assert.equal(simpleSettingsOn({ simpleMode: true }, {}, true), false);
  assert.equal(simpleSettingsOn({ simpleMode: true }, { moreTools: true }), false);
  assert.equal(simpleSettingsOn({}, {}), false); assert.equal(simpleSettingsOn(undefined, undefined), false);
});

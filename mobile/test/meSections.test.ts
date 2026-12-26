// A Me row must not lead to a "switched off" page: a screen App.tsx wraps in needs('x', ...) has the same `needs` on its row.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ROUTE_NEEDS, rowShown } from '../src/lib/meGate.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const read = (p: string) => __RFS(new URL(p, import.meta.url), 'utf8');

test('every default Me row carries the switch of the screen it opens', () => {
  const gates = new Map([...read('../App.tsx').matchAll(/(\w+):\s*needs\('([\w|]+)'/g)].map(m => [m[1], m[2]]));
  const src = read('../src/screens/MeSections.tsx');
  const block = src.slice(src.indexOf('export const DEFAULT_SECTIONS'), src.indexOf('export function useMeSections'));
  const rows = [...block.matchAll(/\{ route: '(\w+)'[^}]*\}/g)].map(m => ({ route: m[1], needs: /needs: '([\w|]+)'/.exec(m[0])?.[1] }));
  assert.equal(rows.length, (block.match(/route: '/g) ?? []).length, 'a row was not read');
  const gated = rows.filter(r => gates.has(r.route));
  for (const r of ['CallLog', 'HushSettings', 'LiveCamera', 'FollowRequests']) assert.ok(gated.some(g => g.route === r), `${r} was not found`);
  for (const r of gated) assert.equal(r.needs, gates.get(r.route), `${r.route} row`);
});

test("ROUTE_NEEDS is App.tsx's list, and agrees with the default rows", () => {
  const gates = new Map([...read('../App.tsx').matchAll(/(\w+):\s*needs\('([\w|]+)'/g)].map(m => [m[1], m[2]]));
  const extra = new Map([['CashFlow', 'money'], ['Features', 'trendcheck']]);
  assert.deepEqual(Object.fromEntries([...ROUTE_NEEDS].sort()), Object.fromEntries([...gates, ...extra].sort()));
  const src = read('../src/screens/MeSections.tsx'); assert.match(src, /rowOk = \(r: MeRow\) => rowShown\(r, feats, screens, names\)/);
  for (const [r, n] of extra) assert.match(src, new RegExp(`route: '${r}'[^}]*needs: '${n}'`));
});
test("an admin's row without needs follows the screen's switch", () => {
  const show = (r: any, f: any = {}, s: any = {}, n: string[] = []) => rowShown(r, f, s, n);
  for (const [route, flag] of ROUTE_NEEDS) { const all = (v: boolean) => Object.fromEntries(flag.split('|').map(x => [x, v])); assert.equal(show({ route }, all(false)), false, route); assert.equal(show({ route }, { ...all(false), [flag.split('|').at(-1)!]: true }), true, route); }
  assert.equal(show({ route: 'CallLog' }), true); assert.equal(show({ route: 'CashFlow' }), false); assert.equal(show({ route: 'Features' }), false);   // money and trendcheck are opt-in
});
test('what a row names still counts, also next to the screen switch', () => {
  const r = { route: 'CallLog', needs: 'push' };
  assert.equal(rowShown(r, { push: false }, {}, []), false); assert.equal(rowShown(r, { calls: false }, {}, []), false); assert.equal(rowShown(r, {}, {}, []), true);
  assert.equal(rowShown({ route: 'Starred', needs: 'money' }, {}, {}, []), false);
  for (const route of ['constructor', 'toString', 'Starred']) assert.equal(rowShown({ route }, {}, {}, []), true);
  assert.equal(rowShown({ route: 'Starred' }, {}, { Starred: false }, []), false); assert.equal(rowShown({ route: 'Starred' }, {}, {}, ['Outbox']), false); assert.equal(rowShown({ route: 'Starred' }, {}, {}, ['Starred']), true);
});

test('Ads Manager also opens from Hush Me, while its switch is on, or ads and money are', () => {
  const src = read('../src/screens/MeSections.tsx'); const hush = src.slice(src.indexOf("key: 'hush-settings'"), src.indexOf('export function useMeSections'));
  assert.match(hush, /route: 'Business'/); assert.match(src, /rowShown\(r, feats, screens, names\) && sectionOn\(r\.route, feats\)/);
});

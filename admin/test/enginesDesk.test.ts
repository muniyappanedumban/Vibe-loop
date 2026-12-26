// The Social engines page (owner, 26 Dec): what each choice means in the settings that exist already.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { ENGINES, KEYS, asText, engineLog, finds, fromText, lineFor, ownerOnly, ruleFor, ruleTeens, runNow, teens, whoPick, whyNot, withKept, withMany, withRun, withoutOwn } from '../src/enginesDesk.ts';
const of = (k: string) => ENGINES.find(e => e.k === k)!;
test('the 36 engines and the live photos are there once, and the server knows each switch and value', () => {
  assert.equal(ENGINES.filter(e => e.group !== 'Live photos').length, 36); assert.equal(new Set(KEYS).size, KEYS.length); assert.ok(KEYS.includes('rackFocus') && KEYS.includes('signGlass')); const py = readFileSync(new URL('../../backend/app/social_engines.py', import.meta.url), 'utf8');
  const app = new URL('../../backend/app/', import.meta.url); const live = ['engines27.py', ...readdirSync(new URL('live27/', app)).filter(f => f.endsWith('.py')).map(f => `live27/${f}`)].map(f => readFileSync(new URL(f, app), 'utf8')).join('\n'); for (const e of ENGINES.filter(x => x.group === 'Live photos')) { assert.ok(live.includes(`("${e.k}", "`), e.k); for (const s of e.own) assert.ok(live.includes(`("${e.k}", "${s}"`), s); }
  for (const e of ENGINES.filter(x => x.group !== 'Live photos')) { assert.ok(py.includes(`"${e.k}", "${e.group}"`), e.k); for (const s of e.own) assert.ok(py.includes(`("${e.k}", "${s}"`), s); }
});
test('who can use it: four choices, and what was limited by hand is never called everyone', () => {
  assert.equal(whoPick({}, false), 'all'); assert.equal(whoPick({ minAge: 18, userOff: true }, false), 'all'); assert.equal(whoPick({ cities: ['chennai'] }, false), 'hand'); assert.equal(whoPick({}, true), 'owner');
  const old = { minAge: 18, userOff: true, cities: ['chennai'], enabled: false };
  for (const p of ['all', 'paid', 'staff'] as const) { const r = ruleFor(p, old); assert.equal(whoPick(r, false), p); assert.equal(r.minAge, 18); assert.equal(r.userOff, true); assert.ok(!('cities' in r) && !('enabled' in r)); }
  assert.equal(lineFor('hand', { minAge: 18, cities: ['chennai'] }), '1 city'); assert.equal(lineFor('hand', { notCities: ['delhi'] }), 'Limited in Switch desk');
  assert.ok(ownerOnly({ 'role:owner': { features: { flamePage: true } } }, 'flamePage', false)); assert.ok(!ownerOnly({ 'role:owner': { features: { flamePage: true } } }, 'flamePage', true)); assert.ok(!ownerOnly({}, 'flamePage', false));
});
test('under 18s: a youngest age of 18, and adults only stays so', () => {
  assert.ok(teens(of('flamePage'), {})); const r = ruleTeens({ userOff: true }, false); assert.deepEqual(r, { userOff: true, minAge: 18 }); assert.ok(!teens(of('flamePage'), r)); assert.deepEqual(ruleTeens(r, true), { userOff: true });
  assert.ok(!teens(of('vibeDeck'), {}) && !teens(of('friendMapAreas'), {}));
});
test('running: one list at most, in the page order, and full speed leaves nothing behind', () => {
  let b = withRun({ features: { feed: true } }, 'friendOrbit', 'save'); b = withRun(b, 'flamePage', 'save'); assert.deepEqual(b, { features: { feed: true }, defaults: { social: { enginesSave: ['flamePage', 'friendOrbit'] } } });
  b = withRun(b, 'flamePage', 'still'); assert.equal(runNow(b, 'flamePage'), 'still'); assert.equal(runNow(b, 'friendOrbit'), 'save'); b = withRun(withRun(b, 'flamePage', 'full'), 'friendOrbit', 'full'); assert.deepEqual(b, { features: { feed: true } });
});
test('many at once brings what they need; back to normal keeps the switch', () => {
  const needs = (k: string) => k === 'trueFilters' ? ['filterCatalog'] : []; const b = withMany({}, ['trueFilters', 'flamePage'], true, needs); assert.deepEqual(b, { features: { trueFilters: true, filterCatalog: true, flamePage: true } });
  assert.deepEqual(withMany(b, ['trueFilters'], false, needs), { features: { trueFilters: false, filterCatalog: true, flamePage: true } });      // what others may need stays on
  const c = withRun({ features: { flamePage: true }, defaults: { social: { flamePasses: 3, vanishSec: 9 } } }, 'flamePage', 'still'); assert.deepEqual(withoutOwn(c, of('flamePage')), { features: { flamePage: true }, defaults: { social: { vanishSec: 9 } } });
});
test('seen as somebody: the first reason, in the server’s order', () => {
  const s = { on: true, onlyOwner: false, rule: {}, waits: [] as string[] }; const e = of('flamePage'); assert.equal(whyNot(e, s, 'member'), ''); assert.equal(whyNot(e, { ...s, on: false }, 'owner'), 'Off');
  assert.equal(whyNot(e, { ...s, on: false, onlyOwner: true }, 'owner'), ''); assert.equal(whyNot(e, { ...s, on: false, onlyOwner: true }, 'member'), 'Only the owner account'); assert.equal(whyNot(e, { ...s, waits: ['Shared board'] }, 'member'), 'Waits for Shared board');
  assert.equal(whyNot(e, { ...s, rule: { minAge: 18 } }, 'teen'), 'Not for under 18s'); assert.equal(whyNot(of('vibeDeck'), s, 'teen'), 'Not for under 18s'); assert.equal(whyNot(e, { ...s, rule: { status: 'testing' } }, 'member'), 'Our staff only'); assert.equal(whyNot(e, { ...s, rule: { status: 'testing' } }, 'staff'), '');
  assert.equal(whyNot(e, { ...s, rule: ruleFor('paid', {}) }, 'member'), 'Paid plans only'); assert.equal(whyNot(e, { ...s, rule: ruleFor('paid', {}) }, 'paid'), ''); assert.equal(whyNot(e, { ...s, pct: 20 }, 'member'), '20 % of the people have it'); assert.equal(whyNot(e, { ...s, rule: { cities: ['chennai'] } }, 'member'), 'Only in some places');
});
test('settings as text: there and back, and what does not fit is left out and counted', () => {
  const base = withRun({ features: { flamePage: true, feed: true }, defaults: { social: { flamePasses: 3 } } }, 'flamePage', 'save'), rules = { flamePage: { minAge: 18 } }; const r = fromText(asText(base, rules), () => true)!; assert.equal(r.left, 0); assert.deepEqual(r.kept.flamePage, { on: true, run: 'save', rule: { minAge: 18 }, own: { flamePasses: 3 } });
  assert.deepEqual(withKept({ features: { feed: true } }, r.kept).defaults, base.defaults); assert.equal((withKept({ features: { feed: true } }, r.kept).features as Record<string, boolean>).feed, true);
  const odd = fromText(JSON.stringify({ socialEngines: { flamePage: { on: 'yes', run: 'fast', own: { flamePasses: 99, vanishSec: 3 } }, other: { on: true } } }), p => !p.endsWith('flamePasses'))!; assert.deepEqual(odd, { kept: { flamePage: {} }, left: 3 }); assert.equal(fromText('hello', () => true), null); assert.equal(fromText('{"a":1}', () => true), null);
});
test('the change list names the engine, newest first; search looks at name, line and group', () => {
  const h = [{ version: 2, action: 'set', by: 'a', at: 2, before: { features: { flamePage: true } }, after: { features: { flamePage: true }, defaults: { social: { flamePasses: 3 } } } }, { version: 1, action: 'set', by: 'a', at: 1, before: {}, after: { features: { flamePage: true, feed: false } } }];
  assert.deepEqual(engineLog(h).map(c => [c.version, c.k, c.now]), [[2, 'flamePage', 3], [1, 'flamePage', true]]); assert.ok(finds('friend FLAME', of('flamePage'), 'Friend flame', 'A real flame')); assert.ok(finds('chat', of('flamePage'), 'x', 'y')); assert.ok(!finds('map', of('flamePage'), 'Friend flame', ''));
});
test('the page adds no address of its own, and its values come from the settings form', () => {
  const page = readFileSync(new URL('../src/pages/EnginesDesk.tsx', import.meta.url), 'utf8'); const used = new Set([...page.matchAll(/['"`](\/admin\/[a-z-]+(?:\/[a-z-]+)?)/g)].map(m => m[1])); assert.deepEqual([...used].sort(), ['/admin/config', '/admin/config/base', '/admin/config/layers', '/admin/features/center', '/admin/features/registry', '/admin/turn-on', '/admin/user-app/schema'].filter(x => used.has(x)).sort()); assert.match(page, /<SettingRow /); assert.match(page, /<SwitchRow /);
});

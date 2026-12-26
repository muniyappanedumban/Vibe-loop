import { test } from 'node:test'; import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { paceOf, runOf, valuesOf } from '../src/lib/engineValues'; import { ENGINE_DEFAULTS, ENGINE_KEYS } from '../src/lib/socialEngines.data';
test('an engine keeps its own value when the server sends nothing or something odd', () => {
  assert.deepEqual(valuesOf('trueFilters', undefined), ENGINE_DEFAULTS.trueFilters);
  const v = valuesOf('trueFilters', { lookAmt: '90', lookGrain: NaN, lookEdges: 40, lookSwipe: false, other: 1 }); assert.deepEqual(v, { lookSwipe: false, lookAmt: 100, lookGrain: 100, lookEdges: 40 });
});
test('an engine runs as the admin says: frozen wins, power saver draws about ten times a second, in no list it is at full speed', () => {
  const sent = { enginesSave: ['friendOrbit', 'flamePage'], enginesStill: ['flamePage'] };
  assert.deepEqual(['friendOrbit', 'flamePage', 'weekRecap'].map(k => runOf(k, sent)), ['save', 'still', 'full']);
  for (const odd of [undefined, null, 'x', { enginesSave: 'friendOrbit' }]) assert.equal(runOf('friendOrbit', odd), 'full');
  assert.deepEqual([paceOf(true, 40), paceOf(true, 300), paceOf(false, 40)], [90, 300, 40]);
});
test('every engine that moves asks how it may run, under its own name', () => {
  const dir = (d: string): string[] => readdirSync(new URL(d, import.meta.url)).filter(f => f.endsWith('.tsx')).map(f => readFileSync(new URL(d + f, import.meta.url), 'utf8'));
  const all = [...dir('../src/components/engines/'), ...dir('../src/components/'), ...dir('../src/chat/')].join('\n'); const asked = new Set([...all.matchAll(/(?:useEngineRun\('|<Floaters ref=\{fly\} engine=")(\w+)/g)].map(m => m[1]));
  const calm = ['cutoutBorder', 'bounceClip', 'beatCuts', 'duetPlus', 'voiceLooks', 'dailyMoment'];      // social_engines.CALM: nothing in them moves by itself
  assert.deepEqual(ENGINE_KEYS.filter(k => !asked.has(k)), ENGINE_KEYS.filter(k => calm.includes(k))); assert.ok(!all.includes("useStillFor('glow.filter_swipe')"));
});

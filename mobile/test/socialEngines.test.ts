import { test } from 'node:test'; import assert from 'node:assert/strict';
import { valuesOf } from '../src/lib/engineValues'; import { ENGINE_DEFAULTS } from '../src/lib/socialEngines.data';
test('an engine keeps its own value when the server sends nothing or something odd', () => {
  assert.deepEqual(valuesOf('trueFilters', undefined), ENGINE_DEFAULTS.trueFilters);
  const v = valuesOf('trueFilters', { lookAmt: '90', lookGrain: NaN, lookEdges: 40, lookSwipe: false, other: 1 }); assert.deepEqual(v, { lookSwipe: false, lookAmt: 100, lookGrain: 100, lookEdges: 40 });
});

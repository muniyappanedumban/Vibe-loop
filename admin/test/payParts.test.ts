import { test } from 'node:test'; import assert from 'node:assert/strict';
import { partsBody, typedRule } from '../src/payParts.ts';
const R = { least: 99900, count: 3, first: 40, days: 30, wait: 5 };
test('there and back', () => { assert.deepEqual(partsBody(typedRule(R)), { body: R, wrong: '' }); });
test('nothing is made up', () => { assert.deepEqual(partsBody({}), { body: null, wrong: '' }); assert.equal(partsBody({ ...typedRule(R), wait: '' }).body, null); for (const x of [{ count: '1' }, { count: '2.5' }, { least: 'a' }, { days: '90' }] as Record<string, string>[]) { const r = partsBody({ ...typedRule(R), ...x }); assert.equal(r.body, null); assert.ok(r.wrong); } });

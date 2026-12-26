// The form and the server each keep the list of topics. 26 Dec 2026: the form offered "Partnership", the server didn't know it, and every such message was refused.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { TOPICS, validateContact } from '../../server/index.mjs';

test('every topic of the contact form is accepted by the server, and no other', () => {
  const src = readFileSync(new URL('../../src/lib/validation.ts', import.meta.url), 'utf8').split('export const TOPICS')[1].split('] as const')[0];
  const form = [...src.matchAll(/value: '([a-z]+)'/g)].map(m => m[1]);
  assert.ok(form.length >= 8); assert.deepEqual([...TOPICS].sort(), [...form].sort());
  for (const topic of form) assert.deepEqual(validateContact({ name: 'A', email: 'a@b.in', topic, message: 'A message of ten letters.' }).errors, {}, topic);
  assert.equal(validateContact({ name: 'A', email: 'a@b.in', topic: 'nothing', message: 'A message of ten letters.' }).ok, false);
});

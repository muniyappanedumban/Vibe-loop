import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const page = (f: string) => readFileSync(new URL(`../src/pages/${f}.tsx`, import.meta.url), 'utf8'), py = (f: string) => readFileSync(new URL(`../../backend/app/${f}.py`, import.meta.url), 'utf8');

test('ideas: the page offers exactly the states the server takes', () => {
  const server = [.../class StatusIn[\s\S]*?Literal\[(.*?)\]/.exec(py('ideas'))![1].matchAll(/"(\w+)"/g)].map(m => m[1]);
  const here = [.../IDEA_STATUS[^=]*= \[(.*)\];/.exec(page('IdeaBoard'))![1].matchAll(/\['(\w+)'/g)].map(m => m[1]);
  assert.deepEqual(here.sort(), server.sort());
});
test('document versions: every document of the server has a name', () => {
  for (const [, d] of /^DOCS = \((.*?)\)/m.exec(py('consents'))![1].matchAll(/"(\w+)"/g)) assert.match(page('LegalDesk'), new RegExp(`${d}: '`));
});
test('daily reconciliation: 21 in UTC is 02:30 in India', () => {
  const india = new Function('h', `return ${/export const india = \(h: number\) => (.*);/.exec(page('ReconDaily'))![1]}`) as (h: number) => string;
  assert.equal(india(21), '02:30'); assert.equal(india(0), '05:30'); assert.equal(india(18), '23:30');
});

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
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
test('figures: shares and rupees as people write them', () => {
  const src = page('Figures'); const f = (n: string) => new Function('x', `return ${new RegExp(`export const ${n} = \\(\\w+: [^)]*\\) => (.*);`).exec(src)![1].replace(/\bpaise\b/g, 'x')}`);
  assert.equal(f('share')(null), 'Not yet'); assert.equal(f('share')(0.4), '40%'); assert.equal(f('rupees')(12345600), '₹1,23,456');
});
test('no browser pop-ups: questions stand in our own window (Ask.tsx)', () => {
  const dir = new URL('../src/', import.meta.url); const bad: string[] = [];
  for (const f of readdirSync(dir, { recursive: true, encoding: 'utf8' })) if (/\.tsx?$/.test(f) && !f.endsWith('Ask.tsx'))
    readFileSync(new URL(f, dir), 'utf8').split('\n').forEach((l, i) => { if (/(?<![\w.])(?:window\.)?(?:confirm|prompt|alert)\([^)]/.test(l.replace(/\/\/.*|\/\*.*/, ''))) bad.push(`${f}:${i + 1}`); });
  assert.deepEqual(bad, []);
});

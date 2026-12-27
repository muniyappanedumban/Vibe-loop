import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { errorFile, inParts, oneByOne, outcome } from '../src/bulkRun.ts';

const src = new URL('../src/', import.meta.url), text = (f: string) => readFileSync(new URL(f, src), 'utf8');
test('UX 50: one that is refused does not stop the others, and says why', async () => {
  const asked: string[] = []; const a = await oneByOne(['a', 'b', 'c'], async id => { asked.push(id); if (id === 'b') throw new Error('Price is in use'); });
  assert.deepEqual(asked, ['a', 'b', 'c']); assert.deepEqual(a, { done: ['a', 'c'], failed: { b: 'Price is in use' } }); assert.deepEqual(outcome(['a', 'b', 'c'], a).failed, [{ id: 'b', reason: 'Price is in use' }]);
});
test('UX 50: a list longer than the server takes goes in parts; a part that is refused as a whole keeps its reason', async () => {
  const ids = Array.from({ length: 5 }, (_, i) => String(i)), parts: string[][] = [];
  const a = await inParts(ids, 2, async p => { parts.push(p); if (p[0] === '2') throw new Error('Too busy'); return { done: p }; });
  assert.deepEqual(parts, [['0', '1'], ['2', '3'], ['4']]); assert.deepEqual(a, { done: ['0', '1', '4'], failed: { 2: 'Too busy', 3: 'Too busy' } });
  await assert.rejects(inParts(['0'], 2, async () => { throw new Error('No'); }), /No/, 'one part: the window shows it as an error');
  assert.equal((await inParts(ids, 2, async () => ({ waits: 'Sent' }))).waits, 'Sent');
});
test('UX 50: every page that changes many things at once shows the list first', () => {
  for (const f of ['App.tsx', 'pages/AccountLife.tsx', 'pages/SwitchDesk.tsx', 'pages/LaunchControl.tsx', 'pages/NewFilters.tsx', 'pages/WorkPricing.tsx', 'pages/TravelLines.tsx']) assert.equal(text(f).split('<BulkPanel ').length, f === 'pages/SwitchDesk.tsx' ? 3 : 2, f);      // the desk has two: several chosen, and all that is shown
  const pages = ['App.tsx', ...readdirSync(new URL('pages/', src)).filter(f => f.endsWith('.tsx')).map(f => 'pages/' + f)];
  for (const f of pages) { const s = text(f); if (/['"`]\/admin\/[^'"`]*\/bulk['"`]/.test(s)) assert.match(s, /<BulkPanel /, f); assert.doesNotMatch(s, /for \(const (?!\[)\w+ of [^)]*\) *\{? *(?:try \{ *)?await api\(/, `${f}: a loop of saves goes through oneByOne`); }
});
test('the file of what failed: names in quotes, and no cell runs as a formula', () => {
  assert.equal(errorFile([{ name: '=SUM(A1) "x"', id: 'a', reason: 'Gone' }]), '\ufeff"Name","ID","Why it was not changed"\r\n"\'=SUM(A1) ""x""","a","Gone"\r\n');
});
test('closing the window claims nothing: it has already said what was done, what failed and what waits for a second person', () => {
  for (const f of ['App.tsx', ...readdirSync(new URL('pages/', src)).filter(f => f.endsWith('.tsx')).map(f => 'pages/' + f)]) for (const m of text(f).matchAll(/<BulkPanel [\s\S]*?onClose=\{([\s\S]*?)\} \/>/g)) assert.doesNotMatch(m[1], /successfully|'Done/, f);
});

import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { blocks, find, helpShown, shotOf, SHOTS } from '../src/entHelpRules.ts';

const P = [
  { slug: 'ent-branches', title: 'Add and change branches', summary: 'One branch at a time.', body: 'Each branch has a code.\nA branch is open or closed.' },
  { slug: 'ent-bulk-branches', title: 'Add many branches from a file', summary: 'Check the file first.', body: '1. Prepare a CSV file.\n2. Choose Check.\nAn import can be undone for 24 hours.\n1. Download.\n2. Read.' },
  { slug: 'ent-limits', title: 'Limits and spending', summary: 'Why a new company cannot spend yet.', body: 'A monthly spending limit of ₹0. Each branch counts.' },
];

test('shown only when the server lists it', () => { assert.equal(helpShown(['dashboard', 'help']), true); assert.equal(helpShown(['dashboard']), false); assert.equal(helpShown(undefined), false); });
test('numbered lines become steps, a new run starts a new list, the rest are paragraphs', () => {
  assert.deepEqual(blocks(P[1].body), [{ kind: 'steps', items: ['Prepare a CSV file.', 'Choose Check.'] }, { kind: 'text', text: 'An import can be undone for 24 hours.' }, { kind: 'steps', items: ['Download.', 'Read.'] }]);
  assert.deepEqual(blocks('\n\n'), []);
});
test('search needs every word; the title counts most; no words gives every page', () => {
  assert.deepEqual(find(P, '').map(p => p.slug), P.map(p => p.slug));
  assert.deepEqual(find(P, 'branches').map(p => p.slug), ['ent-branches', 'ent-bulk-branches']);
  assert.deepEqual(find(P, 'branch').map(p => p.slug), ['ent-branches', 'ent-bulk-branches', 'ent-limits']);
  assert.deepEqual(find(P, 'file BRANCHES').map(p => p.slug), ['ent-bulk-branches']); assert.deepEqual(find(P, 'refund'), []);
});
test('a picture is named only for a page that has one, every named picture file exists, and the server has that page', () => {
  assert.equal(shotOf('ent-limits', '/ads/'), null); assert.deepEqual(shotOf('ent-map', '/ads'), { src: '/ads/help/ent/map.webp', alt: SHOTS['ent-map'][1] });
  const py = fs.readFileSync(new URL('../../backend/app/enterprise_help.py', import.meta.url), 'utf8');
  for (const [slug, [file]] of Object.entries(SHOTS)) { assert.ok(py.includes(`("${slug}"`), slug); assert.ok(fs.existsSync(new URL(`../public/help/ent/${file}.webp`, import.meta.url)), file); }
});
test('the help area never uses the browser\'s pop-ups and reads only its own route', () => {
  const x = fs.readFileSync(new URL('../src/entHelp.tsx', import.meta.url), 'utf8');
  assert.ok(!/\b(alert|confirm|prompt)\(/.test(x)); assert.deepEqual([...x.matchAll(/api<[^(]*\('([^']+)'/g)].map(m => m[1]), ['/ent/help']);
});

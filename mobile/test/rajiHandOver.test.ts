// Help by RAJI: from every answer, and from every error, a person on our team is one tap away (26 Dec).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { suggestCategory } from '../src/lib/ticketCategory.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
const page = (() => { const s = src('screens/RjiAi.tsx'); const a = s.indexOf('export function RjiSupport('); return s.slice(a, s.indexOf('\nexport function ', a + 10)); })();
test('an answer that did not help, and no answer at all, both lead to our team with what was typed', () => {
  assert.match(page, /navigate\('ContactSupport', \{ module: 'glow', category: suggestCategory\(q\) \?\? undefined, subject: q\.trim\(\)\.slice\(0, 120\), details: q\.trim\(\) \}\)/);
  assert.match(page, /!a\.next\?\.ticket && !a\.ticket \? writeUs\(\) : null/); assert.match(page, /\{!a \? writeUs\(\) : null\}/);
  assert.equal(suggestCategory('I paid twice for my plan'), 'payment');
});
test('a ticket that was sent opens from here, also one RAJI opened itself', () => {
  assert.match(page, /navigate\('SupportTicket', \{ id: a\.ticket\?\.id \}\)/); assert.match(page, /ticket: \{ code: r\.ticket \?\? '', id: r\.id \}/); assert.match(page, /ticket: r\.ticket, contacts/);
});
test('contact lines are rows to tap, never raw data; Help shows the same ones', () => {
  assert.ok(!page.includes('JSON.stringify')); assert.match(page, /<ContactRows channels=\{a\.contacts\} \/>/); assert.match(src('screens/Hub.tsx'), /<ContactRows channels=\{ch\} \/>/);
});

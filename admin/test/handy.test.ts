// Handy answers in the admin panel: the same book as the app, the staff answers on top, and the server's list of names.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
import { BOOK, byId, listing } from '../src/handy/book.ts'; import { faults } from '../src/handy/lib/check.ts'; import { answer, first } from '../src/handy/lib/index.ts'; import { bodyOf, fits, NEW, NONE, numOf, rulesLine, running, whyLine } from '../src/handy/desk.ts';
const at = (p: string) => new URL(p, import.meta.url); const read = (p: string) => readFileSync(at(p), 'utf8');

test('the panel and the app have the same book; only desk.ts is the panel’s own', () => {
  const app = readdirSync(at('../../mobile/src/handy/lib')).sort(), here = readdirSync(at('../src/handy/lib')).filter(f => f !== 'desk.ts').sort();
  assert.deepEqual(here, app); for (const f of app) assert.equal(read(`../src/handy/lib/${f}`), read(`../../mobile/src/handy/lib/${f}`), `${f}: copy it again from mobile/src/handy/lib`);
});
test('numbers are written by the app’s own file, copied here as it is (mobile/src/lib/locale.ts)', () => assert.equal(read('../src/lib/locale.ts'), read('../../mobile/src/lib/locale.ts')));
test('240 answers in 24 sections of ten, 138 of them new to people', () => {
  assert.equal(BOOK.length, 240); assert.equal(byId.size, 240); const n = new Map<string, number>(); BOOK.forEach(x => n.set(x.sec, (n.get(x.sec) ?? 0) + 1)); assert.equal(n.size, 24); assert.ok([...n.values()].every(x => x === 10)); assert.equal(BOOK.filter(x => x.uniq).length, 138);
});
test('the server knows the same names (run scripts/handy-list.mjs after a change)', () => { assert.deepEqual(JSON.parse(read('../../backend/app/data/handy.json')), JSON.parse(JSON.stringify(listing()))); });
test('the answers for staff hold with any input', () => {
  const bad: string[] = [], still: string[] = []; for (const x of BOOK.filter(q => q.how === 'staff')) { const r = faults(x); bad.push(...r.bad.map(b => `${x.id} ${b}`)); still.push(...r.still.map(b => `${x.id}: ${b}`)); } assert.deepEqual(bad, []); assert.deepEqual(still, []);
});
const KNOWN: [string, Record<string, unknown>, RegExp][] = [
  ['fast-weakest-link', { a: 'A 99, B 99' }, /98\.01%/], ['admin-same-case-same-answer', { a: 'h h; k k; h h; k k' }, /They agree/], ['video-even-loudness', { a: '-14' }, /All play at -14/], ['safe-look-alike-names', { a: 'loopvib', b: 'priya.k' }, /different name/],
  ['video-flash-guard', { a: '10 90 10 90 10 90 10 90 ' + '50 '.repeat(190), f: 10 }, /^4 flashes .*Over 3/], ['video-flash-guard', { a: '10 90 10 90', f: 10 }, /Not over 3/], ['admin-what-a-switch-costs', { a: 'Search 40000 .4' }, /^₹480 a month/],
  ['raji-smallest-helper', { x: 'Sometimes I feel sad after 3 exercises', b: 90 }, /by itself/], ['raji-smallest-helper', { x: 'What time is it' }, /Fixed rule/], ['safe-look-alike-names', { a: '777', b: '888' }, /different name/],
  ['web-lost-link-walker', { a: '/shop/, /contact#map, https://example.com/x', b: '/shop, /contact' }, /Every link works/], ['web-right-language-first', { a: 'ta; q=0, hi; q=0.5', b: 'ta, hi' }, /^Hindi/], ['move-whose-turn-to-earn', { a: 'Ravi 1,640 5; Meena 300 4' }, /^Meena/],
];
test('answers for staff that are known', () => {
  for (const [id, v, re] of KNOWN) { const x = byId.get(id)!; const o = answer(x, { ...first(x), ...v }); assert.match([o.big, o.sub, (o.l ?? []).join('; ')].join(' | '), re, id); }
  const o = answer(byId.get('web-count-without-watching')!, { v: 40000 }); assert.ok(+o.sub.match(/[\d.]+/)![0] < 8);
});
test('days that are over, a rule that is only a number, and one reason for three kinds of phone', () => {
  const x = BOOK[0], day = 86_400_000, r = { ...NEW, on: true, days: 7, since: 1000 }, n = { label: 'Buzzes a day', usual: 5, least: 1, most: 20 }; assert.equal(running(r, 7 * day), true); assert.equal(running(r, 8 * day), false);
  assert.equal(fits(x, r, false, { ...NONE, state: 'on' }, 8 * day), false); assert.equal(fits(x, r, false, { ...NONE, state: 'off' }, 8 * day), true); assert.equal(fits(x, { ...NEW, num: 8 }, false, { ...NONE, state: 'rules' }, 0, n), true); assert.equal(fits(x, { ...NEW, own: false }, false, { ...NONE, state: 'rules' }, 0, n, true), false);
  assert.equal(whyLine({ android: '', ios: '', web: '' }), 'Sees it'); assert.match(whyLine({ android: '', ios: '', web: 'place' }), /^Android and iPhone: Sees it\. Web app: Not open here/);
});
test('the one number of an answer: between the least and the most, and empty means the usual one', () => {
  const n = { label: 'Buzzes a day', usual: 5, least: 1, most: 20 }; assert.deepEqual(['', '5', '0', '7', '99', 'x'].map(v => numOf(v, n)), [0, 0, 1, 7, 20, 0]);
  assert.equal(rulesLine({ ...NEW, num: 7 }, [], n), 'Buzzes a day: 7'); assert.equal(rulesLine({ ...NEW, num: 5 }, [], n), ''); assert.equal(bodyOf({ ...NEW, num: 7 }, 'a reason').num, 7);
  const py = read('../../backend/app/handy_keys.py'); for (const id of [...py.matchAll(/^    "([a-z-]+)": \("/gm)].map(m => m[1])) assert.ok(byId.has(id), id);
});

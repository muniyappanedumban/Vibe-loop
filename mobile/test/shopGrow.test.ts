import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { ASKED, DOORS, bar, doorOf, planOver, postWith, weekNow, type Plan, type Week } from '../src/shop/growRules.ts';
const wk = (n: number, from: string, to: string, x: Partial<Week> = {}): Week => ({ n, from, to, topic: 'ask', product: null, festival: null, text: '', lang: null, by: null, done: false, missing: false, changed: false, ...x });
const read = (f: string) => readFileSync(new URL('../' + f, import.meta.url), 'utf8');
test('only a word of the list counts, and the server has the same list', () => {
  assert.equal(doorOf('qr'), 'qr'); for (const x of ['', 'QR', 'a neighbour', undefined, 4, {}]) assert.equal(doorOf(x), null);
  const py = /Word = Literal\[(.*?)\]/.exec(read('../backend/app/shop_doors.py'))![1].match(/\w+/g)!; assert.deepEqual([...py].sort(), [...DOORS].sort()); assert.ok(ASKED.every(d => DOORS.includes(d)));
});
test('bars: the longest is full, the smallest still seen', () => { const r = [{ people: 200 }, { people: 1 }]; assert.equal(bar(200, r), 100); assert.equal(bar(1, r), 4); });
test('the week that opens: this one, else the first not done', () => {
  const weeks = [wk(1, '2026-12-21', '2026-12-27', { done: true }), wk(2, '2026-12-28', '2027-01-03')]; const p = (today: string): Plan => ({ from: '2026-12-21', today, weeks });
  assert.equal(weekNow(p('2026-12-27')), 1); assert.equal(weekNow(p('2027-02-01')), 2); assert.equal(weekNow({ ...p('x'), weeks: [] }), null); assert.equal(planOver(p('2027-01-03')), false); assert.equal(planOver(p('2027-01-04')), true);
});
test('a text by RAJI says so on the post, the others do not; nothing here posts', () => {
  assert.deepEqual(postWith(wk(1, '', '', { text: 'a', by: 'raji' })), { text: 'a', aiMade: true }); assert.deepEqual(postWith(wk(1, '', '', { text: 'a', by: 'words' })), { text: 'a' });
  const s = read('src/shop/StoreGrow.tsx'); assert.ok(!/'\/posts|\/rji\/posts/.test(s)); assert.ok(/goTo\(navigation, 'NewPost'/.test(s));
});

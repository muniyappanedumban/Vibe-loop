import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { ASKED, DOORS, bar, doorOf } from '../src/shop/growRules.ts';
const read = (f: string) => readFileSync(new URL('../' + f, import.meta.url), 'utf8');
test('only a word of the list counts, and the server has the same list', () => {
  assert.equal(doorOf('qr'), 'qr'); for (const x of ['', 'QR', 'a neighbour', undefined, 4, {}]) assert.equal(doorOf(x), null);
  const py = /Word = Literal\[(.*?)\]/.exec(read('../backend/app/shop_doors.py'))![1].match(/\w+/g)!; assert.deepEqual([...py].sort(), [...DOORS].sort()); assert.ok(ASKED.every(d => DOORS.includes(d)));
});
test('bars: the longest is full, the smallest still seen', () => { const r = [{ people: 200 }, { people: 1 }]; assert.equal(bar(200, r), 100); assert.equal(bar(1, r), 4); });
test('nothing here posts: the plan opens the ordinary new-post page, and RAJI\'s text says so on the post', () => { const s = read('src/screens/BizContentPlan.tsx'); assert.ok(!/'\/posts|\/rji\/posts/.test(s)); assert.ok(/navigate\('NewPost', by === 'model' \? \{ text: t, aiMade: true \}/.test(s)); });

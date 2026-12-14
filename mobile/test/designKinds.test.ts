// Design maker: the four kinds, where the words go, and that nothing leaves the sheet.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { KINDS, KIND_ORDER, LOOKS, layout, lookOf, pixels, ready, fileName } from '../src/lib/designKinds.ts';

const LONG = 'A very long line of words that goes on and on and on, far past what one line of a small card can ever hold without help. '.repeat(8);
test('four kinds, each with its fields; no colour is green', () => {
  assert.deepEqual(KIND_ORDER, ['resume', 'invitation', 'card', 'photo']);
  for (const k of KIND_ORDER) assert.ok(KINDS[k].fields.some(f => f.key === KINDS[k].need), k);
  for (const l of LOOKS) for (const c of [l.bg, l.ink, l.soft, l.accent]) { const [r, g, b] = [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)); assert.ok(!(g > r + 20 && g > b + 20), `${l.key} ${c}`); }
  assert.equal(lookOf('nope').key, 'sky');
});
test('every word stays on the sheet, however much is typed', () => {
  for (const k of KIND_ORDER) { const v = Object.fromEntries(KINDS[k].fields.map(f => [f.key, f.lines ? `${LONG}\n${LONG}\n${LONG}\n${LONG}\n${LONG}\n${LONG}\n${LONG}\n${LONG}\n${LONG}` : LONG]));
    for (const o of layout(k, v, LOOKS[0])) { assert.ok(o.y >= 0 && o.y <= KINDS[k].h, `${k} y ${o.y}`); if (o.t === 'text') assert.ok(o.text.length <= 90, `${k} "${o.text}"`); } }
});
test('an empty design still draws; it can be saved only with its first line, and a photo card with its photo', () => {
  for (const k of KIND_ORDER) assert.ok(layout(k, {}, LOOKS[4]).length >= 2);
  assert.equal(ready('resume', {}, false), false); assert.equal(ready('resume', { name: 'Asha Nair' }, false), true);
  assert.equal(ready('photo', { title: 'Happy Onam' }, false), false); assert.equal(ready('photo', { title: 'Happy Onam' }, true), true);
  assert.ok(layout('photo', { title: 'Happy Onam' }, LOOKS[0]).some(o => o.t === 'photo'));
});
test('a resume is saved large enough to print; the file name is safe in any language', () => {
  assert.deepEqual(pixels('resume'), { width: 1260, height: 1782 });
  assert.equal(fileName('resume', { name: 'Asha Nair / CV' }), 'resume-asha-nair-cv'); assert.equal(fileName('card', { name: 'ആശ നായർ' }).startsWith('visiting-card-'), true); assert.equal(fileName('invitation', {}), 'invitation-design');
});
test('the screen counts a design once, asks before paying, and takes the photo only from the gallery', () => {
  const s = readFileSync(new URL('../src/screens/DesignMaker.tsx', import.meta.url), 'utf8');
  assert.match(s, /if \(!counted\.current\) \{ const now = await call<any>\('POST', '\/maker\/use'/); assert.match(s, /askFrom\(e\?\.status, e\?\.body\)/);
  assert.match(s, /pickMedia\('gallery', 'images'\)/); assert.doesNotMatch(s, /coming soon/i);
});

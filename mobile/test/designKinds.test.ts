// Design maker: the four kinds, where the words go, and that nothing leaves the sheet.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { KINDS, KIND_ORDER, LOOKS, layout, lookOf, pixels, ready, fileName } from '../src/lib/designKinds.ts';

const LONG = 'A very long line of words that goes on and on and on, far past what one line of a small card can ever hold without help. '.repeat(8);
test('four kinds, each with its fields; no colour is green', () => {
  assert.deepEqual(KIND_ORDER, ['resume', 'invitation', 'card', 'photo', 'compare']);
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

import { slidesOf, slideOps, SLIDE, SLIDES_MAX } from '../src/lib/designKinds.ts';
test('story slides: an empty line starts a slide, the first line is the heading, ten at most, and every word is the person\'s own', () => {
  const s = slidesOf('Our shop\nOpened in 2019 on Market Road.\nTwo people then.\n\n\nToday\n\nA very long single line that has no heading at all and simply runs on as the body of its slide.');
  assert.deepEqual(s[0], { title: 'Our shop', body: 'Opened in 2019 on Market Road. Two people then.' }); assert.deepEqual(s[1], { title: 'Today', body: '' }); assert.equal(s[2].title, '');
  assert.equal(slidesOf(Array.from({ length: 30 }, (_, i) => `Part ${i}`).join('\n\n')).length, SLIDES_MAX); assert.deepEqual(slidesOf('  \n \n'), []);
  for (const sl of [...s, { title: LONG, body: LONG }]) for (const o of slideOps(sl, 0, 3, LOOKS[0], LONG)) { assert.ok(o.y >= 0 && o.y <= SLIDE.h, `y ${o.y}`); if (o.t === 'text') assert.ok(o.text.length <= 46); }
  const src = readFileSync(new URL('../src/screens/StoryMaker.tsx', import.meta.url), 'utf8'); assert.match(src, /tool: 'story'/); assert.doesNotMatch(src, /rji|coming soon/i); assert.match(src, /\{st\?\.raji\?\.story \? <RajiDraft /); assert.equal(src.match(/<RajiDraft/g)!.length, 1);      // drafts only where the server says so
});
test('two things side by side: both names are needed, at most five lines each, nothing leaves the sheet', () => {
  assert.equal(ready('compare', { one: 'Cotton' }, false), false); assert.equal(ready('compare', { one: 'Cotton', two: 'Linen' }, false), true);
  const ops = layout('compare', { title: 'Which is for me?', one: 'Cotton', two: 'Linen', onelines: 'a1\na2\na3\na4\na5\na6', twolines: 'Cool in the heat', end: 'Both wash well' }, LOOKS[0]); const t = ops.filter(o => o.t === 'text').map(o => (o as any).text);
  assert.ok(t.includes('a5') && !t.includes('a6') && t.includes('Cotton') && t.includes('Linen')); assert.ok(ops.every(o => !('y' in o) || (o.y >= 0 && o.y <= KINDS.compare.h)));
});

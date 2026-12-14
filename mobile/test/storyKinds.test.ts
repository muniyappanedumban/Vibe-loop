import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { comicOf, leftOut, mapOf, quizOf, STORY_KINDS, storyPages, timelineOf, wasCut } from '../src/lib/storyKinds.ts';
import { LOOKS, SLIDE, SLIDES_MAX } from '../src/lib/designKinds.ts';
const L = LOOKS[0], LONG = 'നമസ്കാരം വളരെ നീണ്ട ഒരു വാചകം ' .repeat(12).trim();
test('map: the first line is the idea, "Part: one, two" has its points', () => { assert.deepEqual(mapOf('Trip\nFood: rice, fish\nWho comes').branches, [{ name: 'Food', leaves: ['rice', 'fish'] }, { name: 'Who comes', leaves: [] }]); assert.deepEqual(mapOf('T\nBudget: ₹8,000 for all, tips').branches[0].leaves, ['₹8,000 for all', 'tips']); assert.equal(storyPages('map', ['Idea', ...Array.from({ length: 7 }, (_, i) => `P${i}`)].join('\n'), L, '').length, 2); });
test('timeline: a date, then what happened; a clock time is not cut at its colon', () => {
  assert.deepEqual(timelineOf('Our day\n10:30 - Tea\n2019: Shop\n12 March 2020 – Moved'), { title: 'Our day', events: [{ when: '10:30', what: 'Tea' }, { when: '2019', what: 'Shop' }, { when: '12 March 2020', what: 'Moved' }] });
  assert.deepEqual(timelineOf('Well-known place opened').events, [{ when: '', what: 'Well-known place opened' }]); });
test('quiz: one right answer, two to four answers; a part that is not a question is named; the answers come last', () => {
  const q = quizOf('One?\nA\n*B\n\nNo star?\nA\nB\n\nTwo stars?\n*A\n*B\n\nOnly one\n*A'); assert.deepEqual(q.questions, [{ q: 'One?', answers: ['A', 'B'], right: 1 }]); assert.deepEqual(q.wrong, [2, 3, 4]);
  const p = storyPages('quiz', 'One?\nA\n*B', L, ''); assert.equal(p.length, 2); assert.ok(!JSON.stringify(p[0]).includes('*')); assert.ok(p[1].some(o => o.t === 'text' && o.text === '1  B')); });
test('comic: a name speaks, other lines are told, the same name is the same person, a third speaker is said to be too many', () => {
  const c = comicOf('Morning\nAsha: Hi\nRavi: Hello!\nMeena: Wait\n\nAsha: Go'); assert.deepEqual(c.panels[0], { told: 'Morning', says: [{ who: 'Asha', words: 'Hi' }, { who: 'Ravi', words: 'Hello!' }] }); assert.deepEqual(c.crowded, [1]); assert.equal(c.people[0], 'Asha'); });
test('whatever is typed, every word and shape stays on the sheet, at most ten sheets, and what is cut or left out is known', () => {
  const texts = ['', '\n\n', LONG, Array.from({ length: 80 }, (_, i) => `${LONG}${i}: ${LONG}, ${LONG}`).join('\n'), Array.from({ length: 40 }, (_, i) => `Q${i} ${LONG}\n*${LONG}\n${LONG}\n${LONG}\n${LONG}`).join('\n\n'), Array.from({ length: 40 }, () => `${LONG}\nA: ${LONG}\nB: ${LONG}?`).join('\n\n')];
  for (const k of STORY_KINDS) for (const t of texts) { const ps = storyPages(k, t, L, LONG); assert.ok(ps.length <= SLIDES_MAX, `${k} ${ps.length}`);
    for (const p of ps) for (const o of p) { if (o.t === 'path') { for (const n of o.d.match(/-?\d+(\.\d+)?/g)!) assert.ok(+n >= -30 && +n <= SLIDE.h + 30, `${k} ${o.d}`); continue; } assert.ok(o.x >= 0 && o.x <= SLIDE.w && o.y >= 0 && o.y <= SLIDE.h, `${k} ${JSON.stringify(o)}`); if (o.t === 'rect') assert.ok(o.y + o.h <= SLIDE.h && o.x + o.w <= SLIDE.w, `${k} ${JSON.stringify(o)}`); } }
  assert.equal(leftOut('quiz', texts[4]), 32); assert.equal(leftOut('slides', 'a'), 0); assert.ok(wasCut(storyPages('quiz', texts[4], L, ''), texts[4])); assert.ok(!wasCut(storyPages('slides', 'Wait…', L, ''), 'Wait…')); });
test('the screen offers only what the server switched on, counts before it makes, and writes nothing for the person', () => { const s = readFileSync(new URL('../src/screens/StoryMaker.tsx', import.meta.url), 'utf8');
  assert.match(s, /STORY_KINDS\.filter\(k => k === 'slides' \|\| outs\[k as 'map'\] === true\)/); assert.match(s, /st\?\.video \?/); assert.ok(s.indexOf("'/maker/use'") < s.indexOf("'/maker/story/video'")); });

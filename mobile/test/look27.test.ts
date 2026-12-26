import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { openSets, ownSet, PRINT_IDS, printOf } from '../src/engines/printRules.ts'; import { arcOf, DAY, near, pull, skyOf, spot } from '../src/engines/arcRules.ts';
const NOW = Date.UTC(2026, 11, 26, 14), H = 3_600_000, file = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('a print belongs to the @name: always the same, whatever the writing, and another for another name', () => {
  const a = printOf('@Meera.Loops', 'loopvib'); assert.deepEqual(a, printOf(' meera.loops', 'loopvib')); assert.equal(ownSet('@Meera.Loops'), ownSet('meera.loops'));
  const all = new Set(Array.from({ length: 300 }, (_, i) => JSON.stringify(printOf('user' + i, 'loopvib')))); assert.equal(all.size, 300);
  assert.ok(new Set(Array.from({ length: 200 }, (_, i) => ownSet('user' + i))).size === PRINT_IDS.length, 'every colour set is somebody\'s'); assert.ok(printOf('மீரா', 'sky').lines.length && printOf('', 'sky').fills.length);
});
test('a print is few shapes, inside its size, with no broken number', () => {
  for (let i = 0; i < 60; i++) { const p = printOf('n' + i, PRINT_IDS[i % 12]!, 10, 6), n = p.fills.length + p.lines.length + p.dots.length; assert.ok(n <= 12, String(n)); assert.equal(p.w, 400); assert.equal(p.h, 240); assert.ok(!/NaN|undefined|Infinity/.test(JSON.stringify(p))); }
});
test('only the colours staff left open; none left counts as all', () => { for (let i = 0; i < 50; i++) assert.ok(['sky', 'ice'].includes(ownSet('u' + i, ['sky', 'ice']))); assert.equal(openSets([]).length, 12); assert.equal(openSets(['gone']).length, 12); });
test('stories stand in the order of their hour, apart from each other, and the hour stays true', () => {
  const l = [1, 1.1, 1.2, 5, 23.9, 0].map(h => ({ at: NOW - h * H })), { on, left } = arcOf(l, NOW, 8); assert.equal(on.length, 6); assert.equal(left, 0);
  on.forEach((o, i) => { assert.equal(o.at, o.x.at); assert.ok(o.f >= 0 && o.f <= 1); if (i) assert.ok(o.at >= on[i - 1]!.at && o.f - on[i - 1]!.f > 0.12); });
  assert.equal(on[5]!.f, 1); assert.ok(on[0]!.f < 0.01);
});
test('twelve at the same minute still fit, the newest stay, nobody is lost without a word', () => {
  const r = arcOf(Array.from({ length: 20 }, (_, i) => ({ at: NOW - i * 1000 })), NOW, 12); assert.equal(r.on.length, 12); assert.equal(r.left, 8); assert.equal(r.on[11]!.at, NOW); assert.ok(r.on.every((o, i) => !i || o.f - r.on[i - 1]!.f > 0.08));
  const old = arcOf([{ at: NOW - DAY - 1 }, { at: NOW + H }, { at: NOW - H }], NOW, 8); assert.equal(old.on.length, 1); assert.equal(old.left, 2); assert.deepEqual(arcOf([], NOW, 8), { on: [], left: 0 });
});
test('the finger and the ring agree, also outside the ring', () => { for (let f = 0; f <= 1; f += 0.05) { const [x, y] = spot(f); assert.ok(Math.abs(pull(x, y) - f) < 1e-9 && x > 0.08 && x < 0.92 && y > 0.1 && y < 0.7); } assert.equal(pull(-3, 5), 0); assert.equal(pull(3, 5), 1); assert.equal(near([{ f: 0 }, { f: 0.5 }, { f: 1 }], 0.6), 1); });
test('white words can be read on the sky of every hour', () => {
  const lum = (c: string) => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i]!, 0);
  for (let h = 0; h < 24; h += 0.5) for (const c of skyOf(h)) assert.ok(1.05 / (lum(c) + 0.05) >= 3, `${h} ${c}`); assert.deepEqual(skyOf(0), skyOf(23));
});
test('off means as before: the row, the cover and the card keep their old parts', () => {
  assert.match(file('screens/Social.tsx'), /return arc \? <DayArc navigation=\{navigation\} row=\{row\} \/> : row;/); assert.match(file('components/ProfileHero.tsx'), /ground = paint \? plain : <PrintOr/); assert.match(file('engines/LoopPrint.tsx'), /useSwitch\('loopPrint'\)/); assert.match(file('components/ShareProfileCard.tsx'), /print \? <MyCardArt/);
});

// The 3D story (owner's yes 16 Dec 2026): words are read by fixed rules and never made up, and every design, shape and film size is one the server takes.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DESIGNS, EMPTY, SHAPES, change, dayOk, filmSize, missing, partsOf, readWords, stopsOf, timeOk, wordTimes3, wordsOn, type ShapeId } from '../src/lib/story3d.ts';
import { HOURS, buildPlace, camOf, filmView } from '../src/lib/scene3d.ts';
import { PATTERNS, patternMask, patternPath } from '../src/lib/scenePatterns.ts';

const ALL = DESIGNS.map(d => d.id); const now = new Date(2026, 11, 16); const py = readFileSync(new URL('../../backend/app/story3d.py', import.meta.url), 'utf8');

test('a sentence fills in only what it says', () => {
  const r = readWords('Wedding of Arjun and Meera on 12 February 2027 at 7:30 pm in Madurai', ALL, now);
  assert.deepEqual([r.design, r.title, r.day, r.time, r.place], ['temple', 'Arjun & Meera', '2027-02-12', '19:30', 'Madurai']);
  const b = readWords('something nice please', ALL, now); assert.deepEqual(b, {});
  assert.equal(readWords('a wedding', ALL.filter(x => x !== 'temple'), now).design, undefined);      // a design that is off is never chosen
  assert.equal(readWords('party on 3 March', ALL, now).day, '2027-03-03'); assert.equal(readWords('on 31 February 2027', ALL, now).day, undefined);
});
test('RAJI changes one thing in plain words, or says it did not understand', () => {
  assert.deepEqual(change('Make it night', ALL, PATTERNS), { hour: 'night' }); assert.deepEqual(change('Use the Lotus pattern', ALL, PATTERNS), { pattern: 'Lotus' }); assert.deepEqual(change('Wide banner', ALL, PATTERNS), { shape: 'home' });
  assert.equal(change('hmm', ALL, PATTERNS), null);
});
test('only the title is needed, unless the admin asks for more', () => {
  assert.deepEqual(missing(EMPTY, []), ['title']); assert.deepEqual(missing({ ...EMPTY, title: 'A' }, []), []); assert.deepEqual(missing({ ...EMPTY, title: 'A' }, ['date', 'photo']), ['date', 'photo']);
  assert.ok(dayOk('') && dayOk('2028-02-29') && !dayOk('2027-02-29') && !dayOk('12/2/2027') && timeOk('19:30') && !timeOk('25:00'));
});
test('the app and the server have the same designs, patterns, shapes and sizes', () => {
  for (const d of ALL) assert.ok(py.includes(`"${d}": "`), d); for (const p of PATTERNS) assert.ok(py.includes(`"${p}"`), p); assert.equal(DESIGNS.length, 12); assert.equal(PATTERNS.length, 12);
  for (const [k, [w, h]] of Object.entries(SHAPES)) { assert.ok(py.includes(`"${k}": (${w}, ${h})`), k); const f = filmSize(k as ShapeId); assert.ok(f.w >= 200 && f.w <= 1080 && f.h >= 200 && f.h <= 1920 && f.w % 2 === 0 && f.h % 2 === 0, `${k} ${f.w}x${f.h}`); }
});
test('each place builds at each hour, with five views and a film through them', () => {
  for (const d of ALL) for (const h of HOURS) { const p = buildPlace(d, h, 2); assert.ok(p.city.count > 300 && p.views.length === 5, d); for (const f of [0, 0.5, 0.999]) assert.ok(filmView(p.views, [0, 1, 4], f, f * 10).every(Number.isFinite)); assert.ok(camOf(p.views[0], 9 / 16)); }
});
test('the words stay on the sheet, and each part has its time', () => {
  const s = { ...EMPTY, title: 'Arjun & Meera and both their families', line: 'invite you to celebrate their wedding', day: '2027-02-12', place: 'Madurai' }; assert.deepEqual(partsOf(s), ['title', 'when', 'around', 'end']); assert.deepEqual(stopsOf(s), [0, 2, 3, 4]);
  for (const shape of Object.keys(SHAPES) as ShapeId[]) for (const k of partsOf(s)) { const x = wordsOn({ ...s, shape }, k, 'Friday, 12 February 2027', '@asha'); for (const o of x.ops) if (o.t === 'text') assert.ok(o.y > 0 && o.y < x.h, `${shape} ${k} ${o.y} of ${x.h}`); }
  const t = wordTimes3(4, 20); assert.equal(t.length, 4); t.forEach((x, i) => assert.ok(x.end > x.start && (!i || x.start >= t[i - 1].end) && x.end <= 20));
});
test('every pattern draws something', () => { for (const p of PATTERNS) { assert.ok(patternPath(p, 44).startsWith('M') || p === 'Plain', p); assert.equal(patternMask(p, 64).length, 4096); } });

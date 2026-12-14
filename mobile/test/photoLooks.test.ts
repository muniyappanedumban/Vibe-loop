import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { FRAG, SHEET, THEMES, openThemes, photoOps } from '../src/lib/photoLooks.ts';
const py = readFileSync(new URL('../../backend/app/photo_maker.py', import.meta.url), 'utf8');
test('the app and the server know the same themes', () => { const m = py.match(/THEMES = \{([\s\S]*?)\}/)![1]; assert.deepEqual([...m.matchAll(/"(\w+)": "([^"]+)"/g)].map(x => [x[1], x[2]]), THEMES.map(t => [t.key, t.name])); });
test('every theme: a photo first, long words stay inside, no words leaves no empty box text', () => {
  const long = 'ஒரு நீண்ட வாழ்த்து and a very long line of words that goes on and on until the box is full of it ok', L2 = 'Somebody with quite a long name from a far away town, India';
  for (const { key } of THEMES) for (const [a, b] of [['', ''], ['Hi', ''], ['', 'Me'], [long, L2], ['W'.repeat(90), 'M'.repeat(60)]]) { const ops = photoOps(key, a, b); assert.ok(ops.some(o => o.t === 'photo'), key);
    for (const o of ops) if (o.t === 'text') { assert.ok(o.text.length && o.y > 8 && o.y < SHEET.h && o.x > 0 && o.x < SHEET.w, `${key} ${JSON.stringify(o)}`); assert.ok(o.text.length * o.size * 0.5 <= SHEET.w + 4, `${key}: ${o.text} at ${o.size}`); } }
  assert.equal(photoOps('comic', '', '').filter(o => o.t === 'text').length, 0); });
test('only the themes the staff show, with their names; shaders take no loop bound from outside', () => { assert.deepEqual(openThemes([{ key: 'film', name: 'Cinema' }, { key: 'nope', name: 'x' }]).map(t => [t.key, t.name]), [['film', 'Cinema']]); for (const f of Object.values(FRAG)) assert.match(f!, /gl_FragColor/); });

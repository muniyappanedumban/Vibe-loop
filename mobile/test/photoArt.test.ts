import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { ARTS, ART_GROUPS, artFrag, artOf, artUniforms, pressWord } from '../src/lib/photoArt'; import { isNewKey } from '../src/lib/newLooks'; import { LiveShot } from '../src/lib/liveShot';

test('44 photo filters, each once, none with the name or id of a colour look', () => {
  assert.equal(ARTS.length, 44); assert.equal(ARTS.filter(a => a.group === 'Modern').length, 14); assert.equal(new Set(ARTS.map(a => a.id)).size, 44); assert.equal(new Set(ARTS.map(a => a.name)).size, 44);
  for (const a of ARTS) { assert.ok((ART_GROUPS as readonly string[]).includes(a.group)); assert.ok(!isNewKey(a.id)); assert.ok(a.own.min <= a.own.v && a.own.v <= a.own.max && a.own.step > 0, a.id); assert.ok(a.does.length > 8); }
});
test('the server has the same list', () => {
  const d = JSON.parse(readFileSync(new URL('../../backend/app/data/new_looks.json', import.meta.url), 'utf8'));
  assert.deepEqual(d.arts, ARTS.map(a => [a.id, a.name, a.group, a.does, a.own.label, a.own.min, a.own.max, a.own.step, a.own.v]));
});
test('every shader is whole and asks only for what the phone sends', () => {
  for (const a of ARTS) { const f = artFrag(a.id, 'LOOP'); assert.equal(f.split('{').length, f.split('}').length, a.id); assert.ok(f.includes('gl_FragColor'));
    const asked = [...f.matchAll(/uniform (?:float|vec2|sampler2D) (\w+)/g)].map(m => m[1]); const sent = new Set(['t', 'px', 'm', ...Object.keys(artUniforms(a))]); for (const u of asked) assert.ok(sent.has(u), `${a.id} asks for ${u}`); }
  assert.throws(() => artFrag('nothing'));
});
test('a word for Letter press can never reach the shader as code', () => { assert.equal(pressWord('hi; } void'), 'HIVOID'); assert.equal(pressWord('தமிழ்'), 'LOOPVIB'); assert.equal(pressWord('a'.repeat(40)).length, 12); });
test('strength and the own control stay inside their limits', () => { const a = artOf('armango')!; assert.equal(artUniforms(a, 7).A, 1); assert.equal(artUniforms(a, -1).A, 0); assert.equal(artUniforms(a, 1, 9999).v, a.own.max); assert.equal(artUniforms(a, 1, null).v, a.own.v); });
test('a made photo only takes the place of the one it was made from', () => {
  const l = new LiveShot(); l.startCapture(); l.captured('a'); assert.equal(l.swap('x', 'b'), false); assert.equal(l.swap('a', 'b'), true); assert.equal(l.state.shot?.uri, 'b');
  const t = l.startMagic('dream'); assert.equal(l.swap('b', 'c'), false); l.endMagic(t!, '/m'); assert.equal(l.swap('b', 'c'), true); assert.equal(l.state.shot?.magicUrl, null);
  l.startSend(l.state.shot); assert.equal(l.swap('c', 'd'), false);
});

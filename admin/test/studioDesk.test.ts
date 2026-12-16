import test from 'node:test';
import assert from 'node:assert/strict';
import { film, limitOf, withFilm, withPart } from '../src/studioDesk.ts';

test('one value changes, everything else in the layer stays', () => {
  const l = { features: { calls: true }, studioTools: { gif: { on: false }, project: { maxMin: 5, parts: { brand: false } } } };
  assert.deepEqual(withPart(l, 'shorts', false), { features: { calls: true }, studioTools: { gif: { on: false }, project: { maxMin: 5, parts: { brand: false, shorts: false } } } });
  assert.deepEqual(withPart(l, 'brand', undefined), { features: { calls: true }, studioTools: { gif: { on: false }, project: { maxMin: 5 } } });
  assert.deepEqual(film(withFilm(l, { maxMin: undefined })!), { parts: { brand: false } }); assert.equal(l.studioTools.project.maxMin, 5);
  assert.equal(withFilm({ studioTools: { project: { maxMin: 3 } } }, { maxMin: undefined }), null); assert.deepEqual(withPart(undefined, 'help', true), { studioTools: { project: { parts: { help: true } } } });
});
test('limits: empty takes it out, wrong numbers are said', () => { assert.deepEqual(limitOf('maxMin', ''), {}); assert.deepEqual(limitOf('maxMin', '12'), { v: 12 }); assert.ok(limitOf('maxMin', '61').bad && limitOf('perDay', '1.5').bad && limitOf('atOnce', 'x').bad); });

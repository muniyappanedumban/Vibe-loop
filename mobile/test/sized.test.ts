import test from 'node:test'; import assert from 'node:assert/strict';
import { sizedUrl } from '../src/lib/sized';
const A = 'https://a.test';
test('a picture is asked for in the size it is shown', () => {
  assert.equal(sizedUrl(`${A}/media/ab1.jpg`, A, 40, 3), `${A}/media/ab1.jpg?w=160`);
  assert.equal(sizedUrl(`${A}/media/ab1.jpg?exp=1&sig=aa`, A, 360, 2), `${A}/media/ab1.jpg?exp=1&sig=aa&w=720`);
  assert.equal(sizedUrl(`${A}/media/ab1.jpg`, A, 900, 3), `${A}/media/ab1.jpg`);
});
test('everything else stays as it is', () => {
  for (const u of ['file:///x.jpg', 'https://b.test/media/a.jpg', `${A}/media/a.gif`, `${A}/media/a.mp4`, `${A}/x/a.jpg`, `${A}/media/a.jpg?w=160`, '']) assert.equal(sizedUrl(u, A, 100, 2), u);
});

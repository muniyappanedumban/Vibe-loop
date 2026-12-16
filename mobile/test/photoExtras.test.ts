import test from 'node:test'; import assert from 'node:assert/strict';
import { filmAt, movingName, movingQuery } from '../src/lib/movingPhoto';
const photo = (n: number) => { const b = new Uint8Array(n); b[0] = 0xff; b[1] = 0xd8; return b; };
const film = (b: Uint8Array, at: number, size = 24) => { b.set([0, 0, 0, size, 0x66, 0x74, 0x79, 0x70], at); return b; };
test('the film behind a photo is found, and only a real one', () => {
  assert.equal(filmAt(film(photo(60000), 30000)), 30000);
  assert.equal(filmAt(photo(60000)), -1);
  assert.equal(filmAt(film(photo(60000), 30000, 4)), -1);            // a size no film starts with
  assert.equal(filmAt(film(photo(60000), 59000)), -1);               // too short to be a film
  assert.equal(filmAt(film(film(photo(90000), 20000), 50000)), 50000);
  const other = film(photo(60000), 30000); other[0] = 0; assert.equal(filmAt(other), -1);
});
test('only a photo the server marked can move, and its rights travel along', () => {
  const n = 'mv0123456789abcdef01234567.jpg';
  assert.equal(movingName(`https://x.in/media/${n}?w=400&exp=1&sig=a`), n);
  assert.equal(movingName('/media/0123456789abcdef01234567.jpg'), null); assert.equal(movingName(null), null);
  assert.equal(movingQuery(`/media/${n}?w=400&exp=1&sig=a`), '?exp=1&sig=a'); assert.equal(movingQuery(`/media/${n}`), '');
});

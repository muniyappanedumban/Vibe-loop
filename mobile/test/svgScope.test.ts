import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { pointed, scoped } from '../src/lib/svgScope';
test('the names inside one drawing are its own, and what points to them follows', () => {
  assert.equal(pointed('url(#sky)', 'a-'), 'url(#a-sky)'); assert.equal(pointed('#fff', 'a-'), '#fff'); assert.equal(pointed(undefined, 'a-'), undefined);
  assert.deepEqual(scoped({ id: 'sky', x1: '0' }, 'a-', true), { id: 'a-sky', x1: '0' }); assert.deepEqual(scoped({ fill: 'url(#sky)', clipPath: 'url(#c)', href: '#p' }, 'a-', false), { fill: 'url(#a-sky)', clipPath: 'url(#a-c)', href: '#a-p' });
  const plain = { id: 'x', fill: '#000' }; assert.equal(scoped(plain, 'a-', false), plain);      // nothing to change: the same object
});
test('only the web build uses it', () => assert.ok(readFileSync(new URL('../metro.config.js', import.meta.url), 'utf8').includes("platform === 'web' && name === 'react-native-svg'")));

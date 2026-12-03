import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (f: string) => readFileSync(new URL('../' + f, import.meta.url), 'utf8');

test('the version the app tells the server is the one the store shows, and newer than the first release', () => {
  const v = /APP_VERSION = '([\d.]+)'/.exec(read('src/lib/api.ts'))![1];
  assert.equal(JSON.parse(read('app.json')).expo.version, v); assert.equal(JSON.parse(read('package.json')).version, v); assert.notEqual(v, '1.0.0');
});
test('a required update can be got from the screen that asks for it', () => {
  assert.match(read('App.tsx'), /g\.kind === 'update' && Platform\.OS !== 'web' \? <Pressable onPress=\{\(\) => \{ openStore\(\)/);
});

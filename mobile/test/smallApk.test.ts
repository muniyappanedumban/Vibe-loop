import test from 'node:test'; import assert from 'node:assert/strict'; import { createRequire } from 'node:module'; import { readFileSync } from 'node:fs';
const { _test: T } = createRequire(import.meta.url)('../plugins/withSmallApk.js');
test('the copies that are left out are never the ones every phone can fall back to', () => {
  for (const keep of ['v8', 'v8_2_dotprod']) assert.ok(!T.OUT.includes(keep));
  const once = T.gradle('android {}\n'); assert.equal(T.gradle(once), once); assert.doesNotMatch(once, /librnllama\.so|librnllama_jni\.so|_v8\.so|dotprod\.so/);
});
test('libraries are packed, said once; the plugin is in the app', () => {
  const l = T.props(T.props([{ type: 'property', key: 'expo.useLegacyPackaging', value: 'false' }])); assert.deepEqual(l.map((x: any) => x.value), ['true']);
  assert.match(readFileSync(new URL('../app.json', import.meta.url), 'utf8'), /withSmallApk/);
});

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fxChoices, nextFx } from '../src/chat/callFxCore';

const web = { web: true, segmentation: true, webgl: true, capture: true };
test('nothing is offered while both switches are OFF, or on a phone', () => {
  assert.deepEqual(fxChoices({ blur: false, beauty: false }, web), []);
  assert.deepEqual(fxChoices({ blur: true, beauty: true }, { ...web, web: false }), []);
  assert.deepEqual(fxChoices({ blur: true, beauty: true }, { ...web, capture: false }), []);
});
test('each switch adds only its own choices, and only what the browser can do', () => {
  assert.deepEqual(fxChoices({ blur: true, beauty: false }, web).map(c => c.key), ['none', 'blur']);
  assert.deepEqual(fxChoices({ blur: true, beauty: false }, { ...web, segmentation: false }), []);
  assert.deepEqual(fxChoices({ blur: false, beauty: true }, web).map(c => c.key), ['none', 'smooth', 'portrait', 'facelight']);
});
test('the one button walks the choices and comes back to none', () => {
  const c = fxChoices({ blur: true, beauty: true }, web); let f: any = 'none'; const seen = [];
  for (let i = 0; i < c.length; i++) { f = nextFx(f, c); seen.push(f); }
  assert.deepEqual(seen, ['blur', 'smooth', 'portrait', 'facelight', 'none']); assert.equal(nextFx('blur', []), 'none');
});
test('the call uses the photo shaders and swaps the sent track, never adds one', () => {
  const src = readFileSync(new URL('../src/chat/callFx.ts', import.meta.url), 'utf8');
  assert.match(src, /from '\.\.\/lib\/beautyCore'/); assert.match(src, /replaceTrack/); assert.doesNotMatch(src, /addTrack/);
  const ui = readFileSync(new URL('../src/chat/screens/Parity.tsx', import.meta.url), 'utf8');
  assert.match(ui, /callBackground1to1 === true/); assert.match(ui, /callBeauty === true/);
});
test('phones offer background blur only, and only with its switch', () => {
  const ph = { web: false, segmentation: false, webgl: false, capture: false, native: true };
  assert.deepEqual(fxChoices({ blur: true, beauty: true }, ph).map(c => c.key), ['none', 'blur']);
  assert.deepEqual(fxChoices({ blur: false, beauty: true }, ph), []);
});
test('the native plugin adds ML Kit once, registers vlBlur once, and the app asks for that name', async () => {
  const { createRequire } = await import('node:module'); const req = createRequire(import.meta.url);
  const { addDep, register, MLKIT } = req('../plugins/withCallBlur.js')._test;
  const g = addDep('android {}\ndependencies {\n  implementation "x"\n}'); assert.ok(g.includes(MLKIT)); assert.equal(addDep(g), g);
  const m = register('package app.loopvib.mobile\nclass MainApplication { override fun onCreate() { super.onCreate() } }');
  assert.match(m, /ProcessorProvider\.addProcessor\("vlBlur", VlBlurFactory\(\)\)/); assert.equal(register(m), m);
  const kt = readFileSync(new URL('../plugins/callBlur/VlBlurProcessor.kt', import.meta.url), 'utf8'), objc = readFileSync(new URL('../plugins/callBlur/VlBlurProcessor.m', import.meta.url), 'utf8');
  assert.match(kt, /class VlBlurFactory : VideoFrameProcessorFactoryInterface/); assert.match(objc, /forName:@"vlBlur"/);
  assert.match(readFileSync(new URL('../src/chat/callFx.ts', import.meta.url), 'utf8'), /\['vlBlur'\]/);
  assert.match(readFileSync(new URL('../app.json', import.meta.url), 'utf8'), /"\.\/plugins\/withCallBlur"/);
});

test('colour filters come only with their switch and a browser that can draw them', async () => {
  const { fxChoices, CALL_TINTS, TINT_FRAG } = await import('../src/chat/callFxCore');
  const env = { web: true, segmentation: false, webgl: true, capture: true };
  assert.deepEqual(fxChoices({ blur: false, beauty: false }, env), []);
  assert.deepEqual(fxChoices({ blur: false, beauty: false, filters: true }, env).map(c => c.key), ['none', 'bright', 'warm', 'mono']);
  assert.deepEqual(fxChoices({ blur: false, beauty: false, filters: true }, { ...env, webgl: false }), []);
  for (const c of CALL_TINTS) assert.match(TINT_FRAG[c.key], /gl_FragColor/);
});

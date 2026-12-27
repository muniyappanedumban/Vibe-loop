// On the web a screen reader hears what is selected, checked or open; the phone apps are built as before.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
import { ariaState, ariaValue } from '../src/lib/ariaState.ts';
const req = createRequire(import.meta.url); const babel = req('@babel/core'); const plugin = req('../scripts/babel-aria-state.js');
const file = fileURLToPath(new URL('../src/screens/Extra.tsx', import.meta.url));
const SRC = `import { Pressable } from 'react-native'; export const A = (p) => <Pressable accessibilityRole="tab" accessibilityState={{ selected: p.on }} />; export const B = () => <Pressable accessibilityLabel="x" />; export const C = (p) => <Pressable accessibilityRole="adjustable" accessibilityValue={{ min: 0, max: 23, now: p.n, text: 'noon' }} />;`;
const build = (platform: string, filename = file) => babel.transformSync(SRC, { filename, cwd: fileURLToPath(new URL('..', import.meta.url)), presets: ['babel-preset-expo'], plugins: [plugin], babelrc: false, configFile: false, caller: { name: 'metro', platform, bundler: 'metro' } }).code as string;

test('each role says its state in the words a page knows', () => {
  assert.deepEqual(ariaState({ selected: true }, 'button'), { 'aria-pressed': true }); assert.deepEqual(ariaState({ selected: false }), { 'aria-pressed': false });
  assert.deepEqual(ariaState({ selected: true }, 'tab'), { 'aria-selected': true }); assert.deepEqual(ariaState({ selected: true }, 'radio'), { 'aria-checked': true });
  assert.deepEqual(ariaState({ checked: 'mixed', busy: false }, 'checkbox'), { 'aria-checked': 'mixed', 'aria-busy': false });
  assert.deepEqual(ariaState({ expanded: true, disabled: null }, 'button'), { 'aria-expanded': true }); assert.deepEqual(ariaState(undefined, 'tab'), {});
});

test('the real build: web gets it, Android and iPhone do not, and an element without a state stays as it is', () => {
  const web = build('web'); const mod: any = { exports: {} }; const made: any[] = [];
  const jsx = (type: unknown, props: any) => { made.push(props); return props; };
  new Function('module', 'exports', 'require', 'process', web)(mod, mod.exports, (n: string) => n.endsWith('lib/ariaState') ? { ariaState, ariaValue } : n.includes('jsx') ? { jsx, jsxs: jsx, jsxDEV: jsx } : n.startsWith('@babel/runtime') ? req(n) : { Pressable: 'P', default: {} }, process);
  mod.exports.A({ on: true }); mod.exports.B(); mod.exports.C({ n: 12 });
  assert.equal(made[0]['aria-selected'], true); assert.deepEqual(Object.keys(made[1]), ['accessibilityLabel']);
  assert.deepEqual([made[2]['aria-valuemin'], made[2]['aria-valuemax'], made[2]['aria-valuenow'], made[2]['aria-valuetext']], [0, 23, 12, 'noon']);
  assert.deepEqual(ariaValue({ text: 'a' }), { 'aria-valuetext': 'a' }); assert.deepEqual(ariaValue(undefined), {});
  for (const p of ['android', 'ios']) assert.doesNotMatch(build(p), /ariaState|ariaValue|aria-/);
  assert.doesNotMatch(build('web', '/x/node_modules/p/src/a.tsx'), /ariaState/);
});

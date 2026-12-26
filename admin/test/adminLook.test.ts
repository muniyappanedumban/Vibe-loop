import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { lookOf, lookKey, LOOKS, partsOf } from '../src/adminLook.ts';
test('an unknown or missing look is light, and each staff member has their own key', () => {
  assert.equal(lookOf('dark'), 'dark'); assert.equal(lookOf('glass'), 'glass'); assert.equal(lookOf('neon'), 'light'); assert.equal(lookOf(null), 'light');
  assert.notEqual(lookKey('u1'), lookKey('u2')); assert.deepEqual(LOOKS.map(l => l[0]), ['light', 'dark', 'glass', 'new', 'newdark', 'newglass']);
});
test('every rule of looks.css is tied to the chosen look, and motion is only for people who have not asked for less', () => {
  const css = fs.readFileSync(new URL('../src/looks.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
  const loose = css.split('\n').filter(l => l.trim() && !l.includes('data-adminlook') && !/^\s*(--|color-scheme|\}|@media|body, \.card|\.kpi:hover)/.test(l));
  assert.deepEqual(loose, []); assert.match(css, /prefers-reduced-motion: no-preference/);
});
test('the new look stands on light, dark or glass, and none of its rules reaches a panel without it', () => {
  assert.deepEqual(LOOKS.map(l => partsOf(lookOf(l[0]))), [false, true].flatMap(fresh => ['light', 'dark', 'glass'].map(ground => ({ fresh, ground }))));
  const css = fs.readFileSync(new URL('../src/newlook.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
  assert.deepEqual(css.split('\n').filter(l => l.includes('{') && !l.includes('data-adminnew') && !l.startsWith('@font-face')), []);
});

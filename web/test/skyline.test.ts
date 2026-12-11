import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { applySkyline, skylineMode } from '../src/skyline.ts';

test('no Skyline unless the server switch is on for this person', () => {
  assert.equal(skylineMode(null), null); assert.equal(skylineMode({}), null);
  assert.equal(skylineMode({ features: { skyline: false }, appearance: { defaults: { social: 'glass' }, modes: { social: ['glass'] } } }), null);
});
test('the admin default is used only when it is an allowed mode; otherwise the browser decides', () => {
  const on = { skyline: true };
  assert.equal(skylineMode({ features: on }), 'auto');
  assert.equal(skylineMode({ features: on, appearance: { modes: { social: ['light', 'dark', 'glass'] }, defaults: { social: 'glass' } } }), 'glass');
  assert.equal(skylineMode({ features: on, appearance: { modes: { social: ['light', 'dark'] }, defaults: { social: 'glass' } } }), 'auto');   // glass switched off
  assert.equal(skylineMode({ features: on, appearance: { modes: { social: ['dark'] }, defaults: { social: 'dark' } } }), 'dark');
  assert.equal(skylineMode({ features: on, appearance: { modes: { social: ['light', 'dark'] }, defaults: { social: 'system' } } }), 'auto');
});
test('it sets and clears data-skyline on <html>', () => {
  const root = { dataset: {} as DOMStringMap };
  applySkyline({ features: { skyline: true } }, root); assert.equal(root.dataset.skyline, 'auto');
  applySkyline({ features: { skyline: false } }, root); assert.equal(root.dataset.skyline, undefined);
});
test('the colours are the Glow tokens and the app reads /app-config once for motion and Skyline', () => {
  const css = readFileSync(new URL('../src/index.css', import.meta.url), 'utf8');
  for (const c of ['#EAF2FF', '#2F6BFF', '#7C5CFF', '#0C1638', '#6FA8FF', '#A58BFF', '#0A0C1E']) assert.ok(css.includes(c), c);
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  assert.match(app, /then\(c => \{ applyMotion\(c\); applySkyline\(c\); \}\)/);
});

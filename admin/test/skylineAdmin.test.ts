import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { LABELS, SKY, previewGround, themeStudioRetired } from '../src/skylineAdmin.ts';

test('the preview colours are the ones in the shared Skyline token file', () => {
  const tok = readFileSync(new URL('../../mobile/src/theme/skyline.ts', import.meta.url), 'utf8').toUpperCase();
  for (const m of Object.values(SKY)) for (const t of Object.values(m)) for (const c of [t.bg, t.surface, t.ink, t.inkSoft, t.line, t.accent, ...t.grad])
    if (c.startsWith('#')) assert.ok(tok.includes(c.toUpperCase()), c);
  assert.match(tok, /ALPHA: 0\.35/);
});
test('glass previews paint the three glows at .35 over the navy base', () => {
  const g = previewGround('glow', 'glass');
  assert.equal((g.match(/radial-gradient/g) ?? []).length, 3); assert.match(g, /0\.35\)/); assert.ok(g.endsWith('#0A0C1E'));
  assert.equal(previewGround('hush', 'light'), SKY.hush.light.bg);
});
test('Theme Studio retires only when Skyline is on for all and the older designs are off', () => {
  assert.equal(themeStudioRetired(undefined), false);
  assert.equal(themeStudioRetired({ features: { skyline: true } }), false);
  assert.equal(themeStudioRetired({ features: { skyline: true }, appearance: { skyline: { legacyDesigns: true } } }), false);
  assert.equal(themeStudioRetired({ features: { skyline: false }, appearance: { skyline: { legacyDesigns: false } } }), false);
  assert.equal(themeStudioRetired({ features: { skyline: true }, appearance: { skyline: { legacyDesigns: false } } }), true);
});
test('visible names come from LABELS, so new names drop in by editing one object', () => {
  const page = readFileSync(new URL('../src/pages/Appearance.tsx', import.meta.url), 'utf8');
  assert.match(page, /L\.design/); assert.match(page, /L\[mod\]/); assert.match(page, /L\[mode\]/); assert.ok(LABELS.design && LABELS.studio);
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  assert.match(app, /!\(k === 'themes' && retired\)/); assert.match(app, /slug === 'themes' && retired \? VIEWS\.appearance/);
});

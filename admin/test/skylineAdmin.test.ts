import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { LABELS, SKY, previewGround } from '../src/skylineAdmin.ts';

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
test('Theme Studio stays gone and an old link opens Appearance; the designs are only in the look builder there (owner, 26 Dec)', () => {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(app, /ThemesPage|AppDesigns|\['themes', 'Theme Studio'\]/);
  assert.match(app, /h0 === 'themes' \? 'appearance' : h0/);
  assert.match(readFileSync(new URL('../src/pages/Appearance.tsx', import.meta.url), 'utf8'), /<LookBuilder \/>/);
});
test('visible names come from LABELS, so new names drop in by editing one object', () => {
  const page = readFileSync(new URL('../src/pages/Appearance.tsx', import.meta.url), 'utf8');
  assert.match(page, /L\.design/); assert.match(page, /L\[mod\]/); assert.match(page, /L\[mode\]/); assert.ok(LABELS.design && LABELS.studio);
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
});

// Effects desk (owner yes 26 Dec): one stylesheet shared with the web apps, a keyframe for every family that moves itself,
// reduced motion stops all of it, and the full list loads only on this page.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const css = readFileSync(new URL('../src/effects.css', import.meta.url), 'utf8');
const cat = JSON.parse(readFileSync(new URL('../../backend/app/data/effects.json', import.meta.url), 'utf8')) as { families: { key: string; web: string | null; n: Record<string, unknown>; kf?: string | null; ov?: string }[] };
test('admin and web use the same effects.css, with every family\'s keyframe or drawn layer, stopped by reduced motion', () => {
  assert.equal(css, readFileSync(new URL('../../web/src/effects.css', import.meta.url), 'utf8'));
  for (const f of cat.families) {
    if (f.web) assert.ok(css.includes(`@keyframes ${f.web}{`), f.key);
    else assert.ok(f.ov && css.includes(`.lvfx-${f.ov}>i{`), f.key);
    if (f.kf?.startsWith('k_')) assert.ok(css.includes(`@keyframes ${f.kf}{`), f.kf);
  }
  assert.match(css, /@media \(prefers-reduced-motion:reduce\)\{\.lvfx,\.lvfx \*,\.lvfx-ov,\.lvfx-ov \*,\.lvfx-hv\{animation:none!important;transition:none!important\}\}/);
  assert.match(css, /\.lvfx-ov\{position:absolute;inset:0;pointer-events:none/);
});
test('the desk is its own lazy page and is the only admin file that reads the whole list', () => {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  assert.match(app, /const EffectsDesk = lazy\(\(\) => import\('\.\/pages\/EffectsDesk'\)/); assert.match(app, /\n  effects: EffectsDesk,\n/);
  const desk = readFileSync(new URL('../src/pages/EffectsDesk.tsx', import.meta.url), 'utf8');
  assert.match(desk, /useApi<Desk>\(`\/admin\/effects\?layer=/); assert.match(desk, /api\(`\/admin\/effects\?layer=\$\{encodeURIComponent\(layer\)\}`, \{ method: 'PUT'/);
  assert.ok(!app.includes("'./effects.css'") && !app.includes('/admin/effects'));
});

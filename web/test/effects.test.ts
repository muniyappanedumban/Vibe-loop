// Effects engine on Ads Manager web (owner yes 26 Dec): all OFF, only assigned places that are switched on, slow devices and the
// person's own choice hold it back, reduced motion stops it in the stylesheet, and only the definitions in use are asked for.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { assigned, engineOn, placeRules, switchedOn, vars, type Def } from '../src/effects.ts';

const cat = JSON.parse(readFileSync(new URL('../../backend/app/data/effects.json', import.meta.url), 'utf8'));
const ON = { features: { effectsEngine: true }, motion: { effects: { sides: { ads: true }, groups: { reveal: true, feedback: true }, places: cat.places, speed: 2, strength: 0.5 } } };
const def = (id: string, family: string): Def => { const f = cat.families.find((x: { key: string }) => x.key === family); return { id, family, preset: 'base-mid-smooth', ...f }; };

test('nothing plays until the main switch and the Ads Manager side are on; slow devices and the person\'s own choice hold it back', () => {
  assert.equal(engineOn({}), false); assert.equal(engineOn({ ...ON, features: {} }), false);
  assert.equal(engineOn({ ...ON, motion: { ...ON.motion, effects: { ...ON.motion.effects, sides: { glow: true } } } }), false);
  assert.equal(engineOn({ ...ON, motion: { ...ON.motion, master: false } }), false);
  assert.equal(engineOn(ON), true); assert.equal(engineOn(ON, { personalOff: true }), false); assert.equal(engineOn(ON, { saveData: true }), false); assert.equal(engineOn(ON, { cores: 2 }), false);
  assert.deepEqual(assigned({}), []);
  assert.deepEqual(assigned(ON).map(a => a.place).sort(), Object.keys(cat.places).filter(k => k.startsWith('ads.')).sort());   // the three shipped Ads Manager places
});
test('a place plays only its switched-on effect, on its own element, at the admin\'s speed and strength, inside no-preference', () => {
  const defs = { fx_012_unfold: def('fx_012_unfold', 'reveal.unfold'), fx_018_scrub_bar: def('fx_018_scrub_bar', 'vibe.scrub'), fx_037_error_shake: def('fx_037_error_shake', 'feedback.error_shake') };
  const css = placeRules(ON, defs);
  assert.match(css, /@media \(prefers-reduced-motion:no-preference\)\{\[data-mscreen="Creatives"\][^{]*\{animation:kn_reveal_unfold var\(--d\) var\(--e\) var\(--n\) both;--d:260ms/);
  assert.match(css, /animation:kn_feedback_error_shake /); assert.ok(!css.includes('kn_ov_fill'));                       // Sound and vibe isn't on
  assert.ok(switchedOn({ groups: { reveal: true }, items: { fx_012_unfold: false } }, 'fx_008_wipe', 'reveal.wipe'));
  assert.ok(!switchedOn({ groups: { reveal: true }, items: { fx_012_unfold: false } }, 'fx_012_unfold', 'reveal.unfold'));
  const v = vars(defs.fx_012_unfold, ON, 'fast-bold-spring'); assert.equal(v['--d'], `${Math.round(520 * 0.55 / 2)}ms`); assert.equal(v['--k'], (1.8 * 0.5).toFixed(2)); assert.equal(v.transformOrigin, 'top');
});
test('the stylesheet is loaded once and stops for reduced motion; the app asks only for the effects in use', () => {
  const css = readFileSync(new URL('../src/effects.css', import.meta.url), 'utf8');
  assert.match(css, /@media \(prefers-reduced-motion:reduce\)\{\.lvfx/);
  assert.match(readFileSync(new URL('../src/main.tsx', import.meta.url), 'utf8'), /import '\.\/effects\.css';/);
  assert.match(readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8'), /applyEffects\(c, ids => api<\{ defs: Record<string, EffectDef> \}>\(`\/effects\/defs\?ids=/);
  assert.match(readFileSync(new URL('../src/pages.tsx', import.meta.url), 'utf8'), /<AdEffectsPick id=\{cr\.id\}/);
});

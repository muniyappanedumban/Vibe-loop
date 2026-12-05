import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { adminStill } from '../src/lib/motionAllow';
const CAT = JSON.parse(fs.readFileSync('src/lib/motionCatalogue.json', 'utf8'));

const KEYS: Record<string, string> = {
  'src/components/MotionLibrary.tsx': 'both.motion_library_preview', 'src/components/SwipeReveal.tsx': 'both.swipe_reveal',
  'src/components/Theme.tsx': 'both.festival_theme_fall', 'src/components/CanvasText.tsx': 'both.canvas_text_anim',
  'src/components/Collapsible.tsx': 'both.section_collapse', 'src/screens/Onboarding.tsx': 'both.onboarding_splash',
  'src/components/MindfulPause.tsx': 'both.mindful_breath', 'src/components/SlowZoom.tsx': 'both.slow_zoom', 'src/screens/LifeReel.tsx': 'glow.life_reel_bars',
};

test('R165: by default the admin key changes nothing; only an explicit false stills it', () => {
  for (const k of Object.values(KEYS)) {
    for (const cfg of [undefined, {}, { motion: {} }, { motion: { places: {} } }, { motion: { places: { [k]: true } } }]) assert.equal(adminStill(cfg, k), false, k);
    assert.equal(adminStill({ motion: { places: { [k]: false } } }, k), true, k);
  }
});

test('R165: each raw animation has its key in the catalogue (default ON = as today) and uses it', () => {
  const rows = new Map((CAT as any[]).map(r => [r.key, r]));
  for (const [f, k] of Object.entries(KEYS)) {
    assert.equal(rows.get(k)?.default, true, k);
    const src = fs.readFileSync(f, 'utf8');
    assert.ok(src.includes(`useStillFor('${k}')`) && !src.includes('useReduceMotion()'), f);
  }
});

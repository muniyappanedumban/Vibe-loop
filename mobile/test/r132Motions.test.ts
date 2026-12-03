import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const ROWS = Object.fromEntries(JSON.parse(readFileSync(new URL('../src/lib/motionCatalogue.json', import.meta.url), 'utf8')).map((r: any) => [r.key, r]));
const WIRED: [string, string][] = [
  ['CreatorHub', 'both.r132_screen_creator_dashboard_enter'], ['Create', 'both.r132_screen_create_choose_enter'],
  ['Security', 'both.r132_screen_login_security_enter'], ['Security', 'both.r132_settings_security_tick'],
  ['GamesHub', 'both.r132_screen_gaming_section_enter'], ['VideoTimeline', 'both.r132_screen_video_editor_enter'],
  ['Memberships', 'both.r132_screen_membership_prices_enter'], ['Extras', 'both.r132_settings_motion_setting_preview'],
];
test('R132: the keys wired on existing screens are in the catalogue, OFF by default, and read before any early return', () => {
  for (const [f, k] of WIRED) {
    assert.equal(ROWS[k]?.default, false, k);
    const s = readFileSync(new URL(`../src/screens/${f}.tsx`, import.meta.url), 'utf8');
    assert.equal(s.split(`useMotion('${k}')`).length, 2, k);
  }
  for (const f of ['GamesHub', 'VideoTimeline']) {
    const s = readFileSync(new URL(`../src/screens/${f}.tsx`, import.meta.url), 'utf8');
    assert.ok(s.indexOf("useMotion('both.r132_") < s.indexOf('if (!on) return <Screen>'), f);
  }
});

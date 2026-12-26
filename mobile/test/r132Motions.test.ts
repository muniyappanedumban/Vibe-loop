import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const ROWS = Object.fromEntries(JSON.parse(__RFS(new URL('../src/lib/motionCatalogue.json', import.meta.url), 'utf8')).map((r: any) => [r.key, r]));
const WIRED: [string, string][] = [
  ['CreatorHub', 'both.r132_screen_creator_dashboard_enter'], ['Create', 'both.r132_screen_create_choose_enter'],
  ['Security', 'both.r132_screen_login_security_enter'], ['Security', 'both.r132_settings_security_tick'],
  ['GamesHub', 'both.r132_screen_gaming_section_enter'], ['VideoTimeline', 'both.r132_screen_video_editor_enter'],
  ['Memberships', 'both.r132_screen_membership_prices_enter'], ['Extras', 'both.r132_settings_motion_setting_preview'],
];
test('R132: the keys wired on existing screens are in the catalogue, OFF by default, and read before any early return', () => {
  for (const [f, k] of WIRED) {
    assert.equal(ROWS[k]?.default, false, k);
    const s = __RFS(new URL(`../src/screens/${f}.tsx`, import.meta.url), 'utf8');
    assert.equal(s.split(`useMotion('${k}')`).length, 2, k);
  }
  for (const f of ['GamesHub', 'VideoTimeline']) {
    const s = __RFS(new URL(`../src/screens/${f}.tsx`, import.meta.url), 'utf8');
    assert.ok(s.indexOf("useMotion('both.r132_") < s.indexOf('if (!on) return <Screen>'), f);
  }
});
test('page titles that rise: real pages, known places, OFF until the admin, and off the "no screen yet" list', async () => {
  const at = (p: string) => __RFS(new URL(p, import.meta.url), 'utf8'); const none = at('../src/lib/motionNoScreen.ts'), all = at('../App.tsx') + at('../src/screens/extras/index.ts') + at('../src/navigation/routes.ts');
  const map = [...at('../src/lib/pageMotion.ts').matchAll(/(\w+): '(both\.r132_screen_\w+)'/g)]; assert.equal(map.length, 12);
  for (const [, page, k] of map) { assert.equal(ROWS[k]?.default, false, k); assert.ok(!none.includes(`'${k}'`), k); assert.match(all, new RegExp(`\\b${page}\\b`)); }
  for (const f of ['components/UI.tsx', 'chat/ui.tsx']) assert.equal(at(`../src/${f}`).split('<Fx on={rise} kind="rise"').length, 3, f);
});
// R132, 15 Dec: second batch, each on a real event or a real empty list.
test('R132 second batch: in the catalogue, OFF, used once in the app, and off the "no screen yet" list', async () => {
  const { readdirSync } = await import('node:fs'); const src = new URL('../src/', import.meta.url);
  const text = (readdirSync(src, { recursive: true }) as string[]).filter(f => f.endsWith('.tsx')).map(f => __RFS(new URL(f, src), 'utf8')).join('\n');
  const none = __RFS(new URL('../src/lib/motionNoScreen.ts', import.meta.url), 'utf8');
  for (const k of ['both.r132_screen_audio_cutter_enter', 'both.r132_screen_audio_library_empty_art', 'both.r132_screen_blocked_seen_empty_art', 'both.r132_screen_business_verify_enter', 'both.r132_screen_calls_empty_art', 'both.r132_screen_choose_seal_empty_art', 'both.r132_screen_converters_empty_art', 'both.r132_screen_creator_dashboard_empty_art', 'both.r132_screen_doc_upload_empty_art', 'both.r132_screen_download_format_enter', 'both.r132_screen_exclusive_content_empty_art', 'both.r132_screen_exclusive_content_enter', 'both.r132_screen_filters_captions_empty_art', 'both.r132_screen_gaming_section_empty_art', 'both.r132_screen_login_security_empty_art', 'both.r132_screen_membership_prices_empty_art', 'both.r132_screen_other_checks_empty_art', 'both.r132_screen_pro_verify_empty_art', 'both.r132_screen_video_cutter_enter', 'glow.r132_creators_dash_earn_count', 'glow.r132_creators_dash_members_bar', 'glow.r132_creators_membership_join', 'glow.r132_seals_seal_granted', 'glow.r132_seals_seal_removed', 'glow.r132_seals_seal_renew_due', 'glow.r132_studio_convert_progress', 'glow.r132_studio_cutter_split', 'glow.r132_studio_download_quality', 'glow.r132_trust_check_progress']) {
    assert.equal(ROWS[k]?.default, false, k); assert.match(text, new RegExp(`['"]${k}['"]`), k); assert.ok(!none.includes(`'${k}'`), k);
  }
  const art = __RFS(new URL('../src/components/EmptyArt.tsx', import.meta.url), 'utf8'); assert.match(art, /if \(!on\) return null;/);
});

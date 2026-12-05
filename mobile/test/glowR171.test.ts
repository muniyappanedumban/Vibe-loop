// R171 Glow redesign (vibeloop7): every new part reads its switch with === true, so with the switches OFF today's screens are unchanged.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { sheetRows } from '../src/lib/flickSheet';
const at = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
test('the Flick sheet rows: own Flicks have no interest, remix or report rows; remix and template follow their switches', async () => {
  const src = at('components/FlickMore.tsx');
  const fn = sheetRows;
  assert.deepEqual(fn({ video: true, duetOk: true, templateOn: true, mine: false }), ['why', 'interested', 'not', 'remix', 'template', 'speed', 'report']);
  assert.deepEqual(fn({ video: true, duetOk: false, templateOn: false, mine: false }), ['why', 'interested', 'not', 'speed', 'report']);
  assert.deepEqual(fn({ video: true, duetOk: true, templateOn: true, mine: true }), ['why', 'template', 'speed']);
  assert.match(src, /if \(!on\) return null;/); assert.match(src, /useSwitch\('flicksMoreSheet'\)/);
  assert.ok(src.indexOf('if (!on) return null;') > src.lastIndexOf('useFlickRate(x =>'), 'no hook after the early return');
  assert.match(src, /'\/posts\/\$\{p\.id\}\/not-interested'|`\/posts\/\$\{p\.id\}\/not-interested`/); assert.match(src, /`\/posts\/\$\{p\.id\}\/template`/); assert.match(src, /'\/me\/content-prefs'/);
  assert.ok(ROWS['glow.r171_flick_more_open'] && ROWS['glow.r171_flick_more_open'].default === false);
});
test('the Flick rail shows the sheet; the shared speed only counts while the switch is on', () => {
  assert.match(at('screens/Social.tsx'), /<FlickMore post=\{p\} navigation=\{navigation\}/);
  assert.match(at('components/FlickParts.tsx'), /\(sheetOn \? sheetRate : 1\)/);
});
test('Saved and Liked: my own profile only, the account face only, the switch only', () => {
  const src = at('components/GlowProfileTabs.tsx');
  assert.match(src, /export const extraTabs = \(on: boolean, face: Face, own: boolean\) => \(on && own && face === 'account' \? \[\.\.\.OWNER_TABS\] : \[\]\);/);
  assert.match(src, /OWNER_TABS = \['saved', 'liked'\] as const/);
  assert.match(src, /useSwitch\('glowProfileTabs'\)/); assert.match(src, /'\/me\/library\/saved' : '\/me\/likes'/);
  const m = at('screens/Money.tsx'); assert.match(m, /const gt = useGlowTabs\(tab, setTab\)/); assert.match(m, /\{gt\.publicFace \? null : <View/);
  assert.ok(ROWS['glow.r171_profile_face_switch']);
});

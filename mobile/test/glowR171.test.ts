// R171 Glow redesign (vibeloop7): every new part reads its switch with === true, so with the switches OFF today's screens are unchanged.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { sheetRows } from '../src/lib/flickSheet';
import { extraTabs } from '../src/lib/glowTabs';
const at = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
test('the Flick sheet rows: own Flicks have no interest, remix or report rows; remix and template follow their switches', async () => {
  const src = at('components/FlickMore.tsx');
  const fn = sheetRows;
  assert.deepEqual(fn({ video: true, duetOk: false, templateOn: false, mine: true, rajiOn: true, hasSound: true }), ['info', 'raji', 'audio', 'why', 'speed']);   // round D: about this video
  assert.deepEqual(fn({ video: true, duetOk: true, templateOn: true, mine: false }), ['info', 'why', 'interested', 'not', 'remix', 'template', 'speed', 'report']);
  assert.deepEqual(fn({ video: true, duetOk: false, templateOn: false, mine: false }), ['info', 'why', 'interested', 'not', 'speed', 'report']);
  assert.deepEqual(fn({ video: true, duetOk: true, templateOn: true, mine: true }), ['info', 'why', 'template', 'speed']);
  assert.match(src, /if \(!on\) return null;/); assert.match(src, /useSwitch\('flicksMoreSheet'\)/);
  assert.ok(src.indexOf('if (!on) return null;') > src.lastIndexOf('useFlickRate(x =>'), 'no hook after the early return');
  assert.match(src, /'\/posts\/\$\{p\.id\}\/not-interested'|`\/posts\/\$\{p\.id\}\/not-interested`/); assert.match(src, /`\/posts\/\$\{p\.id\}\/template`/); assert.match(src, /'\/me\/content-prefs'/);
  assert.ok(ROWS['glow.r171_flick_more_open'] && ROWS['glow.r171_flick_more_open'].default === false);
});
test('the Flick rail shows the sheet; the shared speed only counts while the switch is on', () => {
  assert.match(at('screens/Social.tsx'), /<FlickMore post=\{p\} navigation=\{navigation\}/);
  assert.match(at('components/FlickParts.tsx'), /sheetOn && sheetPick != null \? sheetPick : speedOn \? picked : null/);   // one speed rule (vl6-flickspeed): the sheet pick, else the chip, else the post's speed
});
test('Saved and Liked: my own profile only, the account face only, the switch only', () => {
  const src = at('components/GlowProfileTabs.tsx');
  assert.deepEqual([extraTabs(true, 'account', true), extraTabs(true, 'account', false), extraTabs(true, 'public', true), extraTabs(false, 'account', true)], [['saved', 'liked'], [], [], []]);   // own=false: never on someone else's profile
  assert.match(src, /const extra = extraTabs\(on, face, own\);/);   // own=false (anyone else's profile): no Saved or Liked
  assert.match(src, /useSwitch\('glowProfileTabs'\)/); assert.match(src, /'\/me\/library\/saved' : '\/me\/likes'/);
  const m = at('screens/Money.tsx'); assert.match(m, /const gt = useGlowTabs\(tab, setTab, true\)/); assert.match(m, /\{gt\.publicFace \? null : <View/);
  assert.ok(ROWS['glow.r171_profile_face_switch']);
});
test('Use as template hands the whole preset to the composer', () => {
  assert.match(at('components/FlickMore.tsx'), /useSoundPick\.getState\(\)\.set\(\{ id: x\.id/);   // the sound still applies until Studio reads preset
  assert.match(at('components/FlickMore.tsx'), /navigation\.navigate\('NewPost', \{ mode: 'post', camera: true, preset: r \}\)/);
});

test('R187: Save shows in the Flick sheet only while both download switches are on', async () => {
  const { sheetRows } = await import('../src/lib/flickSheet');
  assert.ok(!sheetRows({ video: true, duetOk: false, templateOn: false, mine: false }).includes('save'));
  assert.deepEqual(sheetRows({ video: true, duetOk: false, templateOn: false, mine: true, saveOn: true }), ['info', 'why', 'save', 'speed']);
});

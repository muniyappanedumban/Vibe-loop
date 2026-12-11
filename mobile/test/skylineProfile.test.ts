import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const hero = read('src/components/ProfileHero.tsx'), card = read('src/components/SkylineProfileCard.tsx'), btns = read('src/components/SkylineButtons.tsx');
const money = read('src/screens/Money.tsx'), hushMe = read('src/chat/screens/Me.tsx'), app = read('App.tsx');

test('R190 profile: every Skyline piece comes from useSkyline, so with the switch OFF the screens look as today', () => {
  assert.match(hero, /const sky = useSkyline\('glow'\); const c = sky\?\.c;/);
  assert.match(money, /const sky = useSkyline\('glow'\);/); assert.match(money, /\{sky \? <SkylineButtons sky=\{sky\}/);
  assert.match(hushMe, /const sky = useSkyline\('hush'\);/); assert.match(hushMe, /\{sky \? <SkylineProfileCard sky=\{sky\}/);
  assert.match(hushMe, /: <>\n\s+<LinearGradient colors=\{AQUA as any\}/);      // OFF: today's ID card, unchanged
});

test('R190 profile: the new parts take every colour from the tokens (no hex, so no green can slip in)', () => {
  for (const [name, s] of [['SkylineProfileCard', card], ['SkylineButtons', btns]] as const) assert.doesNotMatch(s, /#[0-9a-fA-F]{3,8}\b/, name);
});

test('R190 profile: Edit and Share lead to screens the app has', () => {
  for (const r of ['EditProfile', 'MyCode']) assert.match(app, new RegExp(`\\b${r}\\b`), r);
  assert.match(money, /onPrimary=\{\(\) => navigation\.navigate\('EditProfile'\)\}/);
  assert.match(hushMe, /onSecondary=\{\(\) => navigation\.navigate\('MyCode'\)\}/);
});

test('R190 profile: other people\'s Follow and Message and the Edit profile form follow the switch and keep their own logic', () => {
  const hub = read('src/screens/Hub.tsx'), edit = read('src/screens/EditProfile.tsx');
  assert.match(hub, /const sky = useSkyline\('glow'\);/);
  assert.match(hub, /\{sky \? <SkylineButton sky=\{sky\} title=\{following \? `✓ \$\{fl\}` : fl\} outline=\{following\} onPress=\{\(\) => so\.follow\(id\)\} \/> : <Btn/);
  assert.equal((hub.match(/onPress=\{message\}/g) ?? []).length, 2);      // one Message action for both looks (friend request first when needed)
  assert.match(hub, /disabled=\{dmGate === 'sent'\} onPress=\{message\}/);
  assert.match(edit, /const sky = useSkyline\(which === 'chat' \? 'hush' : 'glow'\);/);
  assert.match(edit, /right=\{sky \? <Pressable onPress=\{save\}/);      // the hand-designed board: Save as accent text at the top right
  assert.match(edit, /size=\{86\} radius=\{30\}/); assert.match(edit, /width: 30, height: 30, borderRadius: 12/);      // centred 86/30 avatar with the 30 px gradient badge
  assert.match(edit, /\{sky \? null : <View style=\{\{ paddingHorizontal: S\.lg/);      // no bottom bar while ON; today's Save bar while OFF
  assert.doesNotMatch(edit, /SkylineProfileCard/);      // the preview's Edit profile has no card preview
  const main = edit.slice(edit.indexOf('export function EditProfile'));      // the state picker above is its own component
  assert.equal((main.match(/<Field /g) ?? []).length, (main.match(/<Field \{\.\.\.fs\} /g) ?? []).length);      // every field of the form gets the preview's look
});

test('R190 profile: the avatar keeps the preview\'s 4 px white ring in every mode', () => {
  assert.match(hero, /borderWidth: 4, borderColor: 'white'/); assert.match(card, /borderWidth: 4, borderColor: 'white'/);
});

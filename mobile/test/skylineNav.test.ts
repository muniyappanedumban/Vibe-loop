// R190 Skyline navigation: both existing tab bars draw the Skyline bar only while features.skyline is ON (useSkyline is null
// otherwise), keeping their routes, badges and tabPress; Create is the raised centre; nothing is a second bar.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL(`../${p}`, import.meta.url), 'utf8');
test('Glow and Hush bars switch to Skyline only through useSkyline, with the same tabPress', () => {
  const g = src('src/navigation/TabBar.tsx'), h = src('src/chat/ChatTabBar.tsx');
  assert.match(g, /const sky = useSkyline\('glow'\)/); assert.match(g, /if \(sky\) return <SkylineTabBar/); assert.match(g, /centre: r\.name === 'Create'/);
  assert.match(h, /const sky = useSkyline\('hush'\)/); assert.match(h, /if \(sky\) return <SkylineTabBar/); assert.match(h, /badge: \(r\.name === 'Chats'/);
  for (const s of [g, h]) assert.match(s, /navigation\.emit\(\{ type: 'tabPress', target: r\.key, canPreventDefault: true \}\)/);
});
test('the bar uses the shared tokens only (no colours of its own)', () => {
  const b = src('src/navigation/SkylineTabBar.tsx');
  assert.doesNotMatch(b, /#[0-9A-Fa-f]{6}/);
});
test('glass mode: Screen paints the glowing ground and Card is frosted, from the tokens; OFF or solid modes unchanged', () => {
  const u = src('src/components/UI.tsx'), g = src('src/components/SkyGlassGround.tsx');
  assert.match(u, /const sky = useSkyline\('glow'\); const glass = sky\?\.glass \? sky : null;/);
  assert.match(u, /\{glass && \(!background \|\| glassUnder\) \? <SkyGlassGround glass=\{glass\.glass!\} base=\{glass\.c\.bg\} \/> : null\}/);
  assert.match(u, /const frost = sky\?\.glass \? \{ backgroundColor: sky\.glass\.fill, borderColor: sky\.glass\.line, borderWidth: 1, \.\.\.\(Platform\.OS === 'web' \?[^\n]*blur\(\$\{sky\.glass\.blur\}px\)/);
  assert.doesNotMatch(g, /#[0-9A-Fa-f]{6}/);
});
test('glass on phones: the tab bar veils and blurs what scrolls under it, and the ground glows fade at the rim', () => {
  const b = __RFS(new URL('../src/navigation/SkylineTabBar.tsx', import.meta.url), 'utf8'), g = __RFS(new URL('../src/components/SkyGlassGround.tsx', import.meta.url), 'utf8');
  assert.match(b, /glass && Platform\.OS !== 'web' \? <View pointerEvents="none" style=\{\[StyleSheet\.absoluteFill, \{ borderRadius: radius\.hero, overflow: 'hidden' \}\]\}>/);
  assert.match(b, /backgroundColor: c\.bg, opacity: 0\.78/); assert.match(b, /<GlassBlur blur=\{glass\.blur\} \/>/);
  assert.match(g, /<Stop offset="0" stopColor=\{c\} stopOpacity=\{glass\.alpha\} \/><Stop offset="1" stopColor=\{c\} stopOpacity=\{0\} \/>/);
});

test('three system buttons: the band under the floating bar is covered, swipe navigation is left alone', () => {
  const s = __RFS(new URL('../src/navigation/SkylineTabBar.tsx', import.meta.url), 'utf8');
  assert.match(s, /const band = ins\.bottom > 20 \? ins\.bottom : 0;/);
  assert.match(s, /\{band \? <View pointerEvents="none" style=\{\{ position: 'absolute', left: 0, right: 0, bottom: 0, height: band, backgroundColor: c\.bg \}\} \/> : null\}/);
});

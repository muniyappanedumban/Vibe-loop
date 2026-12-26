// Curated #043 (vl1, 13 Dec): on the main screens every tappable thing tells a screen reader what it is.
// Reading order follows the layout order in React Native; this keeps each control named.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const rd = (f: string) => __RFS(new URL('../' + f, import.meta.url), 'utf8');
const body = (s: string, name: string) => { const a = s.indexOf(`export function ${name}(`); assert.ok(a > 0, name); const b = s.indexOf('\nexport function', a + 10); return s.slice(a, b > 0 ? b : undefined); };
export const unnamed = (src: string) => {
  const out: number[] = [];
  for (const m of src.matchAll(/<(Pressable|TouchableOpacity|PressScale)\b/g)) {
    let d = 0, end = src.length;
    for (let i = m.index!; i < src.length; i++) { const c = src[i]; if (c === '{') d++; else if (c === '}') d--; else if (c === '>' && d === 0) { end = i; break; } }
    const tag = src.slice(m.index!, end);
    if (!/accessibilityLabel|accessibilityRole/.test(tag)) out.push(src.slice(0, m.index!).split('\n').length);
  }
  return out;
};
const MAIN: [string, string | null][] = [['src/screens/Social.tsx', 'Home'], ['src/screens/Money.tsx', 'Profile'], ['src/screens/System.tsx', 'Settings'], ['src/screens/Studio.tsx', null], ['src/screens/SkySignIn.tsx', null], ['src/chat/screens/Chats.tsx', null], ['src/chat/screens/BizInbox.tsx', null], ['src/chat/screens/HushBusiness.tsx', null]];
test('main screens: every tappable control has a role or a label', () => {
  for (const [f, fn] of MAIN) { const s = rd(f); assert.deepEqual(unnamed(fn ? body(s, fn) : s), [], f); }
});
test('the check itself catches a bare Pressable and allows a labelled one', () => {
  assert.deepEqual(unnamed('<Pressable onPress={() => go({ a: 1 })}><Text>x</Text></Pressable>'), [1]);
  assert.deepEqual(unnamed('<Pressable accessibilityLabel="Send" onPress={x}>'), []);
});
test('screen titles are announced as headers', () => {
  assert.match(rd('src/components/UI.tsx'), /accessibilityRole="header"/);
});

// Owner screenshots, 3 Dec: on the first run a dark phone got light Hush pages with dark cards (text not readable). The server's theme
// arrives after the styles are made, so dark mode must stay on top of it.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { registerHooks } from 'node:module';
const js = (s: string) => 'data:text/javascript,' + encodeURIComponent(s);
const FAKE: Record<string, string> = {
  'react-native': js("export const Platform = { OS: 'android' }, DevSettings = {}, Appearance = { getColorScheme: () => globalThis.phone };"),
  '@react-native-async-storage/async-storage': js('const m = new Map(); export default { getItem: async k => m.get(k) ?? null, setItem: async (k, v) => { m.set(k, v); }, removeItem: async k => { m.delete(k); } };'),
};
registerHooks({ resolve: (s, c, next) => (FAKE[s] ? { url: FAKE[s], shortCircuit: true } : next(s, c)) });
const g = globalThis as any; g.phone = 'dark';
const A = await import('../src/theme/appearance.ts'); const B = await import('../src/theme/applyTheme.ts'); const { CC } = await import('../src/chat/theme.ts');
g.require = (p: string) => (p === './appearance' ? A : B);
const lum = (h: string) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(v => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((t, v, i) => t + v * [0.2126, 0.7152, 0.0722][i], 0);
const contrast = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
const LIGHT = { primary: '#173B66', secondary: '#0E7C86', accent: '#19A79B', bg: '#F1F6F7', surface: '#FFFFFF', ink: '#0C1E28', navStyle: 'dock', radius: 'round' } as const;

test('first run on a dark phone: text read later is still readable on cards made at the start, and the page stays dark', async () => {
  await A.loadAppearance(); A.applyAppearance();
  const made = { card: CC.surface, title: CC.ink };   // what StyleSheet.create keeps
  assert.ok(contrast(made.title, made.card) > 4.5);
  await B.syncTheme({ social: LIGHT, chat: LIGHT, hash: 'h1' });
  for (const text of [CC.ink, CC.inkSoft]) assert.ok(contrast(text, made.card) > 4.5, `${text} on ${made.card}`);
  assert.ok(contrast(made.title, CC.bg) > 4.5, `${made.title} on ${CC.bg}`);
});
test('a phone that turns light later does not change a running app', () => {
  g.phone = 'light'; assert.equal(A.isDark('chat'), true); assert.equal(A.isDark('social'), false); assert.equal(A.isDark('system'), false);
});
test('APK 215: first run with Skyline on keeps the Skyline page colour, and the theme is still saved', async () => {
  const { C } = await import('../src/theme/tokens.ts'); const S = await import('../src/theme/skylineTheme.ts');
  const AS = (await import('@react-native-async-storage/async-storage')).default; await AS.removeItem('vibeloop-theme-applied');   // a first run again
  B.applyTheme(S.skylineTheme()); assert.equal(C.bg.toUpperCase(), '#EAF2FF');
  const OLD = { ...LIGHT, bg: '#F3F4F8' };
  assert.equal(await B.loadAppliedTheme(), null);
  assert.equal(await B.syncTheme({ social: OLD, chat: LIGHT, hash: 'sky1' }, true), false);
  assert.equal(C.bg.toUpperCase(), '#EAF2FF'); assert.equal(CC.bg.toUpperCase() !== '#F1F6F7', true);
  assert.equal((await B.loadAppliedTheme())?.hash, 'sky1');
});

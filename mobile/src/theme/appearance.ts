// Appearance: Light / Dark / System, chosen by the user (Settings → Appearance) and remembered on the device.
// Like the server theme, styles are built at module load, so Dark is applied in index.ts BEFORE the app modules load,
// and changing it reloads the app once. Dark swaps the neutral surfaces and lifts the brand colours so they stay readable on dark.
import { Appearance, Platform, DevSettings } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { C, T } from './tokens';
import { CC } from '../chat/theme';

export type AppearanceMode = 'light' | 'dark' | 'system' | 'black';   // R90: 'black' = pure-black (AMOLED) dark, offered only when features.amoledTheme is on
const KEY = 'vl.appearance';
let current: AppearanceMode = 'light';

export async function loadAppearance(): Promise<AppearanceMode> {
  try { const v = await AsyncStorage.getItem(KEY); if (v === 'dark' || v === 'system' || v === 'light' || v === 'black') current = v; } catch {}
  return current;
}
export const appearanceMode = () => current;
export const isDark = (m: AppearanceMode = current) => m === 'dark' || m === 'black' || (m === 'system' && Appearance.getColorScheme() === 'dark');

/** Swap the neutral tokens for dark ones and lift brand colours for contrast. */
export function applyAppearance(m: AppearanceMode = current) {
  if (!isDark(m)) return;
  Object.assign(C, { bg: '#0B1020', surface: '#161C2F', ink: '#EEF1FA', ink2: '#D9DEEC', inkSoft: '#9AA3BD', line: '#28304A', track: '#232A40',
    violetSoft: '#1F2552', pinkSoft: '#232750', mintSoft: '#123A2E', dangerSoft: '#3D1B22', moneySoft: '#113322', warnSoft: '#3A2E10', money: '#3CCB86', warn: '#F2C14E', white: '#FFFFFF' });
  // EM-04 #360: an admin dark palette (validated for contrast on the server) overrides the built-in dark neutrals.
  try { const { TOKENS } = require('./applyTheme'); const d = TOKENS.social?.dark ?? {}; const H = /^#[0-9a-fA-F]{6}$/;
    for (const [k, v] of [['bg', d.bg], ['surface', d.card ?? d.surface], ['ink', d.ink], ['line', d.border]] as const) if (H.test(v ?? '')) (C as any)[k] = v; } catch {}
  // Brand colours used as text/icon colour on dark surfaces (active tab, links, chips) were too dark to read:
  // lift them. Buttons that use them as a background keep white text with enough contrast.
  Object.assign(C, { violet: '#7C8CF2', pink: '#8C90F5' });
  Object.assign(CC, { teal: '#5FA8E8', aqua: '#3FC1C9' });
  // T (typography) captured C.ink / C.inkSoft when tokens.ts loaded, before this ran: refresh its colours.
  for (const k of ['h1', 'h2', 'h3', 'body'] as const) (T[k] as any).color = C.ink;
  for (const k of ['small', 'tiny'] as const) (T[k] as any).color = C.inkSoft;
  Object.assign(CC, { bg: '#0A1418', surface: '#13222A', ink: '#E8F1F3', ink2: '#D2E0E3', inkSoft: '#93A6AD', line: '#25363D', track: '#1E2E34',
    tealSoft: '#16283A', aquaSoft: '#0F2E31', coralSoft: '#3A2219', sunSoft: '#0F2F2C', moneySoft: '#113322', money: '#3CCB86', them: '#1B2C33', me: '#E8F1F3' });
  try { const { TOKENS } = require('./applyTheme'); const d = TOKENS.chat?.dark ?? {}; const H = /^#[0-9a-fA-F]{6}$/;
    for (const [k, v] of [['bg', d.bg], ['surface', d.card ?? d.surface], ['ink', d.ink], ['line', d.border]] as const) if (H.test(v ?? '')) (CC as any)[k] = v; } catch {}
  // R110: the design's dark-mode brand tint (lighter, readable on the dark ground); no dark.primary = nothing changes.
  try { const { TOKENS } = require('./applyTheme'); const H = /^#[0-9a-fA-F]{6}$/; const sp = TOKENS.social?.dark?.primary, cp = TOKENS.chat?.dark?.primary;
    if (H.test(sp ?? '')) C.violet = sp; if (H.test(cp ?? '')) CC.teal = cp; } catch {}
  // R90 AMOLED: true black behind everything (saves battery on OLED screens); cards stay a step lighter so edges still show.
  if (m === 'black') { Object.assign(C, AMOLED.C); Object.assign(CC, AMOLED.CC); }
}
/** R90: Black is only allowed while the admin keeps features.amoledTheme on. Once the server config has loaded with it off,
 *  someone who picked Black moves to Dark. Returns the mode to switch to, or null to leave it. Pure (test/r90Amoled.test.ts). */
export const blackFallback = (m: AppearanceMode, features: Record<string, unknown> | null | undefined): AppearanceMode | null =>
  m === 'black' && features && features.amoledTheme !== true ? 'dark' : null;
export const AMOLED = { C: { bg: '#000000', surface: '#0E0E10', track: '#1A1A1E', line: '#2A2A30' }, CC: { bg: '#000000', surface: '#0E0E10', track: '#1A1A1E', line: '#2A2A30', them: '#16161A' } } as const;

/** Save the choice and reload once so every screen is rebuilt with it. */
export async function setAppearance(m: AppearanceMode) {
  if (m === current) return; current = m;
  await AsyncStorage.setItem(KEY, m);
  if (Platform.OS === 'web') { (globalThis as any).location?.reload(); return; }
  try { const U = require('expo-updates'); await U.reloadAsync(); } catch { try { DevSettings.reload(); } catch {} }
}

// ---- Accessibility: text size + high contrast (EM-18-022 / EM-18-024). Same pattern as Dark: applied before the app
// modules load (index.ts), saved on the device, changing one reloads the app once. System font scaling still applies
// on top (React Native Text honours the OS setting); this is an extra in-app step for people who want bigger text.
export type TextSize = 's' | 'm' | 'l' | 'xl';
export type A11y = { text: TextSize; contrast: boolean };
const A11Y_KEY = 'vl.a11y';
let a11y: A11y = { text: 'm', contrast: false };
const SCALE: Record<TextSize, number> = { s: 0.9, m: 1, l: 1.15, xl: 1.3 };

export async function loadA11y(): Promise<A11y> {
  try { const v = JSON.parse((await AsyncStorage.getItem(A11Y_KEY)) || 'null'); if (v && SCALE[v.text as TextSize]) a11y = { text: v.text, contrast: !!v.contrast }; } catch {}
  return a11y;
}
export const a11yPrefs = () => a11y;

export function applyA11y(a: A11y = a11y) {
  const f = SCALE[a.text] ?? 1;
  if (f !== 1) for (const k of Object.keys(T) as (keyof typeof T)[]) { const t = T[k] as any; t.fontSize = Math.round(t.fontSize * f); if (t.lineHeight) t.lineHeight = Math.round(t.lineHeight * f); }
  if (a.contrast) {
    const dark = isDark();
    // Stronger text and borders: secondary text becomes near-primary, lines become visible, brand text darkens/lightens.
    Object.assign(C, dark ? { ink: '#FFFFFF', ink2: '#F2F4FA', inkSoft: '#D8DDEB', line: '#7A86A8' } : { ink: '#000000', ink2: '#111111', inkSoft: '#2B2B33', line: '#5B5B66', violet: '#3B2BB5' });
    Object.assign(CC, dark ? { ink: '#FFFFFF', inkSoft: '#D6E2E6', line: '#7C9097' } : { ink: '#000000', inkSoft: '#25333A', line: '#55666D', teal: '#0D2747' });
    for (const k of ['h1', 'h2', 'h3', 'body'] as const) (T[k] as any).color = C.ink;
    for (const k of ['small', 'tiny'] as const) (T[k] as any).color = C.inkSoft;
  }
}

export async function setA11y(next: A11y) {
  if (next.text === a11y.text && next.contrast === a11y.contrast) return; a11y = next;
  await AsyncStorage.setItem(A11Y_KEY, JSON.stringify(next));
  if (Platform.OS === 'web') { (globalThis as any).location?.reload(); return; }
  try { const U = require('expo-updates'); await U.reloadAsync(); } catch { try { DevSettings.reload(); } catch {} }
}

// Appearance: Light / Dark / System, chosen by the user (Settings → Appearance) and remembered on the device.
// Like the server theme, styles are built at module load, so Dark is applied in index.ts BEFORE the app modules load,
// and changing it reloads the app once. Dark swaps the neutral surfaces and lifts the brand colours so they stay readable on dark.
import { Appearance, Platform, DevSettings } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { C, T } from './tokens';
import { CC } from '../chat/theme';

export type AppearanceMode = 'light' | 'dark' | 'system';
const KEY = 'vl.appearance';
let current: AppearanceMode = 'light';

export async function loadAppearance(): Promise<AppearanceMode> {
  try { const v = await AsyncStorage.getItem(KEY); if (v === 'dark' || v === 'system' || v === 'light') current = v; } catch {}
  return current;
}
export const appearanceMode = () => current;
export const isDark = (m: AppearanceMode = current) => m === 'dark' || (m === 'system' && Appearance.getColorScheme() === 'dark');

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
}

/** Save the choice and reload once so every screen is rebuilt with it. */
export async function setAppearance(m: AppearanceMode) {
  if (m === current) return; current = m;
  await AsyncStorage.setItem(KEY, m);
  if (Platform.OS === 'web') { (globalThis as any).location?.reload(); return; }
  try { const U = require('expo-updates'); await U.reloadAsync(); } catch { try { DevSettings.reload(); } catch {} }
}

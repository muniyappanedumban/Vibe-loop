// Appearance: Light / Dark / System, chosen by the user (Settings → Appearance) and remembered on the device.
// Like the server theme, styles are built at module load, so Dark is applied in index.ts BEFORE the app modules load,
// and changing it reloads the app once. Dark swaps the neutral surfaces and lifts the brand colours so they stay readable on dark.
import { Appearance, Platform, DevSettings } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { C, T } from './tokens';
import { CC } from '../chat/theme';

export type AppearanceMode = 'light' | 'dark' | 'system' | 'schedule';
export type Mod = 'social' | 'chat';
export type KeyboardLook = 'auto' | 'light' | 'dark';
// APPEAR-2: Glow (social) and Hush (chat) each have their own mode — e.g. Glow light + Hush dark. The admin decides which
// modes are allowed per module, whether they may differ (split) and the defaults (/app-config → appearance).
const KEY = 'vl.appearance';                 // legacy single choice (#161) — still read as the value for both modules
const KEYS: Record<Mod, string> = { social: 'vl.appearance.social', chat: 'vl.appearance.chat' };
const DEF_KEY = 'vl.appearance.defaults';    // last admin defaults seen, so first boot after sign-in respects them
const KB_KEY = 'vl.keyboard';
const AMO_KEY = 'vl.amoled';
const MYC_KEY = 'vl.mycolors';             // APPEAR-3 personal colours {glow?, hush?} (server-checked for contrast)                // pure-black dark (OLED)
const SCH_KEY = 'vl.appearance.schedule';   // admin's dark-hours window, cached
const ok = (v: any): v is AppearanceMode => v === 'light' || v === 'dark' || v === 'system' || v === 'schedule';
let cur: Record<Mod, AppearanceMode> = { social: 'light', chat: 'light' };
let chosen: Record<Mod, boolean> = { social: false, chat: false };
let kb: KeyboardLook = 'auto';
let amoled = false; let amoledAllowed = true;
type Pal = { bg: string; surface: string; ink: string; primary: string; accent: string };
let mine: { glow?: Pal; hush?: Pal } = {};
let sched = { from: '19:00', to: '07:00' };
const mins = (t: string) => { const [h, m] = t.split(':').map(Number); return h * 60 + m; };
/** Inside the dark-hours window right now (phone time)? Handles windows that cross midnight. */
export function inDarkHours(d = new Date()) { const n = d.getHours() * 60 + d.getMinutes(), f = mins(sched.from), t = mins(sched.to); return f < t ? n >= f && n < t : n >= f || n < t; }

export async function loadAppearance(): Promise<Record<Mod, AppearanceMode>> {
  try {
    const [legacy, so, ch, defs, k, amo, sc] = await Promise.all([KEY, KEYS.social, KEYS.chat, DEF_KEY, KB_KEY, AMO_KEY, SCH_KEY].map(x => AsyncStorage.getItem(x)));
    amoled = amo === '1'; try { mine = JSON.parse((await AsyncStorage.getItem(MYC_KEY)) || '{}') || {}; } catch {} if (sc) { const v = JSON.parse(sc); if (v?.from && v?.to) sched = v; if (v?.amoledAllowed === false) amoledAllowed = false; }
    const d = defs ? JSON.parse(defs) : {};
    for (const [m, v] of [['social', so], ['chat', ch]] as [Mod, string | null][]) {
      const pick = ok(v) ? v : ok(legacy) ? legacy : ok(d[m]) ? d[m] : (m === 'chat' ? 'system' : 'light');
      cur[m] = pick; chosen[m] = ok(v) || ok(legacy);
    }
    if (k === 'light' || k === 'dark' || k === 'auto') kb = k;
  } catch {}
  return cur;
}
export const appearanceMode = (m: Mod = 'social') => cur[m];
export const appearanceModes = () => ({ ...cur });
export const isDark = (m: AppearanceMode | Mod = 'social') => { const v = ok(m) ? m : cur[m]; return v === 'dark' || (v === 'system' && Appearance.getColorScheme() === 'dark') || (v === 'schedule' && inDarkHours()); };
export const amoledOn = () => amoled && amoledAllowed;
export async function setAmoled(v: boolean) { amoled = v; await AsyncStorage.setItem(AMO_KEY, v ? '1' : '0'); try { const U = require('expo-updates'); await U.reloadAsync(); } catch { try { DevSettings.reload(); } catch {} } }
/** iOS keyboard look for a module's text fields (Android always follows the system keyboard). */
export const keyboardLook = (m: Mod): 'light' | 'dark' | 'default' => kb === 'auto' ? (isDark(m) ? 'dark' : 'light') : kb;
export const keyboardChoice = () => kb;
export async function setKeyboardLook(v: KeyboardLook) { kb = v; await AsyncStorage.setItem(KB_KEY, v); }

/** Called after /app-config loads: remember the admin defaults; if the user never chose and they changed, apply on next start. */
export async function syncAppearanceDefaults(a?: { defaults?: Partial<Record<Mod, AppearanceMode>>; modes?: Partial<Record<Mod, AppearanceMode[]>>; schedule?: { from: string; to: string }; amoled?: { enabled: boolean } }) {
  if (!a) return;
  try { await AsyncStorage.setItem(DEF_KEY, JSON.stringify(a.defaults ?? {})); await AsyncStorage.setItem(SCH_KEY, JSON.stringify({ ...(a.schedule ?? sched), amoledAllowed: a.amoled?.enabled !== false })); } catch {}
  for (const m of ['social', 'chat'] as Mod[]) {   // a mode the admin no longer allows falls back to the default
    const allowed = a.modes?.[m]; if (allowed && !allowed.includes(cur[m]) && chosen[m]) { chosen[m] = false; try { await AsyncStorage.removeItem(KEYS[m]); } catch {} }
  }
}

/** Swap the neutral tokens for dark ones and lift brand colours for contrast. */
export function applyAppearance(_m?: unknown) {
  if (isDark('social')) applyGlowDark();
  if (isDark('chat')) applyHushDark();
  const g = mine.glow, h = mine.hush;   // personal colours win over light/dark (already WCAG-checked by the server)
  if (g) { Object.assign(C, { bg: g.bg, surface: g.surface, ink: g.ink, ink2: g.ink, violet: g.primary, pink: g.accent });
    for (const k of ['h1', 'h2', 'h3', 'body'] as const) (T[k] as any).color = C.ink; }
  if (h) Object.assign(CC, { bg: h.bg, surface: h.surface, ink: h.ink, ink2: h.ink, teal: h.primary, aqua: h.accent });
}
/** After /app-config: fetch my colours (only when the admin has the colour studio on) and keep them for the next start. */
export async function syncMyColors(enabled?: boolean) {
  try {
    if (!enabled) { await AsyncStorage.removeItem(MYC_KEY); return; }
    const { call, online } = require('../lib/api'); if (!online()) return;
    const r = await call('GET', '/me/theme-colors'); await AsyncStorage.setItem(MYC_KEY, JSON.stringify(r?.colors ?? {}));
  } catch {}
}
export const myColors = () => mine;
export function restartToApply() { if (Platform.OS === 'web') { (globalThis as any).location?.reload(); return; } try { const U = require('expo-updates'); U.reloadAsync(); } catch { try { DevSettings.reload(); } catch {} } }
function applyGlowDark() {
  Object.assign(C, { bg: '#0B1020', surface: '#161C2F', ink: '#EEF1FA', ink2: '#D9DEEC', inkSoft: '#9AA3BD', line: '#28304A', track: '#232A40',
    violetSoft: '#1F2552', pinkSoft: '#232750', mintSoft: '#123A2E', dangerSoft: '#3D1B22', moneySoft: '#113322', warnSoft: '#3A2E10', money: '#3CCB86', warn: '#F2C14E', white: '#FFFFFF' });
  // EM-04 #360: an admin dark palette (validated for contrast on the server) overrides the built-in dark neutrals.
  try { const { TOKENS } = require('./applyTheme'); const d = TOKENS.social?.dark ?? {}; const H = /^#[0-9a-fA-F]{6}$/;
    for (const [k, v] of [['bg', d.bg], ['surface', d.card ?? d.surface], ['ink', d.ink], ['line', d.border]] as const) if (H.test(v ?? '')) (C as any)[k] = v; } catch {}
  // Brand colours used as text/icon colour on dark surfaces (active tab, links, chips) were too dark to read:
  // lift them. Buttons that use them as a background keep white text with enough contrast.
  Object.assign(C, { violet: '#7C8CF2', pink: '#8C90F5' });
  // T (typography) captured C.ink / C.inkSoft when tokens.ts loaded, before this ran: refresh its colours.
  for (const k of ['h1', 'h2', 'h3', 'body'] as const) (T[k] as any).color = C.ink;
  for (const k of ['small', 'tiny'] as const) (T[k] as any).color = C.inkSoft;
  if (amoledOn()) Object.assign(C, { bg: '#000000', surface: '#0B0B0F', line: '#1C1C24', track: '#15151C' });
}
function applyHushDark() {
  Object.assign(CC, { teal: '#5FA8E8', aqua: '#3FC1C9' });
  Object.assign(CC, { bg: '#0A1418', surface: '#13222A', ink: '#E8F1F3', ink2: '#D2E0E3', inkSoft: '#93A6AD', line: '#25363D', track: '#1E2E34',
    tealSoft: '#16283A', aquaSoft: '#0F2E31', coralSoft: '#3A2219', sunSoft: '#0F2F2C', moneySoft: '#113322', money: '#3CCB86', them: '#1B2C33', me: '#E8F1F3' });
  if (amoledOn()) Object.assign(CC, { bg: '#000000', surface: '#0A0D0E', line: '#1A2226', track: '#121A1D', them: '#11191C' });
}

/** CAT10K M004 a4 — preview palettes (the built-in light/dark values, so a look can be previewed before the app restarts). */
export type PreviewPal = { bg: string; surface: string; ink: string; primary: string };
export function previewPalette(mod: Mod, mode: AppearanceMode): PreviewPal {
  const dark = isDark(mode); const p = (mine as any)[mod === 'social' ? 'glow' : 'hush'];
  if (p) return { bg: p.bg, surface: p.surface, ink: p.ink, primary: p.primary };
  const amo = dark && amoledOn();
  if (mod === 'social') return dark ? { bg: amo ? '#000000' : '#0B1020', surface: amo ? '#0B0B0F' : '#161C2F', ink: '#EEF1FA', primary: '#7C8CF2' } : { bg: '#F3F4F8', surface: '#FFFFFF', ink: '#0E1838', primary: '#1B2A7A' };
  return dark ? { bg: amo ? '#000000' : '#0A1418', surface: amo ? '#0A0D0E' : '#13222A', ink: '#E8F1F3', primary: '#5FA8E8' } : { bg: '#F1F6F7', surface: '#FFFFFF', ink: '#0C1E28', primary: '#173B66' };
}

/** CAT10K theme reset: forget my choices (modes, AMOLED, keyboard) so the admin defaults apply, and clear chat wallpapers/bubbles. */
export async function resetAppearance() {
  try { const { call, online } = require('../lib/api'); if (online()) await call('POST', '/me/appearance/reset'); } catch {}
  await AsyncStorage.multiRemove([KEY, KEYS.social, KEYS.chat, KB_KEY, AMO_KEY, 'vl.glow.homeWallpaper', MYC_KEY]);
  try { const { call, online } = require('../lib/api'); if (online()) { await call('DELETE', '/me/theme-colors?module=glow'); await call('DELETE', '/me/theme-colors?module=hush'); } } catch {}
  if (Platform.OS === 'web') { (globalThis as any).location?.reload(); return; }
  try { const U = require('expo-updates'); await U.reloadAsync(); } catch { try { DevSettings.reload(); } catch {} }
}

/** Save the choice (one module, or both) and reload once so every screen is rebuilt with it. */
export async function setAppearance(m: AppearanceMode | Partial<Record<Mod, AppearanceMode>>) {
  const next = ok(m) ? { social: m, chat: m } : { ...cur, ...m };
  if (next.social === cur.social && next.chat === cur.chat) return;
  cur = next as Record<Mod, AppearanceMode>; chosen = { social: true, chat: true };
  await Promise.all([AsyncStorage.setItem(KEYS.social, cur.social), AsyncStorage.setItem(KEYS.chat, cur.chat), AsyncStorage.removeItem(KEY)]);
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

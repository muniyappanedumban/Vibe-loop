// Appearance: chosen by the person (Settings → Appearance), remembered on the device, applied BEFORE the app modules load
// (index.ts); changing it reloads the app once. R114 port of APPEAR-2/3 (feat/appearance-restack-vibeloop3, c04a2e714) onto
// R90 Black + R110 designs: Glow (social) and Hush (chat) each have a mode; the admin decides the allowed modes, whether they
// may differ (split), the defaults and the dark-hours window (/app-config → appearance). Missing config = today's behaviour.
import { Appearance, Platform, DevSettings } from 'react-native';
import { cleanFont, fontStyle, type FontId } from './fonts';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { TEXT_MIN, C, R, T, S, SCALE as SPACE_SCALE, SIZE_SCALE, sp } from './tokens';
import { isMode, inWindow, startMode, darkNow, inForce, applyChoice, startPair, densityFactor, type Density } from './appearanceRules';
import { CC } from '../chat/theme';
import { isDeep, tones } from './ownTones';

export type AppearanceMode = 'light' | 'dark' | 'system' | 'schedule' | 'black' | 'glass';   // R90: 'black' = pure-black (AMOLED), only with features.amoledTheme
export type Mod = 'social' | 'chat';
export type KeyboardLook = 'auto' | 'light' | 'dark';
const KEY = 'vl.appearance';                 // today's single choice: still read as the value for both modules
const KEYS: Record<Mod, string> = { social: 'vl.appearance.social', chat: 'vl.appearance.chat' };
const DEF_KEY = 'vl.appearance.defaults'; const KB_KEY = 'vl.keyboard'; const MYC_KEY = 'vl.mycolors'; const SCH_KEY = 'vl.appearance.schedule'; const AMO_KEY = 'vl.amoled';   // AMO_KEY: the released app's pure-black choice, still honoured
const ok = (v: any): v is AppearanceMode => isMode(v);
let split = true; let oldBlack = false;   // oldBlack: chosen in the released app, and Black is allowed
let cur: Record<Mod, AppearanceMode> = { social: 'light', chat: 'light' };
let chosen: Record<Mod, boolean> = { social: false, chat: false };
let kb: KeyboardLook = 'auto';
type Pal = { bg: string; surface: string; ink: string; primary: string; accent: string };
let mine: { glow?: Pal; hush?: Pal } = {};
let sched = { from: '19:00', to: '07:00' };
import { sunTimes } from './sunTimes';
import { DOT } from '../lib/rajiSide';
export { sunTimes };
/** "Dark at dusk" (Handy answers, OFF): the person's own town. While it is there the light look turns dark from sunset to sunrise in this town. */
const DUSK_KEY = 'vl.appearance.dusk'; let dusk: { name: string; lat: number; lon: number } | null = null;
export const duskAt = () => dusk;
export async function setDusk(v: typeof dusk) { dusk = v; await (v ? AsyncStorage.setItem(DUSK_KEY, JSON.stringify(v)) : AsyncStorage.removeItem(DUSK_KEY)).catch(() => {}); }
const lookNow = (m: Mod) => darkNow(cur[m] as any, Appearance.getColorScheme() === 'dark', cur[m] === 'schedule' && inDarkHours()) || (!!dusk && cur[m] === 'light' && inDarkHours());
/** The sun went down or came up since the look was put on, or the choice changed: dressed again, the open page stays. Nothing happens when it already fits. */
export function redressForDusk() { if (began && (['social', 'chat'] as Mod[]).some(m => (cur[m] === 'light' || cur[m] === 'schedule') && began![m] !== lookNow(m))) applyNow(); }
export function inDarkHours(d = new Date()) {
  const sun = dusk ? sunTimes(d, dusk.lat, dusk.lon) : sched.from === 'sunset' ? sunTimes(d) : null;   // owner 21 Dec ideas: auto look by sunset; staff set schedule.from 'sunset' (to 'sunrise')
  return inWindow(d.getHours() * 60 + d.getMinutes(), sun ? sun.set : sched.from, sun ? sun.rise : sched.to);
}


export async function loadAppearance(): Promise<Record<Mod, AppearanceMode>> {
  try {
    const [legacy, so, ch, defs, k, sc, myc, amo, du] = await Promise.all([KEY, KEYS.social, KEYS.chat, DEF_KEY, KB_KEY, SCH_KEY, MYC_KEY, AMO_KEY, DUSK_KEY].map(x => AsyncStorage.getItem(x)));
    try { const v = JSON.parse(du || 'null'); dusk = v && Number.isFinite(v.lat) && Number.isFinite(v.lon) ? { name: String(v.name), lat: v.lat, lon: v.lon } : null; } catch { dusk = null; }
    try { mine = JSON.parse(myc || '{}') || {}; } catch {}
    let may: Partial<Record<Mod, any>> = {};
    if (sc) { try { const v = JSON.parse(sc); may = v?.modes ?? {}; oldBlack = amo === '1' && v?.amoledAllowed === true; if (v?.from && v?.to) sched = { from: v.from, to: v.to }; if (v?.split === false) split = false; } catch {} }
    const d = defs ? JSON.parse(defs) : {};
    for (const [m, v] of [['social', so], ['chat', ch]] as [Mod, string | null][]) { const own = inForce(v, may[m]), old = inForce(legacy, may[m]); cur[m] = startMode(m, own, old, d[m]) as AppearanceMode; chosen[m] = !!(own || old); }
    cur = startPair(cur as any, split) as Record<Mod, AppearanceMode>;
    if (k === 'light' || k === 'dark' || k === 'auto') kb = k;
  } catch {}
  return cur;
}
export const appearanceMode = (m: Mod = 'social') => cur[m];
export const appearanceModes = () => ({ ...cur });
/** null: never chosen, the admin's defaults apply. */
export const appearanceChosen = () => (chosen.social || chosen.chat ? { ...cur } : null);
let began: Record<Mod, boolean> | null = null;   // styles are made once, at start: a module keeps that look until the app restarts, also when the phone turns dark later
const ownPal = (m: Mod) => mine[m === 'social' ? 'glow' : 'hush'];
/** A person's own colours decide by their ground: the clock of the phone, the keyboard and the greys fit it. */
export const isDark = (m: AppearanceMode | Mod = 'social') => { if (!ok(m)) { if (began) return began[m]; const p = ownPal(m); return p ? isDeep(p.bg) : lookNow(m); } return darkNow(m as any, Appearance.getColorScheme() === 'dark', m === 'schedule' && inDarkHours()); };
export const keyboardLook = (m: Mod): 'light' | 'dark' | 'default' => kb === 'auto' ? (isDark(m) ? 'dark' : 'light') : kb;
export const keyboardChoice = () => kb;
export async function setKeyboardLook(v: KeyboardLook) { kb = v; await AsyncStorage.setItem(KB_KEY, v); }

/** After /app-config: remember the admin's defaults, window, split and allowed modes for the next start. A person's own choice is never deleted here. */
export async function syncAppearanceDefaults(a?: { defaults?: Partial<Record<Mod, AppearanceMode>>; modes?: Partial<Record<Mod, AppearanceMode[]>>; schedule?: { from: string; to: string }; split?: boolean }, black = false) {
  if (!a) return;
  split = a.split !== false;
  try { await AsyncStorage.setItem(DEF_KEY, JSON.stringify(a.defaults ?? {})); await AsyncStorage.setItem(SCH_KEY, JSON.stringify({ ...(a.schedule ?? sched), split, modes: a.modes ?? {}, amoledAllowed: black })); } catch {}
}

/** Swap the neutral tokens for dark ones per module; then the design's dark tint (R110), Black (R90) and personal colours (APPEAR-3). */
export function applyAppearance(_m?: unknown) {
  began ??= { social: isDark('social'), chat: isDark('chat') };
  if (isDark('social')) applyGlowDark(cur.social === 'black' || oldBlack);
  if (isDark('chat')) applyHushDark(cur.chat === 'black' || oldBlack);
  const g = mine.glow, h = mine.hush;   // personal colours win (already WCAG-checked by the server)
  if (g) { const t = tones(g); Object.assign(C, { bg: g.bg, surface: g.surface, ink: g.ink, ink2: g.ink, violet: g.primary, pink: g.accent, inkSoft: t.inkSoft, line: t.line, track: t.track, violetSoft: t.soft, pinkSoft: t.accentSoft }); for (const k of ['h1', 'h2', 'h3', 'body'] as const) (T[k] as any).color = C.ink; for (const k of ['small', 'tiny'] as const) (T[k] as any).color = C.inkSoft; }
  if (h) { const t = tones(h); Object.assign(CC, { bg: h.bg, surface: h.surface, ink: h.ink, ink2: h.ink, teal: h.primary, aqua: h.accent, inkSoft: t.inkSoft, line: t.line, track: t.track, tealSoft: t.soft, aquaSoft: t.accentSoft }); }
}
const H = /^#[0-9a-fA-F]{6}$/;
function applyGlowDark(black: boolean) {
  Object.assign(C, { bg: '#0B1020', surface: '#161C2F', ink: '#EEF1FA', ink2: '#D9DEEC', inkSoft: '#9AA3BD', line: '#28304A', track: '#232A40',
    violetSoft: '#1F2552', pinkSoft: '#232750', mintSoft: '#123A2E', dangerSoft: '#3D1B22', moneySoft: '#113322', warnSoft: '#3A2E10', money: '#3CCB86', warn: '#F2C14E', white: '#FFFFFF' });
  try { const { TOKENS } = require('./applyTheme'); const d = TOKENS.social?.dark ?? {};
    for (const [k, v] of [['bg', d.bg], ['surface', d.card ?? d.surface], ['ink', d.ink], ['line', d.border]] as const) if (H.test(v ?? '')) (C as any)[k] = v; } catch {}
  Object.assign(C, { violet: '#7C8CF2', pink: '#8C90F5' });
  // R110: the design's dark-mode brand tint (lighter, readable on the dark ground); no dark.primary = nothing changes.
  try { const { TOKENS } = require('./applyTheme'); const sp = TOKENS.social?.dark?.primary; if (H.test(sp ?? '')) C.violet = sp; } catch {}
  for (const k of ['h1', 'h2', 'h3', 'body'] as const) (T[k] as any).color = C.ink;
  for (const k of ['small', 'tiny'] as const) (T[k] as any).color = C.inkSoft;
  if (black) Object.assign(C, AMOLED.C);
}
function applyHushDark(black: boolean) {
  Object.assign(CC, { teal: '#5FA8E8', aqua: '#3FC1C9' });
  Object.assign(CC, { bg: '#0A1418', surface: '#13222A', ink: '#E8F1F3', ink2: '#D2E0E3', inkSoft: '#93A6AD', line: '#25363D', track: '#1E2E34',
    tealSoft: '#16283A', aquaSoft: '#0F2E31', coral: '#FF7A59', coralSoft: '#3A2219', sunSoft: '#0F2F2C', moneySoft: '#113322', money: '#3CCB86', them: '#1B2C33', me: '#E8F1F3' });
  try { const { TOKENS } = require('./applyTheme'); const d = TOKENS.chat?.dark ?? {};
    for (const [k, v] of [['bg', d.bg], ['surface', d.card ?? d.surface], ['ink', d.ink], ['line', d.border]] as const) if (H.test(v ?? '')) (CC as any)[k] = v; } catch {}
  try { const { TOKENS } = require('./applyTheme'); const cp = TOKENS.chat?.dark?.primary; if (H.test(cp ?? '')) CC.teal = cp; } catch {}
  if (black) Object.assign(CC, AMOLED.CC);
}
/** R90: Black only while the admin keeps features.amoledTheme on; once config loaded with it off, Black moves to Dark. Pure. */
export const blackFallback = (m: AppearanceMode, features: Record<string, unknown> | null | undefined): AppearanceMode | null =>
  m === 'black' && features && features.amoledTheme !== true ? 'dark' : null;
export const AMOLED = { C: { bg: '#000000', surface: '#0E0E10', track: '#1A1A1E', line: '#2A2A30' }, CC: { bg: '#000000', surface: '#0E0E10', track: '#1A1A1E', line: '#2A2A30', them: '#16161A' } } as const;

/** After /app-config: my colours (only while the admin's colour studio is on), kept for the next start. */
export async function syncMyColors(enabled?: boolean) {
  try {
    if (enabled !== true) { await AsyncStorage.removeItem(MYC_KEY); return; }
    const { call, online } = require('../lib/api'); if (!online()) return;
    const { scope, same } = require('../lib/accountScope'); const { phoneColorsOn, phonePals } = require('../lib/phoneColors'); const { shownPals } = require('../lib/phoneColorsRule');
    const at = scope(); const phone = await phonePals(); const r = await call('GET', '/me/theme-colors'); if (!same(at)) return;   // another account came in meanwhile: its own sync writes
    await AsyncStorage.setItem(MYC_KEY, JSON.stringify(shownPals(r?.colors, r?.enabled === false ? {} : phone, phoneColorsOn())));
  } catch {}
}
export const myColors = () => mine;
async function reloadApp() { if (Platform.OS === 'web') { (globalThis as any).location?.reload(); return; } try { await require('../lib/resumeScreen').keepForLookChange(); } catch {} try { const U = require('expo-updates'); U.reloadAsync(); } catch { try { DevSettings.reload(); } catch {} } }
export const restartToApply = reloadApp;

/** Own colours the server has already kept (colours from a photo): for the next start, and put on at once. null takes them off again. */
export async function wearColours(next: Partial<Record<'glow' | 'hush', Pal | null>>) {
  mine = { ...mine }; for (const m of ['glow', 'hush'] as const) if (m in next) { const p = next[m]; if (p) mine[m] = p; else delete mine[m]; }
  await AsyncStorage.setItem(MYC_KEY, JSON.stringify(mine)); applyNow();
}

/** Preview palettes (built-in light/dark), so a look can be seen before the app restarts. */
export type PreviewPal = { bg: string; surface: string; ink: string; primary: string };
export function previewPalette(mod: Mod, mode: AppearanceMode): PreviewPal {
  const dark = isDark(mode); const p = (mine as any)[mod === 'social' ? 'glow' : 'hush']; if (p) return { bg: p.bg, surface: p.surface, ink: p.ink, primary: p.primary };
  const blk = mode === 'black' || oldBlack;
  if (mod === 'social') return dark ? { bg: blk ? '#000000' : '#0B1020', surface: blk ? '#0E0E10' : '#161C2F', ink: '#EEF1FA', primary: '#7C8CF2' } : { bg: '#F3F4F8', surface: '#FFFFFF', ink: '#0E1838', primary: '#1B2A7A' };
  return dark ? { bg: blk ? '#000000' : '#0A1418', surface: blk ? '#0E0E10' : '#13222A', ink: '#E8F1F3', primary: '#5FA8E8' } : { bg: '#F1F6F7', surface: '#FFFFFF', ink: '#0C1E28', primary: '#173B66' };
}
/** Reset: forget my looks so the admin defaults apply, and clear wallpapers / my colours on the server. */
export async function resetAppearance() {
  try { const { call, online } = require('../lib/api'); if (online()) await call('POST', '/me/appearance/reset'); } catch {}
  try { await require('../lib/phoneColors').forgetPals(); } catch {}
  await AsyncStorage.multiRemove([KEY, KEYS.social, KEYS.chat, KB_KEY, AMO_KEY, 'vl.glow.homeWallpaper', MYC_KEY]);
  try { const { call, online } = require('../lib/api'); if (online()) { await call('DELETE', '/me/theme-colors?module=glow'); await call('DELETE', '/me/theme-colors?module=hush'); } } catch {}
  reloadApp();
}
/** Save the choice (one mode for both, or per module) and reload once. A single mode also keeps today's KEY so older code paths read it. */
export async function setAppearance(m: AppearanceMode | Partial<Record<Mod, AppearanceMode>>, restart = true) {
  const next = ok(m) ? { social: m, chat: m } : (applyChoice(cur as any, m as any, split) as Record<Mod, AppearanceMode>);
  if (next.social === cur.social && next.chat === cur.chat && !oldBlack) return;
  if (oldBlack) { oldBlack = false; await AsyncStorage.removeItem(AMO_KEY); }   // from now on the choice itself says Black or not
  cur = next; chosen = { social: true, chat: true };
  await Promise.all([AsyncStorage.setItem(KEYS.social, cur.social), AsyncStorage.setItem(KEYS.chat, cur.chat), cur.social === cur.chat ? AsyncStorage.setItem(KEY, cur.social) : AsyncStorage.removeItem(KEY)]);
  if (restart) applyNow();
}
/** Light / dark / glass apply live: the tokens are dressed again and the tree redrawn, the app and the open screen stay. A build without the live hook (old entry file) restarts as before. */
/** Dressed again from the tokens as shipped, the open page stays (a festival began or ended). */
export const relook = () => applyNow();
function applyNow() {
  began = null;      // the modules' dark/light answer was fixed at start; a live change decides it again from the new choice (else isDark kept the old look)
  try { const L = require('./liveSheet'); if (L.relookTokens()) { L.markLookChange(Date.now()); require('./themeVersion').remountTheme(); return; } } catch {}
  reloadApp();
}

// ---- Accessibility: text size + high contrast (EM-18-022 / EM-18-024). Same pattern as Dark: applied before the app
// modules load (index.ts), saved on the device, changing one reloads the app once. System font scaling still applies
// on top (React Native Text honours the OS setting); this is an extra in-app step for people who want bigger text.
export type TextSize = 's' | 'm' | 'l' | 'xl';
export type A11y = { text: TextSize; contrast: boolean; icons?: 'thin' | 'regular' | 'bold'; corners?: 'round' | 'square'; colours?: 'normal' | 'safe'; reading?: boolean; density?: Density };   // density: UX lane 1 (lookDensity, OFF)   // owner 21 Dec looks: icon weight, corner style, colour-safe (each its own switch, OFF)
const A11Y_KEY = 'vl.a11y';
let a11y: A11y = { text: 'm', contrast: false };
const SCALE: Record<TextSize, number> = { s: 0.9, m: 1, l: 1.15, xl: 1.3 };

export async function loadA11y(): Promise<A11y> {
  try { const v = JSON.parse((await AsyncStorage.getItem(A11Y_KEY)) || 'null'); if (v && SCALE[v.text as TextSize]) a11y = { text: v.text, contrast: !!v.contrast, icons: v.icons, corners: v.corners, colours: v.colours, reading: v.reading === true, ...(v.density === 'compact' ? { density: 'compact' as const } : {}) }; } catch {}
  try { densityAllowed = densitySaved = (await AsyncStorage.getItem(DENSITY_KEY)) === '1'; } catch {}
  try { slim = slimSaved = (await AsyncStorage.getItem(SLIM_KEY)) === '1'; } catch {}
  return a11y;
}
export const a11yPrefs = () => a11y;
// UX lane 1 density: spacing is drawn when the screens load, so the admin's switch (as last seen) and the choice count from the next start.
const DENSITY_KEY = 'vl.density.allowed'; let densityAllowed = false, densitySaved: boolean | null = null; const SPACE0 = { s: SPACE_SCALE.space, v: SIZE_SCALE.space };
/** Slim pages (features.slimPages, OFF; owner 27 Dec: "padding is too high, make it a little smaller"): less room round and between things and slightly smaller words, on every page,
 *  for whoever has not chosen bigger text. Like the spacing choice it is put on when the app starts. */
const SLIM_KEY = 'vl.slim'; let slim = false, slimSaved: boolean | null = null; export const SLIM = { space: 0.8, text: 0.95, side: 12 };
export const slimNow = () => slim;
export const pageSide = (was: number) => (slim ? Math.min(was, Math.max(SLIM.side, DOT.w + 4)) : was);   // RAJI's tab rests in this strip: a slim page never makes it narrower than the tab and 4 clear, so the tab covers no control
export function allowSlim(on: boolean) { if (slimSaved === on) return; slimSaved = on; AsyncStorage.setItem(SLIM_KEY, on ? '1' : '0').catch(() => {}); }
export function allowDensity(on: boolean) { if (densitySaved === on) return; densitySaved = on; AsyncStorage.setItem(DENSITY_KEY, on ? '1' : '0').catch(() => {}); }
function wearDensity(d: Density | undefined) {
  const f = Math.min(densityFactor(d, densityAllowed), slim ? SLIM.space : 1); SPACE_SCALE.space = SPACE0.s * f; SIZE_SCALE.space = SPACE0.v * f;   // from the saved base: applying twice never shrinks twice
  Object.assign(S, { xs: sp(5), sm: sp(10), md: sp(15), lg: sp(20), xl: sp(30), xxl: sp(40) });
}
export const appTextScale = () => SCALE[a11y.text] ?? 1;

export function applyA11y(a: A11y = a11y) {
  const small = slim && a.text === 'm'; const f = small ? SLIM.text : SCALE[a.text] ?? 1; wearDensity(a.density);
  (globalThis as any).__fz = f === 1 ? undefined : (n: number, limit: number) => (small ? (n < 13 || n > limit ? n : Math.round(n * f * 2) / 2) : n <= limit ? Math.max(Math.min(n, TEXT_MIN), Math.round(n * f)) : n);   // never under the smallest readable size; sizes written inline (scripts/babel-text-size.js)
  if (f !== 1) for (const k of Object.keys(T) as (keyof typeof T)[]) { const t = T[k] as any; if (small && t.fontSize < 13) continue; t.fontSize = Math.max(TEXT_MIN, Math.round(t.fontSize * f)); if (t.lineHeight) t.lineHeight = Math.round(t.lineHeight * f); }
  (globalThis as any).__iconStroke = a.icons === 'thin' ? 1.4 : a.icons === 'bold' ? 2.6 : undefined;
  if (a.corners === 'square') Object.assign(R, { sm: 4, md: 6, lg: 8 });
  if (a.reading) { const b = T.body as any; b.lineHeight = Math.round((b.lineHeight || b.fontSize * 1.4) * 1.25); b.letterSpacing = 0.2; }   // reading look: roomier lines for long text
  if (a.colours === 'safe') Object.assign(C, { violet: '#0072B2', pink: '#56B4E9', tangerine: '#E69F00', danger: '#D55E00' });      // Okabe-Ito: told apart by most colour-blind people
  if (a.contrast) {
    const dark = isDark();
    // Stronger text and borders: secondary text becomes near-primary, lines become visible, brand text darkens/lightens.
    Object.assign(C, dark ? { ink: '#FFFFFF', ink2: '#F2F4FA', inkSoft: '#D8DDEB', line: '#7A86A8' } : { ink: '#000000', ink2: '#111111', inkSoft: '#2B2B33', line: '#5B5B66', violet: '#3B2BB5' });
    Object.assign(CC, dark ? { ink: '#FFFFFF', inkSoft: '#D6E2E6', line: '#7C9097' } : { ink: '#000000', inkSoft: '#25333A', line: '#55666D', teal: '#0D2747' });
    for (const k of ['h1', 'h2', 'h3', 'body'] as const) (T[k] as any).color = C.ink;
    for (const k of ['small', 'tiny'] as const) (T[k] as any).color = C.inkSoft;
  }
}

// ---- The person's own font: theme/fonts.ts. `off`: the admin's switch was off when the settings last came, so the choice waits.
const FONT_KEY = 'vl.font'; let font: FontId = 'standard', fontOff = true;
const wearFont = () => { (globalThis as any).__ff = fontStyle(font, Platform.OS, !fontOff); };
export const fontPref = () => font;
export async function loadFont() { try { const v = JSON.parse((await AsyncStorage.getItem(FONT_KEY)) || 'null'); font = cleanFont(v?.font, Platform.OS); fontOff = v?.off !== false; } catch { /* standard */ } wearFont(); }
const keepFont = () => AsyncStorage.setItem(FONT_KEY, JSON.stringify({ font, off: fontOff })).catch(() => {});
/** The admin's switch: takes effect on the next thing drawn, without a restart. */
export function allowFont(on: boolean) { if (fontOff === !on) return; fontOff = !on; wearFont(); keepFont(); }
export async function setFont(next: FontId) { if (next === font) return; font = next; fontOff = false; wearFont(); await keepFont(); await restartToApply(); }

export async function setA11y(next: A11y, restart = true) {
  if (next.text === a11y.text && next.contrast === a11y.contrast && next.icons === a11y.icons && next.corners === a11y.corners && next.colours === a11y.colours && !!next.reading === !!a11y.reading && next.density === a11y.density) return; a11y = next;
  await AsyncStorage.setItem(A11Y_KEY, JSON.stringify(next)); if (!restart) return;
  if (Platform.OS === 'web') { (globalThis as any).location?.reload(); return; }
  try { await require('../lib/resumeScreen').keepForLookChange(); } catch {} try { const U = require('expo-updates'); await U.reloadAsync(); } catch { try { DevSettings.reload(); } catch {} }
}

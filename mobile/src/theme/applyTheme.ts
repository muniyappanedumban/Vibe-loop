// Server-driven theming. Admin edits theme layers → /app-config returns `theme` (+hash).
// Styles across the app are created at module load, so a theme is applied BEFORE the app modules load (see index.ts),
// and a changed theme triggers one app reload. No secrets, no remote code — only validated colour values and variants.
import { Platform, DevSettings } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { C, PRISM, R, T, VIVID, S, ICON } from './tokens';
import { CC, AQUA, BUBBLE_THEMES } from '../chat/theme';
import { design, dressed, type Designs } from './designs';
import { ELEVEN, isEleven } from './eleven';

/** EM-04 design tokens (vibeloop3 #360). All optional: an absent token keeps the built-in value. Validated (incl. WCAG
 *  contrast) on the server; the app re-checks shapes and ignores anything unexpected. */
export type Tokens = { border?: string; button?: string; buttonInk?: string; card?: string; gradient?: string[];
  type?: { scale?: number; bodySize?: number; headingWeight?: number; bodyWeight?: number };
  sizes?: { icon?: number; cardRadius?: number; buttonRadius?: number; spacing?: number; screenPadding?: number };
  motion?: { enabled?: boolean; durationMs?: number; transition?: string }; variants?: Record<string, string>;
  dark?: { bg?: string; surface?: string; ink?: string; border?: string; card?: string; primary?: string }; logo?: string; splash?: { text?: string; image?: string; bg?: string } };
export type ModTheme = Tokens & { preset?: string; primary: string; secondary: string; tertiary?: string; accent: string; bg: string; surface: string; ink: string; navStyle: string; radius: 'sharp' | 'soft' | 'round'; density?: 'compact' | 'comfy' };
export type Theme = { social: ModTheme; chat: ModTheme; hash?: string; campaign?: { key: string; name: string; endAt: number } | null; designs?: Designs | null };
export const TOKENS: { social: Tokens; chat: Tokens } = { social: {}, chat: {} };  // read by components that use variants/motion/logo
const KEY = 'vibeloop-theme-applied';
const HEX = /^#[0-9a-fA-F]{6}$/;
const mix = (hex: string, w: number) => { const n = parseInt(hex.slice(1), 16); const c = [n >> 16, (n >> 8) & 255, n & 255].map(v => Math.round(v + (255 - v) * w)); return '#' + c.map(v => v.toString(16).padStart(2, '0')).join(''); };
const soften = (hex: string, w = 0.86) => (HEX.test(hex) ? mix(hex, w) : hex);
export const NAV = { social: 'dock', chat: 'dock' } as Record<'social' | 'chat', string>;

export function applyTheme(t: Theme | null) {
  if (!t) return;
  const s = t.social, c = t.chat;
  if (s && [s.primary, s.secondary, s.accent, s.bg, s.surface, s.ink].every(x => HEX.test(x))) {
    Object.assign(C, { violet: s.primary, violetSoft: soften(s.primary), pink: s.secondary, pinkSoft: soften(s.secondary, 0.88), tangerine: s.tertiary && HEX.test(s.tertiary) ? s.tertiary : C.tangerine, lime: s.accent, bg: s.bg, surface: s.surface, ink: s.ink, night: s.ink, line: mix(s.ink, 0.88) });
    for (const k of ['h1', 'h2', 'h3', 'body'] as const) (T[k] as any).color = C.ink;   // T captured the old ink at load
    for (const k of ['small', 'tiny'] as const) (T[k] as any).color = C.inkSoft;
    (VIVID as any)[0] = s.accent;
    (PRISM as any)[0] = s.primary; (PRISM as any)[1] = s.secondary; (PRISM as any)[2] = s.tertiary && HEX.test(s.tertiary) ? s.tertiary : s.secondary;
    Object.assign(R, s.radius === 'sharp' ? { sm: 6, md: 10, lg: 14 } : s.radius === 'soft' ? { sm: 10, md: 16, lg: 22 } : { sm: 12, md: 20, lg: 28 });
    NAV.social = s.navStyle === 'dock' ? 'dock' : 'pill';
  }
  if (s) applyTokens(s, 'social');
  if (c && [c.primary, c.secondary, c.accent, c.bg, c.surface, c.ink].every(x => HEX.test(x))) {
    Object.assign(CC, { teal: c.primary, tealSoft: soften(c.primary), aqua: c.secondary, aquaSoft: soften(c.secondary), sun: c.accent, sunSoft: soften(c.accent, 0.82), bg: c.bg, surface: c.surface, ink: c.ink, night: c.ink, me: c.ink, line: mix(c.ink, 0.86), inkSoft: mix(c.ink, 0.30) });   // EM-24-024: 0.38 gave 4.4:1 (below WCAG AA); 0.30 gives 5.8:1 on the Hush background
    (AQUA as any)[0] = c.primary; (AQUA as any)[1] = c.secondary; BUBBLE_THEMES.aqua = [c.primary, c.secondary];
    NAV.chat = c.navStyle === 'pill' ? 'pill' : 'dock';
  }
  if (c) applyTokens(c, 'chat');
  if (isEleven(design())) { (PRISM as any).fill(C.violet); (VIVID as any).fill(C.violet); (AQUA as any).fill(CC.teal); BUBBLE_THEMES.aqua = [CC.teal, CC.teal]; }   // the eleven use one flat main colour, not a blend
  const dn = design(), font = isEleven(dn) ? ELEVEN[dn].font?.[Platform.OS === 'ios' ? 'ios' : Platform.OS === 'android' ? 'android' : 'web'] : undefined;
  if (font) for (const k of ['h1', 'h2', 'h3'] as const) (T[k] as any).fontFamily = font;   // headings only: reading text keeps the phone's own font (every Indian script is in it)
}
const num = (v: any, lo: number, hi: number) => (typeof v === 'number' && v >= lo && v <= hi ? v : undefined);
function applyTokens(t: Tokens, mod: 'social' | 'chat') {
  TOKENS[mod] = t;
  const P: any = mod === 'social' ? C : CC;
  if (HEX.test(t.border ?? '')) P.line = t.border;
  if (HEX.test(t.card ?? '')) P.surface = t.card;
  if (mod === 'social' && HEX.test(t.button ?? '')) { C.violet = t.button!; (PRISM as any)[0] = t.button; }
  if (mod === 'chat' && HEX.test(t.button ?? '')) CC.teal = t.button!;
  if (Array.isArray(t.gradient) && t.gradient.length >= 2 && t.gradient.every(x => HEX.test(x))) { const G: any = mod === 'social' ? PRISM : AQUA; t.gradient.forEach((x, i) => { G[i] = x; }); }
  if (mod === 'social') {
    const sc = num(t.type?.scale, 0.85, 1.3); if (sc && sc !== 1) for (const k of Object.keys(T) as (keyof typeof T)[]) (T[k] as any).fontSize = Math.round((T[k] as any).fontSize * sc);
    const bs = num(t.type?.bodySize, 12, 20); if (bs) (T.body as any).fontSize = bs;
    const hw = num(t.type?.headingWeight, 500, 900); if (hw) for (const k of ['h1', 'h2', 'h3'] as const) (T[k] as any).fontWeight = String(hw);
    const bw = num(t.type?.bodyWeight, 300, 600); if (bw) (T.body as any).fontWeight = String(bw);
    const cr = num(t.sizes?.cardRadius, 0, 32); if (cr != null) Object.assign(R, { md: cr, lg: Math.min(32, cr + 6) });
    const br = num(t.sizes?.buttonRadius, 0, 32); if (br != null) R.sm = br;
    const ic = num(t.sizes?.icon, 16, 32); if (ic) ICON.size = Math.round(ic);
    const sp = num(t.sizes?.spacing, 2, 16); if (sp) { const k = sp / 8; for (const key of Object.keys(S) as (keyof typeof S)[]) S[key] = Math.round(({ xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 } as const)[key] * k); }
    const pad = num(t.sizes?.screenPadding, 8, 32); if (pad) S.lg = Math.max(4, Math.round(pad) - 4);  // Screen pads S.lg + 4, so the edge gap equals the token
  }
  // variants.tab: dock | pill | underline (underline renders as the flat dock style until an underline bar ships)
  const tab = t.variants?.tab; if (tab === 'dock' || tab === 'underline') NAV[mod] = 'dock'; else if (tab === 'pill') NAV[mod] = 'pill';
}

export async function loadAppliedTheme(): Promise<Theme | null> {
  try { const raw = await AsyncStorage.getItem(KEY); return raw ? JSON.parse(raw) : null; } catch { return null; }
}
let reloading = false;
/** Called when a new /app-config arrives. Returns true if the app is reloading to apply a new theme. */
export async function syncTheme(t: Theme | undefined, skyline = false) {
  if (!t?.hash || reloading) return false;
  const cur = await loadAppliedTheme();
  if (cur?.hash === t.hash) return false;
  await AsyncStorage.setItem(KEY, JSON.stringify(t));
  // first run: the screens' styles already exist; put dark mode back on top, or a dark phone gets light pages with dark cards
  // APK 215 faults 4 and 5: with Skyline on, Boot has already dressed the tokens in Skyline (index.ts). The server's older colours
  // (grey page, pink and teal) must not be laid on top of it for the first session; they are only saved for a Skyline-off start.
  if (!cur) { if (!skyline) { applyTheme(dressed(t)); require('./appearance').applyAppearance(); } return false; }
  if (!(await require('./reloadGuard').mayReload())) return false;      // saved above: it shows at the next start
  reloading = true;
  if (Platform.OS === 'web') { (globalThis as any).location?.reload(); return true; }
  try { await require('../lib/resumeScreen').keepForLookChange(); } catch {} try { const U = require('expo-updates'); await U.reloadAsync(); } catch { try { DevSettings.reload(); } catch { reloading = false; } }
  return true;
}

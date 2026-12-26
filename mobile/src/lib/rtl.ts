// Right-to-left layout for Urdu (and Kashmiri / Sindhi), opt-in: features.rtlLayout (off by default) until every screen
// has been checked mirrored. React Native applies RTL at start-up, so a change reloads the app once (like Appearance).
import { useSyncExternalStore } from 'react';
import { Dimensions, I18nManager, Platform, DevSettings } from 'react-native';
import { fromStart, startSide, toStart, turnIn } from './rtlRules';

export const RTL_LANGS = new Set(['ur', 'ks', 'sd']);
let reloading = false;
/** Web: a text's own direction (English in a mirrored page) sent it to the left while its row began at the right. On a phone such a text starts where the page starts, and 'left' and
 *  'right' change places; the web app does the same now. The two class names are react-native-web's own for textAlign left and right. */
const WEB_CSS = `html[dir="rtl"]{--lv-side:right}:where(html[dir="rtl"]) :where(input,textarea){text-align:right}
html[dir="rtl"] :is([style*="text-align: left"],[class*="fdjqy7"]){text-align:right!important}html[dir="rtl"] :is([style*="text-align: right"],[class*="1ff274t"]){text-align:left!important}`;
/** The one rule all texts share says "start": let it ask the page. The style of a text itself still wins. */
function textsFollow(d: any) {
  for (const sheet of Array.from(d.styleSheets ?? []) as any[]) try { for (const r of Array.from(sheet.cssRules ?? []) as any[])
    if (/^\.css-/.test(r.selectorText ?? '') && r.style?.textAlign === 'start') r.style.textAlign = 'var(--lv-side, start)'; } catch { /* a sheet of another site can't be read */ }
}
const told = new Set<() => void>();
/** Web: the page's direction, at once. Called before the screens hear of new settings (lib/config.ts), so nothing is drawn the wrong way round first. */
export function webDir(lang: string, flagOn: boolean) {
  const d = Platform.OS === 'web' ? (globalThis as any).document : null; if (!d?.documentElement) return;
  const dir = flagOn && RTL_LANGS.has(lang) ? 'rtl' : 'ltr'; if (d.documentElement.dir === dir) return;
  if (dir === 'rtl' && d.head && !d.getElementById('lv-rtl')) { const el = d.createElement('style'); el.id = 'lv-rtl'; el.textContent = WEB_CSS; d.head.appendChild(el); textsFollow(d); }
  d.documentElement.dir = dir; told.forEach(f => f());
}
const hear = (f: () => void) => { told.add(f); return () => { told.delete(f); }; };

/** Call after /app-config loads. Reloads only when the wanted direction differs from the current one (no loops). */
export async function syncRtl(lang: string, flagOn: boolean) {
  const want = flagOn && RTL_LANGS.has(lang);
  if (Platform.OS === 'web') return webDir(lang, flagOn);   // web: the document's direction, no reload needed
  if (I18nManager.isRTL === want || reloading) return;
  if (!(await require('../theme/reloadGuard').mayReload())) return;      // asked again at the next settings load
  I18nManager.allowRTL(want); I18nManager.forceRTL(want); reloading = true;
  try { const U = require('expo-updates'); await U.reloadAsync(); } catch { try { DevSettings.reload(); } catch {} }
}

/** True when the layout is mirrored (native RTL, or web document dir="rtl"). */
export const isRtl = () => I18nManager.isRTL || (Platform.OS === 'web' && (globalThis as any).document?.documentElement?.dir === 'rtl');
/** The same for something already on the screen: a back arrow drawn before the language was known turns round with the page. */
export const useRtl = () => useSyncExternalStore(hear, isRtl, isRtl);
/** Icons that point somewhere and must flip in RTL. */
export const DIRECTIONAL = new Set(['back', 'chevron', 'send', 'reply', 'forward', 'next']);
/** For an icon that lib/rtl flips and the screen then turns up or down. */
export const turn = (deg: string) => turnIn(deg, isRtl());
/** Did this tap (nativeEvent.locationX on a full-width picture) ask for the one before? */
export const tapBack = (x?: number) => startSide(x, Dimensions.get('window').width, isRtl());
/** A swipe as if the screen read from left to right: dx > 0 is towards the end of the line there. */
export const along = (dx: number) => (isRtl() ? -dx : dx);
/** For onScroll of a sideways row: how far it is from its first item, in either direction. */
export const rowAt = (n: { contentOffset: { x: number }; contentSize: { width: number }; layoutMeasurement: { width: number } }) => fromStart(n.contentOffset.x, n.layoutMeasurement.width, n.contentSize.width, isRtl(), Platform.OS === 'web');
/** For scrollTo({ x }) of a row of `pages` pages, each as wide as the row. */
export const pageX = (page: number, w: number, pages: number) => toStart(page * w, w, pages * w, isRtl(), Platform.OS === 'web');
/** A thing laid over a page near the end of the line. A phone swaps right and left by itself; the browser does not. */
export const nearEnd = (n: number): { left?: number; right?: number } => (Platform.OS === 'web' && isRtl() ? { left: n } : { right: n });

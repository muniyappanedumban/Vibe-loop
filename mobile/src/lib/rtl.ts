// Right-to-left layout for Urdu (and Kashmiri / Sindhi), opt-in: features.rtlLayout (off by default) until every screen
// has been checked mirrored. React Native applies RTL at start-up, so a change reloads the app once (like Appearance).
import { I18nManager, Platform, DevSettings } from 'react-native';

export const RTL_LANGS = new Set(['ur', 'ks', 'sd']);
let reloading = false;

/** Call after /app-config loads. Reloads only when the wanted direction differs from the current one (no loops). */
export async function syncRtl(lang: string, flagOn: boolean) {
  const want = flagOn && RTL_LANGS.has(lang);
  if (Platform.OS === 'web') {  // web: set the document direction, no reload needed
    const d = (globalThis as any).document; if (d?.documentElement) d.documentElement.dir = want ? 'rtl' : 'ltr'; return;
  }
  if (I18nManager.isRTL === want || reloading) return;
  if (!(await require('../theme/reloadGuard').mayReload())) return;      // asked again at the next settings load
  I18nManager.allowRTL(want); I18nManager.forceRTL(want); reloading = true;
  try { const U = require('expo-updates'); await U.reloadAsync(); } catch { try { DevSettings.reload(); } catch {} }
}

/** True when the layout is mirrored (native RTL, or web document dir="rtl"). */
export const isRtl = () => I18nManager.isRTL || (Platform.OS === 'web' && (globalThis as any).document?.documentElement?.dir === 'rtl');
/** Icons that point somewhere and must flip in RTL. */
export const DIRECTIONAL = new Set(['back', 'chevron']);

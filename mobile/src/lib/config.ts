import { arrows } from './rtlRules';
import { rememberWords } from './buttons';
import { lensWith } from './recipe';
// Server-driven app config: nav bars, modules, screens, features, limits and UI language come from GET /app-config.
// The last good config is cached so the app still renders offline; built-in defaults apply before first fetch.
import React from 'react';
import { create } from 'zustand';
import { ON_AS_SHIPPED } from './defaultFeatures';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, useSession, onForgetAccount } from './api';
import { syncTheme } from '../theme/applyTheme';
import { navShown } from './sectionSwitches';
import { skyCopy, skyPacked } from './skyCopy';
import { setSides } from './sides';
import { setPayShown } from './payKinds';

export type NavItem = { key: string; label: string; icon: string; enabled: boolean; order: number };
export type AppConfig = {
  version: number; resolvedFor: { country: string; zone: string; slab: string; lang: string };
  modules: { social: boolean; chat: boolean }; nav: { social: NavItem[]; chat: NavItem[] };
  screens: Record<string, boolean>; features: Record<string, boolean>; limits: Record<string, number>; fees: { platformFee: number };
  /** User App Settings (admin → User App Settings). Optional so older cached configs still type-check. */
  /** Single buttons the admin switched off (lib/buttons.ts). */ buttons?: import('./buttons').ButtonCfg;
  defaults?: UserAppDefaults; access?: UserAppAccess;
  /** APPEAR-2: admin-controlled light/dark/system per module, chat wallpapers, keyboard look. */
  appearance?: AppearanceCfg;
  /** Kinds of payment open for this person (lib/payKinds.ts). Missing = none. */ pay?: { shown: string[]; minutes?: Record<string, number>; see?: string[] };
  /** Care texts a named native reader said yes to: 'hi|care' -> the mark of exactly those words (lib/rajiCare). */ careRead?: Record<string, string>;
  languages: { default: string; available: string[]; strings: Record<string, string> }; theme?: import('../theme/applyTheme').Theme; /** Today's festival and tomorrow's (festivalLooks, OFF; theme/festivalLook.ts). */ festival?: import('../theme/festivalLook').Festivals; banner: { id: string; text: string; tone?: string; suggestLang?: string } | string | null;
};
export type Wallpaper = { id: string; name: string; kind: 'plain' | 'color' | 'gradient' | 'photo' | 'dark' | 'filter'; color?: string; colors?: string[]; image?: string; tint?: string; tintOpacity?: number };
export type AppearanceCfg = { modes: Record<'social' | 'chat', ('light' | 'dark' | 'system' | 'schedule')[]>; split: boolean; defaults: Record<'social' | 'chat', 'light' | 'dark' | 'system' | 'schedule'>;
  amoled?: { enabled: boolean }; schedule?: { from: string; to: string };
  colorStudio?: { enabled: boolean }; sharedThemes?: { enabled: boolean; maxPublished: number };
  wallpapers: { enabled: boolean; home?: boolean; kinds: Record<string, boolean>; presets: Wallpaper[] }; keyboard: { enabled: boolean } };
export type Aud3 = 'everyone' | 'friends' | 'nobody';
export type UserAppDefaults = {
  glow: { privateProfile: boolean; whoCanComment: 'everyone' | 'followers' | 'nobody'; lenses: string[]; feedTabs: string[]; reactions: string[]; hashtags: boolean; mentions: boolean; schedulePosts?: boolean; videoTypes?: string[] };
  hush: { whoCanMessage: Aud3; readReceipts: boolean; lastSeen: Aud3; typing: boolean; fadeTimer: 'off' | '1h' | '24h' | '7d'; callTypes: ('audio' | 'video')[] };
};
export type UserAppAccess = { signupOpen: boolean; maintenance: boolean; maintenanceMessage: string; minAppVersion: string; forceUpdate: boolean; latestAppVersion?: string; updateMessage?: string };
/** Numeric keys in cfg.limits (all optional on the client; server defaults in backend/app/user_app.py). */
export type LimitKey = 'profileLinks' | 'configRefreshMin' | 'shortVideoMaxSec' | 'videoMinSec' | 'postExpiryMinMin' | 'postExpiryMaxDays' | 'maxAccounts' | 'maxGroupSize' | 'statusHours' | 'editWindowMin' | 'undoWindowMin' | 'blinkHours' | 'postVideoMaxSec' | 'blinkVideoMaxSec'
  | 'maxPhotosPerPost' | 'uploadMaxMB' | 'uploadMaxBytes' | 'photoUploadMaxMB' | 'videoUploadMaxMB' | 'fileMaxMB' | 'voiceNoteMaxSec' | 'chatVideoMaxSec' | 'otpResendSec' | 'autoHideReports' | 'scheduleMaxDays' | 'chatMultiSendMax' | 'creatorLinksMax' | 'townBoardPosts' | 'townFileMaxMb' | 'nammaVoiceMaxSec' | 'contactNumbersLook' | 'contactLooksDay' | 'lowBatteryPct' | 'roundVideoMaxSec' | 'paperScanPages' | 'movingPhotoSec';
const nav = (keys: [string, string, string][]) => keys.map(([key, label, icon], i) => ({ key, label, icon, enabled: true, order: i + 1 }));
export const DEFAULT_CONFIG: AppConfig = {
  version: 0, resolvedFor: { country: 'IN', zone: 'IN', slab: 'starter', lang: 'en' }, modules: { social: true, chat: true },
  nav: { social: nav([['Home', 'Hub', 'home'], ['Explore', 'Drift', 'compass'], ['Create', 'Make', 'plus'], ['Motion', 'Flicks', 'motion'], ['Profile', 'Me', 'user']]),
         chat: nav([['Chats', 'Hush', 'chats'], ['Friends', 'Squad', 'friends'], ['Vibes', 'Moods', 'vibes'], ['Towns', 'Hoods', 'towns'], ['ChatMe', 'Me', 'me']]) },
  screens: {}, features: Object.fromEntries(ON_AS_SHIPPED.map(k => [k, true])), limits: { maxAccounts: 5, statusHours: 24, editWindowMin: 15, undoWindowMin: 60 }, fees: { platformFee: 0 },   // no fee until the server says there is one (it is 0 until the owner approves one)
  languages: { default: 'en', available: ['en'], strings: {} }, banner: null,
};
export const LANG_NAMES: Record<string, string> = { en: 'English', hi: 'हिन्दी', ta: 'தமிழ்', te: 'తెలుగు', kn: 'ಕನ್ನಡ', ml: 'മലയാളം', mr: 'मराठी', bn: 'বাংলা',
  as: 'অসমীয়া', brx: 'बड़ो', doi: 'डोगरी', gu: 'ગુજરાતી', ks: 'کٲشُر', kok: 'कोंकणी', mai: 'मैथिली', mni: 'ꯃꯤꯇꯩꯂꯣꯟ', ne: 'नेपाली', or: 'ଓଡ଼ିଆ', pa: 'ਪੰਜਾਬੀ',
  sa: 'संस्कृतम्', sat: 'ᱥᱟᱱᱛᱟᱲᱤ', sd: 'سنڌي', ur: 'اردو' };
/** How much of the app is translated. Honest labels for the picker: only Hindi, Tamil and Telugu have a (partial) string
 *  pack today (backend config_seed lang:hi/ta/te); every other language shows English text for now. Update when a pack ships. */
export const LANG_COVERAGE: Record<string, 'full' | 'partial' | 'english'> = { en: 'full', hi: 'partial', ta: 'partial', te: 'partial' };
/** Coverage label for the picker. Prefers the server's real numbers (/app-config languages.meta, vibeloop3 ADMIN-1);
 *  falls back to the static table when the server doesn't send meta yet. */
export const langCoverage = (l: string): 'full' | 'partial' | 'english' => {
  const m = (useConfig.getState().cfg.languages as any).meta?.[l];
  if (m && typeof m.coverage === 'number') return l === 'en' || m.coverage >= 0.98 ? 'full' : m.coverage > 0 ? 'partial' : 'english';
  return LANG_COVERAGE[l] ?? 'english';
};
/** True when the pack is machine-drafted or not yet reviewed by a native speaker (shown honestly in the picker). */
export const langNeedsReview = (l: string) => { const m = (useConfig.getState().cfg.languages as any).meta?.[l]; return !!m && l !== 'en' && (m.source === 'machine' || m.reviewed === false); };

type S = { cfg: AppConfig; loadedAt: number | null; error: string | null };
export const useConfig = create<S>()(persist((): S => ({ cfg: DEFAULT_CONFIG, loadedAt: null, error: null }), { name: 'vibeloop-config', storage: createJSONStorage(() => AsyncStorage) }));
useConfig.subscribe(s => { require('./rtl').webDir(shownLang(s.cfg), (s.cfg.features as any)?.rtlLayout === true); setSides(s.cfg.modules); setPayShown(s.cfg); });   // Glow or Hush switched off by the admin: rows and tiles of that side go too
export function loadConfig(): Promise<void> { return require('./sharedGet').sharedGet('app-config', loadConfigNow, 0); }   // 0: share only while in flight, so a foreground or admin-change reload always fetches   // launch + sign-in hydration asked twice at once: one fetch
async function loadConfigNow() {
  try { const lang = useConfig.getState().cfg.resolvedFor.lang;
    // Signed in: the profile's language is the source of truth (Region & Lingo PATCHes it), so don't send the cached
    // one — a ?lang= query overrides the profile on the server, which kept a newly picked language from ever applying.
    const signedIn = (() => { try { return require('./api').online(); } catch { return false; } })();
    // An ended token gets the signed-out settings with no error (this address answers everyone): renew first; if that can't be done now, keep what we have.
    if (signedIn) { const A = require('./api'), { tokenOver } = require('./tokenAge'); const tk = () => A.useSession.getState().token;
      if (tokenOver(tk(), Date.now()) && !(await A.refreshAccess().catch(() => null)) && tk()) return; }      // a new token was given: go on, even if this phone's clock says it is over too
    const cfg = await call<AppConfig>('GET', signedIn ? '/app-config' : `/app-config?lang=${lang}`); useConfig.setState({ cfg: { ...DEFAULT_CONFIG, ...cfg }, loadedAt: Date.now(), error: null }); { const set = require('./showUrl').setMediaCdn; if (signedIn && (cfg.features as any)?.mediaCdn) call<{ base?: string }>('GET', '/media-cdn').then(x => set(x.base)).catch(() => set('')); else set(''); } /* 20 Dec CDN (OFF) */ require('./rtl').syncRtl(shownLang({ ...DEFAULT_CONFIG, ...cfg }), (cfg.features as any)?.rtlLayout === true).catch(() => {}); require('../theme/appearance').syncAppearanceDefaults(cfg.appearance, (cfg.features as any)?.amoledTheme === true).catch(() => {}); require('../theme/appearance').syncMyColors(cfg.appearance?.colorStudio?.enabled === true || (cfg.features as any)?.photoColours === true).catch(() => {}); require('../theme/festivalWear').syncFestival((cfg.features as any)?.festivalLooks === true, cfg.festival).catch(() => {}); await syncTheme(cfg.theme, (cfg.features as any)?.skyline === true); /* R190: a changed Skyline switch reloads once */ require('../theme/skylineTheme').syncSkyline((cfg.features as any)?.skyline === true).catch(() => {}).then(() => require('../theme/skylineTheme').syncLook(cfg.features, shownLang({ ...DEFAULT_CONFIG, ...cfg }), require('./api').useSession.getState().apiUrl)).catch(() => {}); /* the LoopVib look and letters (OFF) */ }
  catch (e: any) { useConfig.setState({ error: e.message }); }
}
/** R100 (owner, 2 Dec): English only until a native reviewer signs off each language. Packs apply only with features.languagePacks === true
 *  (OFF by default); until then the picker offers English alone and no pack text is shown, even to someone whose profile says another language. */
export const langPacksOn = (features: Record<string, unknown> | undefined | null) => features?.languagePacks === true;
export const offeredLangs = (cfg: Pick<AppConfig, 'features' | 'languages'>): string[] => (langPacksOn(cfg.features as any) ? cfg.languages.available : ['en']);
export { langsFirst } from './langsFirst';
export const shownLang = (cfg: Pick<AppConfig, 'features' | 'resolvedFor'>): string => (langPacksOn(cfg.features as any) ? cfg.resolvedFor?.lang ?? 'en' : 'en');
const packText = (cfg: AppConfig, key: string, en?: string): string | undefined => { const v = fromPack(cfg, key); if (en && v !== undefined && cfg.buttons) rememberWords(v, en); return v; };
const fromPack = (cfg: AppConfig, key: string): string | undefined => (langPacksOn(cfg.features as any) ? cfg.languages.strings[key] : undefined);
const NO_STRINGS: Record<string, string> = {};
/** The pack strings to use (empty while R100 English-only is on). The ONLY way screens may read pack text (test/r100EnglishOnly). */
export const useStrings = (): Record<string, string> => useConfig(s => (langPacksOn(s.cfg.features as any) ? s.cfg.languages?.strings ?? NO_STRINGS : NO_STRINGS));
export const useShownLang = (): string => useConfig(s => shownLang(s.cfg));
/** Translate a UI string from the server-provided language pack, falling back to the English text. */
/** One text as shown. While Skyline is ON the coined words in it become the plain names (lib/skyCopy.ts), here, so every screen says the same. */
const said = (cfg: AppConfig, key: string, fallback: string): string => { const p = packText(cfg, key, fallback);
  if (cfg.features?.skyline !== true) return p ?? fallback;
  const id = p === undefined || shownLang(cfg) === 'en' ? p ?? fallback : null; if (id === null) { const q = skyPacked(p!, cfg.languages.strings); if (cfg.buttons) rememberWords(q, fallback); return q; }
  let v = plainSaid.get(id); if (v === undefined) { v = skyCopy(id); if (plainSaid.size < 8000) plainSaid.set(id, v); } if (cfg.buttons) rememberWords(v, fallback); return v; };   // buttons on/off go by the English words
const plainSaid = new Map<string, string>();      // the texts of the app are fixed, so each is worked out once
export const t = (key: string, fallback: string) => arrows(said(useConfig.getState().cfg, key, fallback));
export const useT = () => { const cfg = useConfig(s => s.cfg); return (key: string, fallback: string) => arrows(said(cfg, key, fallback)); };
/** A text that came from the server (an error, a help article): the same plain names as the app's own texts. */
export const plain = (s: string): string => (useConfig.getState().cfg.features?.skyline === true ? skyCopy(s) : s);
/** Feature flag: ON only when the config says exactly true; a key it doesn't send reads OFF (admin audit, 5 Dec). Before the first
 *  /app-config the built-in config carries every switch the server ships ON (defaultFeatures.ts, kept equal to the server by
 *  backend/tests/test_app_feature_keys.py, which also proves every key read here by name is sent). */
const flagOn = (s: Pick<S, 'cfg'>, key: string) => s.cfg.features[key] === true;
export const useFeature = (key: string) => useConfig(s => flagOn(s, key));
/** 'a|b': on when any of them is. */
export const useAnyFeature = (keys: string) => useConfig(s => keys.split('|').some(k => flagOn(s, k)));
export const feature = (key: string) => flagOn(useConfig.getState(), key);
export const useScreenOn = (key: string) => useConfig(s => s.cfg.screens[key] !== false);
// Explore (Drift) is the discover section: its admin switch hides the tab (sectionSwitches covers stack routes).
export const navItems = (cfg: AppConfig, m: 'social' | 'chat') => [...cfg.nav[m]].filter(n => navShown(n, cfg.features)).sort((a, b) => a.order - b.order);
export const _session = useSession; // keep import used (config refetch happens after sign-in)
/** Numeric limit from /app-config with a local fallback (missing / non-numeric → fallback). */
export const limit = (key: LimitKey, fallback: number) => { const v = useConfig.getState().cfg.limits?.[key]; return typeof v === 'number' && isFinite(v) ? v : fallback; };
export const useLimit = (key: LimitKey, fallback: number) => useConfig(s => { const v = s.cfg.limits?.[key]; return typeof v === 'number' && isFinite(v) ? v : fallback; });
export const useAccess = () => useConfig(s => s.cfg.access);
export const useDefaults = () => useConfig(s => s.cfg.defaults);
/** Semver-ish compare: true when a < b. */
export const versionLt = (a: string, b: string) => { const p = (v: string) => String(v).split('.').map(n => parseInt(n, 10) || 0); const x = p(a), y = p(b); for (let i = 0; i < Math.max(x.length, y.length); i++) { if ((x[i] ?? 0) !== (y[i] ?? 0)) return (x[i] ?? 0) < (y[i] ?? 0); } return false; };

/** Draws a Drop's or Blink's lens at the strength its author chose. Exactly true is needed: off or missing = as before. */
export const looksOn = () => (useConfig.getState().cfg.features as any).lookRecipes === true;
export const useLooksOn = () => useConfig(s => (s.cfg.features as any).lookRecipes === true);
/** p: a Drop (recipe inside edit) or a Blink (recipe on it). */
export const lensOf = (p: any): string | null => lensWith(p?.lens, p?.edit?.recipe ?? p?.recipe, looksOn());
/** A switch that must be exactly true (missing or anything else = off). R72 slice 3 screen parts use it: off = the screen as before. */
export const useSwitch = (key: string) => useConfig(s => (s.cfg.features as any)?.[key] === true);

// Signing out (or any way out of an account) loads the config again, so what only staff are given (showNotReady, demoMode) doesn't stay
// on this phone for whoever uses it next (bg vibeloop4's read of vl2-safetymeta). Switching accounts already reloads it (Me.tsx).
onForgetAccount(() => { loadConfig().catch(() => {}); });

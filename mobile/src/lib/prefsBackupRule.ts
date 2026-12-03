/** Curated 020: what a settings backup may hold. Pure (test/prefsBackup.test.ts). A list of what goes IN, so nothing else can slip in:
 *  no chats, contacts, names of accounts, sign-in tokens, keys, vault, PIN, drafts or personal photos. */
import { cleanChoices, type Choices } from './comfortSyncRule';
import { cleanFavs as cleanThemes, type ThemeFav } from './themeFavRules';
import { cleanFavs as cleanMojis } from './mojiFavRules';
import { isMode, type Mod, type Mode } from '../theme/appearanceRules';

export const FORMAT = 'vibeloop-settings-backup';
export const APP = 'vibeloop-settings';   // inside the locked part: another kind of file with its label changed is refused
export const MAX_FILE = 100_000;   // characters; a real file is a few thousand
export type Prefs = {
  app: typeof APP; madeAt: number; comfort: Choices | null; modes: Record<Mod, Mode> | null; keyboard: 'auto' | 'light' | 'dark'; design: string | null;
  tabs: { order: string[]; hidden: string[] }; upload: '720p' | '1080p' | 'original' | null; wallpaper: string | null; themes: ThemeFav[]; mojis: number[];
};
const names = (v: unknown): string[] => [...new Set(Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string' && /^[A-Za-z0-9]{1,30}$/.test(x)) : [])].slice(0, 20);
/** null: not a settings backup. Anything unknown or damaged inside is left out or becomes the normal value. */
export function cleanPrefs(v: any): Prefs | null {
  if (!v || typeof v !== 'object' || v.app !== APP || !Number.isFinite(v.madeAt)) return null;
  return {
    app: APP, madeAt: v.madeAt, comfort: cleanChoices(v.comfort),
    modes: isMode(v.modes?.social) && isMode(v.modes?.chat) ? { social: v.modes.social, chat: v.modes.chat } : null,
    keyboard: ['light', 'dark'].includes(v.keyboard) ? v.keyboard : 'auto',
    design: typeof v.design === 'string' && /^[a-z]{1,20}$/.test(v.design) ? v.design : null,
    tabs: { order: names(v.tabs?.order), hidden: names(v.tabs?.hidden) },
    upload: ['720p', '1080p', 'original'].includes(v.upload) ? v.upload : null,
    wallpaper: typeof v.wallpaper === 'string' && /^(none|preset:[\w-]{1,40}|color:#[0-9a-fA-F]{6})$/.test(v.wallpaper) ? v.wallpaper : null,   // never personal:<photo>
    themes: cleanThemes(v.themes), mojis: cleanMojis(v.mojis),
  };
}
/** Favourites are added to the ones already here; nothing the person has now is lost. */
export const joinThemes = (now: ThemeFav[], saved: ThemeFav[]): ThemeFav[] => cleanThemes([...now, ...saved.filter(s => !now.some(n => n.code === s.code))]);
export const joinMojis = (now: number[], saved: number[]): number[] => cleanMojis([...now, ...saved]);

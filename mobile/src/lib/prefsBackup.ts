// Curated 020: the person's app settings as one passphrase-locked file they keep. VibeLoop never gets the file or the passphrase.
// Admin switch features.prefsBackup (OFF by default). What may be in it: prefsBackupRule.ts. The lock is the chat backup's (chat/backup.ts).
import { lockFile, unlockFile } from '../chat/backup';
import { useSession } from './api';
import { same, Scope } from './accountScope';
import { useConfig } from './config';
import { useComfort } from './comfort';
import { comfortChanged } from './comfortSync';
import { inCall } from './guard';
import { myPicks, useMotionPick } from './motionPick';
import { useMojiFavs } from './mojiFavs';
import { useTabPrefs } from './tabPrefs';
import { useThemeFavs } from './themeFavs';
import { useUploadQuality } from './uploadQuality';
import { useVibeLite } from './vibeLite';
import { a11yPrefs, appearanceChosen, keyboardChoice, restartToApply, setA11y, setAppearance, setKeyboardLook } from '../theme/appearance';
import { loadDesign, setDesign } from '../theme/designs';
import { useHomeWallpaper } from '../theme/homeWallpaper';
import { APP, cleanPrefs, FORMAT, joinMojis, joinThemes, MAX_FILE, Prefs } from './prefsBackupRule';

export const prefsBackupOn = () => (useConfig.getState().cfg.features as any)?.prefsBackup === true;
const NOT_THIS = 'This is not a VibeLoop settings backup';
/** The looks, which are applied when the app starts. Replaced in tests. */
export const looks = {
  get: async () => ({ ...a11yPrefs(), modes: appearanceChosen(), keyboard: keyboardChoice(), design: await loadDesign(), wallpaper: useHomeWallpaper.getState().value }),
  set: async (p: Prefs) => {   // none of these restarts the app by itself: one restart at the end
    if (p.wallpaper) useHomeWallpaper.getState().set(p.wallpaper);
    await setKeyboardLook(p.keyboard); if (p.design) await setDesign(p.design as any, false); if (p.modes) await setAppearance(p.modes, false);
    if (p.comfort) await setA11y({ text: p.comfort.text, contrast: p.comfort.contrast }, false);
  },
  restart: restartToApply as () => void,
};

export async function gatherPrefs(): Promise<Prefs> {
  const id = useSession.getState().activeId ?? ''; const l = await looks.get(); const c = useComfort.getState(), t = useTabPrefs.getState();
  return cleanPrefs({
    app: APP, madeAt: Date.now(), comfort: { text: l.text, contrast: l.contrast, plain: c.plain, buzz: c.buzz, motion: myPicks() }, modes: l.modes, keyboard: l.keyboard, design: l.design, wallpaper: l.wallpaper,
    tabs: { order: t.order, hidden: t.hidden }, upload: useVibeLite.getState().on ? null : useUploadQuality.getState().q, themes: useThemeFavs.getState().by[id], mojis: useMojiFavs.getState().by[id],
  })!;
}
export const makePrefsFile = async (pass: string): Promise<string> => lockFile(FORMAT, await gatherPrefs(), pass);
export async function openPrefsFile(file: string, pass: string): Promise<Prefs> {
  if (file.length > MAX_FILE) throw new Error(NOT_THIS);
  const p = cleanPrefs(await unlockFile(FORMAT, NOT_THIS, file, pass)); if (!p) throw new Error(NOT_THIS); return p;
}
/** `mine`: the account that opened the file. Restarts the app once at the end, so never during a call. */
export async function applyPrefs(p: Prefs, mine: Scope): Promise<void> {
  const id = useSession.getState().activeId;
  if (!prefsBackupOn()) throw new Error('VibeLoop has switched this off');
  if (!id || !same(mine)) throw new Error('You changed account. Open the file again.');
  if (inCall()) throw new Error('Finish your call first: the app restarts to apply the settings.');
  useTabPrefs.getState().set(p.tabs); if (p.upload && !useVibeLite.getState().on) useUploadQuality.getState().set(p.upload);   // Vibe Lite lowers it for a while and puts the person's own back
  useThemeFavs.setState(s => ({ by: { ...s.by, [id]: joinThemes(s.by[id] ?? [], p.themes) } }));
  useMojiFavs.setState(s => ({ by: { ...s.by, [id]: joinMojis(s.by[id] ?? [], p.mojis) } }));
  if (p.comfort) {
    useComfort.getState().set({ plain: p.comfort.plain, buzz: p.comfort.buzz });
    useMotionPick.getState().set('social', p.comfort.motion.social); useMotionPick.getState().set('chat', p.comfort.motion.chat);
    await comfortChanged({ text: p.comfort.text, contrast: p.comfort.contrast });   // the copy on the account, if the person keeps one
  }
  await looks.set(p); looks.restart();
}

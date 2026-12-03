// Curated P19: the accessibility choices of this phone, kept on the account when the person turns it on, and offered once on a new phone.
// Admin switch features.comfortSync (OFF by default). Phones that are already set up keep their own choices. Rules: comfortSyncRule.ts.
import { Alert, Platform } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { call, onForgetAccount, useSession } from './api';
import { same, scope } from './accountScope';
import { t as $t, useConfig } from './config';
import { useComfort } from './comfort';
import { myPicks, useMotionPick } from './motionPick';
import { a11yPrefs, setA11y } from '../theme/appearance';
import { quiet } from './guard';
import { Choices, cleanChoices, Note, pack, syncOn, toSave } from './comfortSyncRule';

const KEY = (id: string) => `vl.comfortSync.${id}`; const CHANGED = (id: string) => `vl.comfortSync.changed.${id}`;
/** Whose note it is, and whether it is on: for the settings row. */
export const useComfortSync = create<{ of: string | null; on: boolean }>()(() => ({ of: null, on: false }));
const keep = async (id: string, n: string) => { await AsyncStorage.setItem(KEY(id), n); if (useSession.getState().activeId === id) useComfortSync.setState({ of: id, on: syncOn(n) }); };
export const offered = () => (useConfig.getState().cfg.features as any)?.comfortSync === true;
const now = (): Choices => { const c = useComfort.getState(), a = look.get(); return { text: a.text, contrast: a.contrast, plain: c.plain, buzz: c.buzz, motion: myPicks() }; };
/** Replaced in tests. */
export const look = { get: a11yPrefs, set: setA11y };
/** Replaced in tests. */
export const calm = { no: () => quiet() };
/** Before both were read from the phone their values are only the defaults, and would be saved over the real ones. */
const read = () => useComfort.persist.hasHydrated() && useMotionPick.persist.hasHydrated();
/** Replaced in tests. */
export const asker = { ask: (title: string, words: string): Promise<boolean> => Platform.OS === 'web' ? Promise.resolve(!!(globalThis as any).confirm?.(`${title}\n${words}`))
  : new Promise(r => Alert.alert(title, words, [{ text: $t("app.lib.comfortSync.not_now", "Not now"), style: 'cancel', onPress: () => r(false) }, { text: $t("app.lib.comfortSync.use_them", "Use them"), onPress: () => r(true) }], { cancelable: true, onDismiss: () => r(false) })) };

let using = false;
async function use(c: Choices) {
  using = true; try { useComfort.getState().set({ plain: c.plain, buzz: c.buzz }); useMotionPick.getState().set('social', c.motion.social); useMotionPick.getState().set('chat', c.motion.chat); } finally { using = false; }
  await look.set({ text: c.text, contrast: c.contrast });   // last: it may restart the app
}
let line: Promise<unknown> = Promise.resolve();
const turn = <T>(f: () => Promise<T>): Promise<T> => { const p = line.then(f, f); line = p.catch(() => {}); return p; };
/** The person changed this, as the account that is active now. Written down first: a new text size restarts the app. */
export function comfortChanged(part: Partial<Choices>): Promise<void> {
  const id = useSession.getState().activeId; if (!id || using || !offered()) return Promise.resolve();
  return turn(async () => { if (!syncOn(await AsyncStorage.getItem(KEY(id)))) return; let was = {}; try { was = JSON.parse((await AsyncStorage.getItem(CHANGED(id))) ?? '{}'); } catch {} await AsyncStorage.setItem(CHANGED(id), JSON.stringify({ ...was, ...part })); soon(); }).catch(() => {});
}
let busy = false;
/** At start, after signing in, and when a choice changes. A failure changes nothing and is tried again next time. */
export async function syncComfort(): Promise<void> {
  const id = useSession.getState().activeId; if (!id || busy || !offered() || !read()) return;
  busy = true; const mine = scope();
  try {
    const n: Note = await AsyncStorage.getItem(KEY(id)), changed = await AsyncStorage.getItem(CHANGED(id)); if (!same(mine)) return;
    useComfortSync.setState({ of: id, on: syncOn(n) }); const next = toSave(n, changed);
    if (next) {
      const r = await call<any>('PUT', '/me/comfort', { choices: next }); if (!same(mine)) return;
      await keep(id, r?.saved ? pack(next) : 'no');   // removed from another phone: off here too
      await turn(async () => { if ((await AsyncStorage.getItem(CHANGED(id))) === changed) await AsyncStorage.removeItem(CHANGED(id)); });
    }
    if (n !== null) return; if (calm.no()) return again();
    const c = now(), got = cleanChoices((await call<any>('GET', '/me/comfort'))?.saved); if (!same(mine)) return;
    if (!got) return void (await keep(id, 'none'));
    if (calm.no()) return again();   // a call, a payment…
    const restart = got.text !== c.text || got.contrast !== c.contrast;
    const yes = pack(got) === pack(c) || await asker.ask($t("app.lib.comfortSync.your_accessibility_settings", "Your accessibility settings"), restart ? $t("app.lib.comfortSync.use_saved_here_restart", "Use your saved text size, contrast and motion on this phone? The app restarts to apply them.") : $t("app.lib.comfortSync.use_saved_here", "Use your saved text size, contrast and motion on this phone?"));
    if (!same(mine)) return; if (yes && calm.no()) return again();   // a call began meanwhile: nothing is written
    await keep(id, yes ? pack(got) : 'no'); if (yes && same(mine)) await use(got);
  } catch { /* next time */ } finally { busy = false; if (!same(mine)) soon(); }   // the account that came in meanwhile was turned away
}
/** The row in the accessibility settings. Throws the server's words when it didn't work. */
export async function setComfortSync(on: boolean): Promise<void> {
  const id = useSession.getState().activeId; if (!id) return; const c = now();
  if (on) await call('PUT', '/me/comfort', { choices: c, turnOn: true }); else await call('DELETE', '/me/comfort');
  await turn(() => AsyncStorage.removeItem(CHANGED(id))); await keep(id, on ? pack(c) : 'no');
}
/** Is there a copy on the account? Also asked while the feature is off, but only on a phone that used it. A failure: not known, no. */
export async function copyKept(): Promise<boolean> {
  const id = useSession.getState().activeId; if (!id) return false; const mine = scope();
  try { if (!offered() && !(await AsyncStorage.getItem(KEY(id)))) return false; const r = await call<any>('GET', '/me/comfort'); return same(mine) && !!r?.saved; } catch { return false; }
}
let later: any; function soon() { clearTimeout(later); later = setTimeout(() => { syncComfort(); }, 1500); }
/** Not a good moment to ask: in a minute. */
function again() { clearTimeout(later); later = setTimeout(() => { syncComfort(); }, 60_000); }
/** Called once when the app opens. */
export function startComfortSync(): () => void {
  soon(); const off = [
    useComfort.subscribe((s, o) => { if (!read()) return; const p: Partial<Choices> = {}; if (s.plain !== o.plain) p.plain = s.plain; if (s.buzz !== o.buzz) p.buzz = s.buzz; if (Object.keys(p).length) comfortChanged(p); }),
    useMotionPick.subscribe((s, o) => { const id = useSession.getState().activeId; if (read() && id && s.by[id] && s.by[id] !== o.by[id]) comfortChanged({ motion: s.by[id] }); }),
    useSession.subscribe((s, o) => { if (s.activeId !== o.activeId) { useComfortSync.setState({ of: null, on: false }); soon(); } }),
    useConfig.subscribe((s, o) => { if ((s.cfg.features as any)?.comfortSync !== (o.cfg.features as any)?.comfortSync) soon(); })];
  return () => { clearTimeout(later); off.forEach(f => f()); };
}
onForgetAccount(id => { AsyncStorage.multiRemove([KEY(id), CHANGED(id)]).catch(() => {}); });

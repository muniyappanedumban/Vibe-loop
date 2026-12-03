// Keeps the note of resumeRules.ts on this phone and opens the screen once per start.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { AppState, Platform } from 'react-native';
import { onForgetAccount, useSession } from './api';
import { useConfig } from './config';
import { same, scope } from './accountScope';
import { toKeep, toOpen } from './resumeRules';
const KEY = 'vl.leftAt'; const on = () => (useConfig.getState().cfg.features as any)?.resumeScreen === true && Platform.OS !== 'web';
const who = () => { const s = useSession.getState(); return s.mode === 'online' ? s.activeId ?? null : null; };
let tried = false, reopened: string | null = null, last: string | null = null, work: Promise<unknown> = Promise.resolve();
const write = (v: string | null) => { work = work.then(() => (v ? AsyncStorage.setItem(KEY, v) : AsyncStorage.removeItem(KEY))).catch(() => {}); };
const note = () => { const k = on() ? toKeep(last, who(), reopened, Date.now()) : null; write(k ? JSON.stringify(k) : null); };
export function leftAt(name: string | null) { if (!tried || name === last) return; last = name; if (name !== reopened) reopened = null; note(); }
AppState.addEventListener('change', s => { if (tried && s === 'background') note(); });   // the half hour counts from leaving the app
onForgetAccount(() => write(null));
/** `free` says whether the app still shows its first screen: a link or a notification that opened something goes first. Called at every start, also when nothing may open: the old note goes, and remembering begins. */
export async function reopenLast(free: () => boolean, open: (name: string) => void) {
  if (tried) return; const at = scope();
  try { const raw = await AsyncStorage.getItem(KEY); await AsyncStorage.removeItem(KEY);
    const name = on() ? toOpen(raw, who(), Date.now()) : null;
    if (name && same(at) && free()) { reopened = name; open(name); }
  } catch { /* it starts on the first screen */ } finally { tried = true; }
}

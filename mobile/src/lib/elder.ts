// Elder Mode (switch elderMode, OFF): the person's own choice, kept on the server (/me/elder) and remembered on the phone for a quick start.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { call, online, useSession } from './api';

export type ElderPerson = { id: string; name: string; handle: string; hue: number; label: string; convId: string };
export type Elder = { on: boolean; big: boolean; aloud: boolean; people: ElderPerson[]; emergency: string; offer: boolean };
const key = () => `vl.elder.${useSession.getState().activeId ?? ''}`;
/** `full`: the whole app was opened from the big buttons; only until the app starts again. */
export const useElder = create<{ who: string | null; d: Elder | null; full: boolean }>(() => ({ who: null, d: null, full: false }));
const put = (d: Elder) => { const who = useSession.getState().activeId ?? ''; useElder.setState({ who, d }); AsyncStorage.setItem(key(), JSON.stringify(d)).catch(() => {}); return d; };
export async function loadElder(): Promise<void> {
  const who = useSession.getState().activeId ?? ''; if (useElder.getState().who !== who) useElder.setState({ who, d: null, full: false });
  try { const kept = JSON.parse((await AsyncStorage.getItem(key())) ?? 'null'); if (kept && !useElder.getState().d && useElder.getState().who === who) useElder.setState({ d: kept }); } catch {}
  if (online()) { const d = await call<Elder>('GET', '/me/elder'); if ((useSession.getState().activeId ?? '') === who) put(d); }
}
export const saveElder = (b: Partial<{ on: boolean; big: boolean; aloud: boolean; later: boolean; people: { id: string; label: string }[] }>) => call<Elder>('PUT', '/me/elder', b).then(put);

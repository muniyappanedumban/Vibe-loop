// A new order is read aloud while it rings (server read_aloud.py; readAloud, OFF). Each person turns it on for this phone. The phone makes the sentence in the person's language and speaks it itself: no name, no number and no door in it.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import * as Speech from 'expo-speech';
import { call, onForgetAccount, useSession } from './api';
import { t as $t, useConfig } from './config';
import { inr } from './locale';
import { aloud, type Parts } from './readAloudRules';

const key = (id: string | null) => `vl.readAloud.${id ?? 'signedOut'}`;
onForgetAccount(id => { AsyncStorage.removeItem(key(id)).catch(() => {}); });
/** null: not read from the phone yet. `who` keeps one account's choice away from the next one's. */
export const useReadAloud = create<{ who: string | null; on: boolean | null }>(() => ({ who: null, on: null }));
export async function loadReadAloud(): Promise<boolean> { const who = useSession.getState().activeId; const on = (await AsyncStorage.getItem(key(who)).catch(() => null)) === '1'; if (useSession.getState().activeId === who) useReadAloud.setState({ who, on }); return on; }
export function setReadAloud(on: boolean) { const who = useSession.getState().activeId; useReadAloud.setState({ who, on }); AsyncStorage.setItem(key(who), on ? '1' : '0').catch(() => {}); if (!on) Speech.stop(); }
/** Reads what rings. Silent when it is off, when the order is gone, or when the phone has no voice. Returns how to stop it. */
export function readRing(id: string, lang: string): () => void {
  let live = true;
  (async () => { if ((useConfig.getState().cfg.features as any).readAloud !== true || !(await loadReadAloud())) return; const p = await call<Parts>('GET', `/me/rings/${encodeURIComponent(id)}/words`); if (live) Speech.speak(aloud(p, $t, inr), { language: lang.includes('-') ? lang : `${lang}-IN` }); })().catch(() => {});
  return () => { live = false; Speech.stop(); };
}

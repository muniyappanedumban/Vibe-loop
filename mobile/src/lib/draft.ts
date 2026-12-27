// Drafts (owner 27 Dec, booking list 58): what a person typed on a sign-up or search page stays on this phone until it is sent, also after a restart or
// a lost connection. One small record per page and account, gone when the page is sent or after seven days. Nothing of it leaves the phone.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useEffect, useRef } from 'react';
import { useSession } from './api';
const KEY = 'vibeloop.draft.', DAYS = 7;
const key = (name: string) => `${KEY}${name}.${useSession.getState().activeId ?? 'nobody'}`;
export async function loadDraft<T>(name: string): Promise<T | null> {
  try { const raw = await AsyncStorage.getItem(key(name)); if (!raw) return null; const { t, v } = JSON.parse(raw); if (Date.now() - t > DAYS * 86_400_000) { await AsyncStorage.removeItem(key(name)); return null; } return v as T; } catch { return null; }
}
export const saveDraft = (name: string, v: unknown) => AsyncStorage.setItem(key(name), JSON.stringify({ t: Date.now(), v })).catch(() => {});
export const dropDraft = (name: string) => AsyncStorage.removeItem(key(name)).catch(() => {});
/** Keeps `v` as the draft `name` a moment after each change; nothing is written while `v` is null. */
export function useDraft(name: string, v: unknown) {
  const first = useRef(true);
  useEffect(() => { if (v == null) return; if (first.current) { first.current = false; return; } const t = setTimeout(() => saveDraft(name, v), 600); return () => clearTimeout(t); }, [name, JSON.stringify(v)]);
}

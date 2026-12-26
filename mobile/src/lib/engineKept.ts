// Small things the Friends engines keep on this phone, for each account by itself: whom I pulled closer in my orbit, how my drawn face looks, whether the daily moment rings.
// Nothing of it is sent. It goes when the account is taken off this phone.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { onForgetAccount, useSession } from './api';
const KEYS = ['pulls', 'you', 'bell'] as const; export type Kept = (typeof KEYS)[number];
const name = (id: string, k: Kept) => `vl.engine.${k}.${id}`;
export async function kept<T>(k: Kept): Promise<T | null> { const id = useSession.getState().activeId; if (!id) return null; try { return JSON.parse((await AsyncStorage.getItem(name(id, k))) ?? 'null') as T; } catch { return null; } }
export async function keep(k: Kept, v: unknown): Promise<void> { const id = useSession.getState().activeId; if (id) await AsyncStorage.setItem(name(id, k), JSON.stringify(v)).catch(() => {}); }
onForgetAccount(id => { AsyncStorage.multiRemove(KEYS.map(k => name(id, k))).catch(() => {}); });

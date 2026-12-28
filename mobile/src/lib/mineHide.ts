// A person hides a part for themselves (owner 28 Dec: admin + per-person control for My 3D person). The choice lives on this phone, per account; the admin
// decides with defaults.social.<part>Mine whether people may hide it at all. Nothing is sent.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { useSession } from './api';
const KEY = 'vibeloop.hide.';
export const useHidden = create<{ of: string | null; keys: string[] }>(() => ({ of: null, keys: [] }));
const me = () => useSession.getState().activeId;
export async function loadHidden() { const of = me(); try { const raw = of ? await AsyncStorage.getItem(KEY + of) : null; useHidden.setState({ of, keys: raw ? JSON.parse(raw) : [] }); } catch { useHidden.setState({ of, keys: [] }); } }
export async function setHidden(key: string, hide: boolean) {
  const of = me(); if (!of) return; if (useHidden.getState().of !== of) await loadHidden();
  const keys = useHidden.getState().keys.filter(k => k !== key).concat(hide ? [key] : []); useHidden.setState({ of, keys }); await AsyncStorage.setItem(KEY + of, JSON.stringify(keys)).catch(() => {});
}
/** true while this person hid the part; a different account sees its own list. */
export const useMineHidden = (key?: string) => useHidden(s => !!key && s.of === me() && s.keys.includes(key));

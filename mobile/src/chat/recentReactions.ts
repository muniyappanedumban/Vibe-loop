// Recent reactions (curated #079): the quick row under a message starts with the BubbleMoji you used most recently,
// then fills with the defaults. Stored on this device only.
import { create } from 'zustand';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { CHAT_REACTIONS } from './bubblemoji';

const KEY = 'vl.hush.recentReactions';
type S = { recent: number[]; use: (id: number) => void };
export const useRecentReactions = create<S>((set, get) => ({
  recent: [],
  use: id => { const next = [id, ...get().recent.filter(x => x !== id)].slice(0, 12); set({ recent: next }); AsyncStorage.setItem(KEY, JSON.stringify(next)).catch(() => {}); },
}));
AsyncStorage.getItem(KEY).then(v => { try { const r = JSON.parse(v || '[]'); if (Array.isArray(r)) useRecentReactions.setState({ recent: r.filter((x: any) => Number.isInteger(x)) }); } catch { /* ignore */ } }).catch(() => {});

/** Six quick reactions: recent first, then defaults (no duplicates). */
export const quickReactions = (recent: number[]) => [...recent, ...CHAT_REACTIONS].filter((x, i, a) => a.indexOf(x) === i).slice(0, CHAT_REACTIONS.length);

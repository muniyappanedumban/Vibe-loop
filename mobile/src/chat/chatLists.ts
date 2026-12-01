// Curated #023: your own chat lists (synced: GET/POST/DELETE /me/chat-lists). A chat goes in one list via its folder.
import { create } from 'zustand';
import { call, online } from '../lib/api';

export type ChatList = { id: string; name: string };
type S = { lists: ChatList[]; load: () => Promise<void>; add: (name: string) => Promise<void>; remove: (id: string) => Promise<void> };
export const useChatLists = create<S>(set => ({
  lists: [],
  load: async () => { if (!online()) return; try { set({ lists: (await call<{ lists: ChatList[] }>('GET', '/me/chat-lists')).lists }); } catch { /* older server */ } },
  add: async name => set({ lists: (await call<{ lists: ChatList[] }>('POST', '/me/chat-lists', { name })).lists }),
  remove: async id => set({ lists: (await call<{ lists: ChatList[] }>('DELETE', `/me/chat-lists/${id}`)).lists }),
}));

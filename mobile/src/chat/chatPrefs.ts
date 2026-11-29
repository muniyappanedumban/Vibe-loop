// Quick replies and the marks "archived" / "unread" of this phone, one set per account. The marks are chat ids, and archived ones are moved to the
// server by whoever is active, so another account's must never be there.
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import { useSession } from '../lib/api';
import { safeStorage } from '../lib/safeStorage';

export type One = { quick: string[]; archived: string[]; unread: string[] };
export const NEW: One = { quick: ['On my way', 'Call you in 5', 'Can we talk later?', 'Love this'], archived: [], unread: [] };
/** old: phrases saved by a build without accounts. oldOf: whose they are, decided once, at the first start: the only account on the phone, else nobody
 *  ('' = kept on the phone, shown to nobody). null: not decided yet, shown to nobody either. */
type S = { of: Record<string, One>; old: string[] | null; oldOf: string | null };
const disk = safeStorage('vibeloop-chat-prefs');
export const useChatPrefsStore = create<S>()(persist((): S => ({ of: {}, old: null, oldOf: null }), { name: 'vibeloop-chat-prefs', storage: createJSONStorage<any>(() => disk.raw as any), onRehydrateStorage: disk.onRehydrate,
  merge: (p: any, cur) => ({ of: { ...(p?.of ?? {}), ...cur.of }, old: Array.isArray(p?.quick) ? p.quick : p?.old ?? null, oldOf: p?.oldOf ?? null }) }));   // an older build's ids belong to nobody known: left out
disk.attach(useChatPrefsStore as any);
const me = () => useSession.getState().activeId ?? '';
const one = (s: S, id: string): One => s.of[id] ?? (id && s.old && s.oldOf === id ? { ...NEW, quick: s.old } : NEW);
const put = (f: (o: One) => Partial<One>) => useChatPrefsStore.setState(s => { const id = me(), o = one(s, id); return { of: { ...s.of, [id]: { ...o, ...f(o) } }, ...(s.oldOf && s.oldOf === id ? { old: null } : {}) }; });
export const chatPrefs = {
  get: (): One => one(useChatPrefsStore.getState(), me()),
  addQuick: (t: string) => put(o => ({ quick: Array.from(new Set([t, ...o.quick])).slice(0, 12) })), removeQuick: (t: string) => put(o => ({ quick: o.quick.filter(x => x !== t) })),
  toggleArchive: (id: string) => put(o => ({ archived: o.archived.includes(id) ? o.archived.filter(x => x !== id) : [...o.archived, id] })),
  toggleUnread: (id: string, on?: boolean) => put(o => ((on ?? !o.unread.includes(id)) ? { unread: Array.from(new Set([...o.unread, id])) } : { unread: o.unread.filter(x => x !== id) })),
  clearArchived: () => put(() => ({ archived: [] })),
};
export const useChatPrefs = () => { const id = useSession(s => s.activeId) ?? ''; const s = useChatPrefsStore(); return { ...one(s, id), ...chatPrefs }; };
const settle = () => { const s = useChatPrefsStore.getState(); if (!s.old || s.oldOf !== null || !useChatPrefsStore.persist.hasHydrated() || !useSession.persist.hasHydrated()) return; const a = useSession.getState().accounts; useChatPrefsStore.setState({ oldOf: a.length === 1 ? a[0].id : '' }); };
useChatPrefsStore.persist.onFinishHydration(settle); useSession.persist.onFinishHydration(settle); settle();
// An account that is removed from this phone takes its phrases and marks with it.
useSession.subscribe((s, p) => { if (s.accounts === p.accounts) return; const gone = p.accounts.filter(a => !s.accounts.some(b => b.id === a.id)).map(a => a.id); if (gone.length) useChatPrefsStore.setState(x => ({ of: Object.fromEntries(Object.entries(x.of).filter(([id]) => !gone.includes(id))), ...(x.oldOf && gone.includes(x.oldOf) ? { old: null } : {}) })); });

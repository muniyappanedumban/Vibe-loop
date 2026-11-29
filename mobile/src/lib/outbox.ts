// Offline outbox: anything created without internet (Hush messages & files, Glow Drops & Blinks) is queued here,
// persisted on the device, and sent automatically when the connection returns. Client ids make retries idempotent.
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import { safeStorage } from './safeStorage';
import NetInfo from '@react-native-community/netinfo';
import { AppState } from 'react-native';
import { call, useSession, ApiError, isAccountChanged, registerOutboxIdle, registerOutboxPurge } from './api';
import { nextDelay } from './retryPolicy';
import { uploadResumable, UploadFile, UploadState, fileSize } from './uploads';

export type OutKind = 'msg' | 'post' | 'spark' | 'draft';
export type OutItem = { id: string; rev?: string;   // rev: this very item; another one with the same id replaces it, also while it is being sent
  account: string; kind: OutKind; path: string; method?: 'PUT'; body: any; file?: UploadFile; fileField?: 'mediaUrl' | 'attachment'; up?: UploadState;
  status: 'queued' | 'sending' | 'failed'; error?: string; errorStatus?: number; tries?: number; nextAt?: number; progress?: number; at: number; label: string };
type S = { items: OutItem[]; online: boolean };
export const disk = safeStorage('vibeloop-outbox'); const dropped = new Set<string>();   // accounts signed out before the list was read
export const useOutbox = create<S>()(persist((): S => ({ items: [], online: true }), { name: 'vibeloop-outbox', storage: createJSONStorage<any>(() => disk.raw as any), onRehydrateStorage: disk.onRehydrate,
  merge: (p: any, cur) => ({ ...cur, items: [...(p?.items ?? []).filter((i: OutItem) => !cur.items.some(c => c.id === i.id) && !dropped.has(i.account)), ...cur.items] }),   // what was queued before the list was read is added, not lost
  partialize: s => ({ items: s.items }) as any }));
disk.attach(useOutbox as any);
registerOutboxIdle(() => disk.idle());
const set = (fn: (s: S) => Partial<S>) => useOutbox.setState(fn as any);
registerOutboxPurge(account => { if (!disk.ready()) dropped.add(account); set(s => ({ items: s.items.filter(i => i.account !== account) })); });
const is = (it: OutItem) => (i: OutItem) => i.id === it.id && i.rev === it.rev;
const patch = (it: OutItem, p: Partial<OutItem>) => set(s => ({ items: s.items.map(i => (is(it)(i) ? { ...i, ...p } : i)) }));
let revs = 0;

/** `owner`: whose item it is, taken when the person pressed send, never here: by now someone else may be active. null = the offline demo.
 *  false: that account has been signed out or removed on this phone since, so nothing of it is kept (like everything else it had not sent). */
export function enqueue(it: Omit<OutItem, 'status' | 'at' | 'account'>, owner: string | null): boolean {
  const account = owner ?? 'demo'; const sess = useSession.getState();
  if (owner && sess.activeId !== owner && !sess.accounts.some(a => a.id === owner)) return false;
  set(s => ({ items: [...s.items.filter(x => x.id !== it.id), { ...it, account, status: 'queued', at: Date.now(), rev: `${Date.now()}.${++revs}` }] }));
  flush(); return true;
}
/** An account switch (isAccountChanged) is not a lost connection: what was being sent belongs to the account that is gone. */
export const isNetworkError = (e: any) => e instanceof ApiError && e.status === 0 && !isAccountChanged(e);
let running = false; const listeners = new Set<(it: OutItem, result: any) => void>();
export const onSent = (fn: (it: OutItem, result: any) => void) => { listeners.add(fn); return () => listeners.delete(fn); };

export async function flush() {
  if (running) return; const sess = useSession.getState(); if (sess.mode !== 'online' || !sess.token) return;
  running = true;
  try {
    // call()/uploads read the token at request time, so stop the moment the active account changes: otherwise account
    // A's queued Hush messages or Drops would be sent (and published) with account B's token.
    const stillMine = (it: OutItem) => { const now = useSession.getState(); return now.mode === 'online' && now.activeId === it.account && !!now.token; };   // a renewed token is still the same account
    for (const it of useOutbox.getState().items.filter(i => i.account === sess.activeId && i.status !== 'failed' && !((i.nextAt ?? 0) > Date.now()))) {
      if (!stillMine(it)) break;
      patch(it, { status: 'sending', error: undefined });
      let moved = false;
      try {
        const body = { ...it.body };
        if (it.file) { const size = await fileSize(it.file.uri).catch(() => 0); if (size && size !== it.file.size) { it.file = { ...it.file, size }; patch(it, { file: it.file }); } }  // the real size, not the picker's
        if (it.file) {
          const done = await uploadResumable(it.file, it.up ?? {}, up => { if ((up.received ?? 0) > (it.up?.received ?? 0)) moved = true; patch(it, { up }); }, p => patch(it, { progress: p }), it.account);
          if (it.fileField === 'attachment') body.attachment = { url: done.url, name: it.file.name, size: it.file.size, mime: done.mime, kind: done.kind };
          else body.mediaUrl = done.url;
        }
        if (!stillMine(it)) { patch(it, { status: 'queued', error: undefined }); break; }
        const res = await call<any>(it.method ?? 'POST', it.path, body);  // no await between the check and call() reading the token
        set(s => ({ items: s.items.filter(x => !is(it)(x)), online: true }));
        listeners.forEach(fn => fn(it, res));
      } catch (e: any) {
        if (!stillMine(it)) { patch(it, { status: 'queued', error: undefined }); break; }   // an account switch, not a lost connection
        if (isNetworkError(e)) { patch(it, { status: 'queued', error: 'Waiting for connection' }); set(() => ({ online: false })); break; }
        const tries = moved ? 0 : it.tries ?? 0; const wait = nextDelay(e?.status, tries, e?.retryAfter);   // progress starts the count again
        if (wait != null) { patch(it, { status: 'queued', tries: tries + 1, nextAt: Date.now() + wait, error: 'Trying again soon' }); continue; }
        patch(it, { status: 'failed', error: e.message, errorStatus: e?.status });
      }
    }
  } finally { running = false; }
}
export const retry = (id: string) => { const it = useOutbox.getState().items.find(i => i.id === id); if (it) patch(it, { status: 'queued', error: undefined, tries: 0, nextAt: undefined }); flush(); };
export const discard = (id: string) => set(s => ({ items: s.items.filter(x => x.id !== id) }));

// Auto-flush on reconnect, foreground and every 10 s.
NetInfo.addEventListener(st => { const on = !!st.isConnected && st.isInternetReachable !== false; set(() => ({ online: on })); if (on) flush(); });
AppState.addEventListener('change', s => { if (s === 'active') flush(); });
setInterval(() => { if (useOutbox.getState().items.length) flush(); }, 10_000);
